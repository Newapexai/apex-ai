import httpx
import pytest
from solders.keypair import Keypair
from sqlalchemy import func, select

from reportintel.cache import redis
from reportintel.db import session
from reportintel.errors import AppError, NotFound, Unavailable
from reportintel.market import safety, service
from reportintel.models import Snapshot, Token
from reportintel.providers.dex import GeckoTerminal
from reportintel.providers.http import ProviderClient, health
from reportintel.providers.jupiter import Jupiter
from reportintel.providers.rpc import RpcError, SolanaRpc
from reportintel.signer.inspect import Refused, check_jupiter_args


def client(handler, name="x"):
    return ProviderClient(name, "https://api.test", 100, transport=httpx.MockTransport(handler))


async def test_retry_then_success_then_pause(monkeypatch):
    async def no_sleep(_):
        return None
    monkeypatch.setattr("reportintel.providers.http.asyncio.sleep", no_sleep)
    answers = iter([429, 500, 200])
    c = client(lambda r: httpx.Response(next(answers), json={"ok": 1}))
    assert await c.get("/") == {"ok": 1}
    broken = client(lambda r: httpx.Response(503), "broken")
    for _ in range(2):
        with pytest.raises(Unavailable, match="does not answer"):
            await broken.get("/")
    with pytest.raises(Unavailable, match="paused"):
        await broken.get("/")
    states = {h["name"]: h for h in await health()}
    assert states["broken"]["paused"] and not states["x"]["paused"]


async def test_rpc_falls_back_to_the_next_node():
    seen = []

    def handler(r):
        seen.append(str(r.url))
        if r.url.host == "a.test":
            return httpx.Response(200, json={"error": {"code": -32005, "message": "node is behind"}})
        return httpx.Response(200, json={"result": 7})
    rpc = SolanaRpc(["https://a.test/", "https://b.test/?api-key=secret"], httpx.MockTransport(handler))
    assert await rpc.call("getBlockHeight") == 7 and seen[-1] == "https://b.test/?api-key=secret"         # the key arrives unchanged
    refuse = SolanaRpc(["https://a.test/", "https://b.test/"], httpx.MockTransport(lambda r: httpx.Response(200, json={"error": {"code": -32602, "message": "invalid"}})))
    with pytest.raises(RpcError, match="invalid"):
        await refuse.call("x")


async def test_the_rate_limit_is_shared():
    c = client(lambda r: httpx.Response(200, json={}), "shared")
    c.interval_ms = 20_000
    await c.get("/")
    with pytest.raises(Unavailable, match="busy"):
        await c.get("/")


def test_parsers_keep_gaps():
    m = Jupiter.parse({"id": "x" * 44, "symbol": "A", "stats1h": {"numBuys": 3}})
    assert m.price is None and m.volume_1h is None and m.holders is None and m.buys_1h == 3 and m.mint_authority_disabled is None
    g = GeckoTerminal.parse({"attributes": {"address": "P", "name": "A / SOL", "base_token_price_usd": "nan", "transactions": {"h1": {"buyers": 5, "sellers": 6}}, "volume_usd": None},
                             "relationships": {"base_token": {"data": {"id": "solana_M"}}}}, {})
    assert g.mint == "M" and g.price is None and (g.buyers_1h, g.sellers_1h) == (5, 6)
    assert m.merge(g).buyers_1h == 5 and m.merge(g).symbol == "A"


async def test_scan_survives_missing_sources(world, engine):
    a, b = world.token("A"), world.token("B", boost=True)
    world.down |= {"gecko.test"}
    r = await service.scan(engine.hub)
    assert r["found"] == 2 and r["analysed"] == 2
    async with session() as s:
        t = await s.get(Token, b)
        assert t.market["promoted"] and "dexscreener" in t.sources and "jupiter" in t.sources and (await s.get(Token, a)).security
    world.down |= {"jupiter.test", "dex.test"}
    await redis().delete(*[k async for k in redis().scan_iter("c:*")] or ["-"])
    with pytest.raises(Unavailable):
        await service.scan(engine.hub)
    async with session() as s:
        assert await s.scalar(select(func.count()).select_from(Snapshot)) == 2               # nothing was made up


async def test_security_report_reads_the_blockchain(world, engine):
    chain = world.chain
    ok, frozen, mintable = world.token(), world.token(freeze=True), world.token(mintable=True)

    async def report(mint, flagged=frozenset()):
        m = (await service.enrich(engine.hub, {}, [mint]))[mint]
        return await safety.assess(engine.hub, m, set(flagged)), {c.id: c for c in (await safety.assess(engine.hub, m, set(flagged))).checks}
    r, c = await report(ok)
    assert not r.blockers and c["mint_authority"].status == "ok" and c["sell"].status == "ok"
    assert (await report(frozen))[0].blockers and (await report(mintable))[0].blockers
    whales = [str(Keypair().pubkey()) for _ in range(5)]
    from reportintel.trading.chain import ata
    risky = world.token()
    for w in whales:
        chain.give(w, risky, 10**14)
    chain.extra = {risky: [ata(w, risky) for w in whales]}
    r, c = await report(risky, {whales[0]})
    assert r.top10_pct > 99 and c["holders"].status == "danger" and c["cluster"].status == "warn" and c["malicious"].critical and r.risk >= 85


async def test_no_answer_is_unknown_not_ok(world, engine):
    mint = world.token()
    m = (await service.enrich(engine.hub, {}, [mint]))[mint]
    world.down |= {"rpc.test", "jupiter.test"}
    r = await safety.assess(engine.hub, m.model_copy(update={"mint_authority_disabled": None}), set())
    states = {c.id: c.status for c in r.checks}
    assert states["mint"] == "unknown" and states["sell"] == "unknown" and r.unknown >= 2 and r.level != "lower"


async def test_unknown_and_invalid_addresses(world, engine):
    with pytest.raises(AppError, match="not a Solana token address"):
        await service.analyse_now(engine.hub, "hello")
    with pytest.raises(NotFound):
        await service.analyse_now(engine.hub, str(Keypair().pubkey()))


def test_jupiter_arguments():
    def data(amount, quoted, slip, tail=b"\0", head=b"12345678"):
        return head + b"\5\0\0\0" + amount.to_bytes(8, "little") + quoted.to_bytes(8, "little") + slip.to_bytes(2, "little") + tail
    check_jupiter_args(data(1000, 5000, 100), 1000, 4950, 100)
    check_jupiter_args(data(1000, 5000, 100, b"\0\0\0\0" + bytes(40)), 1000, 4950, 100)
    for d, why in ((data(1000, 5000, 900), "slippage"), (data(1001, 5000, 100), "agreed amount"), (data(1000, 4000, 100), "agreed amount"), (b"", "agreed amount")):
        with pytest.raises(Refused, match=why):
            check_jupiter_args(d, 1000, 4950, 100)


async def test_narratives(world, engine):
    for i in range(4):
        world.token(f"CAT{i}", name=f"Space cat {i}")
    world.token("DOG", name="Lonely dog")
    await service.scan(engine.hub)
    async with session() as s:
        words = {w["word"]: w["tokens"] for w in await service.narratives(s)}
    assert words == {"space": 4, "cat": 4}
