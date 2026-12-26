import asyncio
import time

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
from reportintel.providers.http import BACKGROUND, CUSTOMER, TRADE, ProviderClient, health, lane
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


async def test_a_rate_limit_waits_and_pauses_nobody(monkeypatch):
    waited = []
    async def sleep(s): waited.append(s)
    monkeypatch.setattr("reportintel.providers.http.asyncio.sleep", sleep)
    c = client(lambda r: httpx.Response(429, headers={"x-ratelimit-reset": str(int(time.time()) + 4)}), "limited")
    for _ in range(4):
        with pytest.raises(Unavailable, match="429"):
            await c.get("/x")
    assert max(waited) > 2.5 and not next(h for h in await health() if h["name"] == "limited")["paused"]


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
    a, b = client(lambda r: httpx.Response(200, json={}), "shared"), client(lambda r: httpx.Response(200, json={}), "shared")
    a.interval_ms = b.interval_ms = 20_000
    await a.get("/")
    for which in (TRADE, CUSTOMER):
        with lane(which), pytest.raises(Unavailable, match="busy"):
            await b.get("/")


async def test_trades_go_first_and_the_scanner_last():
    order = []
    c = client(lambda r: order.append(r.url.path[1:2]) or httpx.Response(200, json={}), "lanes")
    c.interval_ms = 40

    async def ask(which, name):
        with lane(which):
            await c.get(f"/{name}")
    await c.get("/first")
    jobs = [asyncio.create_task(ask(BACKGROUND, "b")) for _ in range(6)]
    await asyncio.sleep(0.05)
    jobs += [asyncio.create_task(ask(CUSTOMER, "c")) for _ in range(3)]
    await asyncio.sleep(0.02)
    jobs += [asyncio.create_task(ask(TRADE, "t")) for _ in range(2)]
    await asyncio.gather(*jobs)
    text = "".join(order)
    assert text.rindex("t") < text.rindex("c") < text.rindex("b") and text.rindex("t") - text.index("t") == 1 and text.rindex("c") <= 9, text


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
        chain.give(w, risky, 18 * 10**13)
    chain.extra = {risky: [ata(w, risky) for w in whales]}
    r, c = await report(risky, {whales[0]})
    assert 89 < r.top10_pct < 91 and c["holders"].status == "danger" and c["cluster"].status == "warn" and c["malicious"].critical and r.risk >= 85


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


def test_one_serious_finding_outweighs_all_passed_checks():
    def check(id, status, critical=False):
        return safety.Check(id=id, label=id, status=status, detail=id, critical=critical)
    fine = [check(i, "ok") for i in (*safety.ESSENTIAL, "liquidity", "developer")]
    assert safety.summarise(fine).level == "lower"
    assert safety.summarise([*fine, check("holders", "danger")]).risk >= 50
    assert safety.summarise([*fine, check("holders", "danger", True)]).blockers == ["holders"]
    assert safety.summarise([c for c in fine if c.id != "sell"]).risk >= 60                  # a missing essential check counts as unknown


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


def test_a_new_token_is_a_high_risk_and_none_is_without_risk():
    from datetime import timedelta

    from reportintel.clock import now
    from reportintel.providers.models import TokenMarket
    fine = [safety.Check(id=i, label=i, status="ok", detail="") for i in safety.ESSENTIAL]
    def rate(**age):
        m = TokenMarket(mint="x", price=1, liquidity=500_000, market_cap=2_000_000, traders_1h=500, dev_pct=0, **age)
        return safety.summarise(fine + safety.market_checks(m))
    young, day, old = (rate(pool_created_at=now() - timedelta(minutes=x)) for x in (19, 600, 90_000))
    unknown = rate()
    assert young.level == "high" and "19 minutes" in next(c.detail for c in young.checks if c.id == "age")
    assert old.risk == safety.LOWEST == 10 < day.risk < young.risk and unknown.unknown == 1


async def test_a_method_one_endpoint_does_not_offer_goes_to_the_next():
    asked = []
    def handler(r):
        asked.append(r.url.host)
        blocked = {"error": {"code": -32602, "message": "Request blocked"}}                 # publicnode's answer, word for word
        return httpx.Response(200, json=blocked if r.url.host == "a.test" else {"result": {"value": []}})
    rpc = SolanaRpc(["https://a.test/", "https://b.test/"], httpx.MockTransport(handler))
    assert await rpc.token_accounts("x") == []
    first = len(asked)
    await rpc.token_accounts("x")
    assert "a.test" in asked[:first] and "a.test" not in asked[first:]                      # not asked again for a while
    alone = SolanaRpc(["https://a.test/"], httpx.MockTransport(handler))
    for _ in range(2):
        with pytest.raises(Unavailable, match="does not offer"):
            await alone.token_accounts("x")
