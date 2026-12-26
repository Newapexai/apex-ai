"""Real transactions in a real Solana VM: signatures, SPL tokens, fees and rent are not imitated."""

import asyncio
from base64 import b64decode, b64encode
from decimal import Decimal

import pytest
from solders.keypair import Keypair
from solders.system_program import TransferParams, transfer
from sqlalchemy import select
from world import SOL, P

from reportintel import wallets
from reportintel.db import session
from reportintel.errors import AppError
from reportintel.market import service as market
from reportintel.models import Order, Position, Subscription, Token, TradingProfile
from reportintel.providers.rpc import TOKEN_PROGRAM, WSOL
from reportintel.trading import chain, positions
from reportintel.trading.engine import profile
from reportintel.trading.settings import TradingSettings, preset


@pytest.fixture
def trader(world, engine, signer_client, customer):
    """A customer who went through the whole path: Phantom connected, trading wallet created and funded, authorisation signed."""
    async def make(telegram_id=1001, plan="PRO", fund=2 * SOL, **changes):
        c, phantom = await customer(telegram_id, plan), Keypair()
        sign = lambda text: str(phantom.sign_message(text.encode()))                                                       # noqa: E731
        await wallets.finish_connect(c, sign(await wallets.begin_connect(c, str(phantom.pubkey()))))
        w = await wallets.finish_trading_wallet(signer_client, c, sign(await wallets.begin_trading_wallet(c)))
        async with session() as s:
            p = await profile(s, c.id)
            p.params = TradingSettings(**{**preset("balanced").model_dump(), **changes}).model_dump()
        await wallets.finish_mandate(signer_client, c, sign((await wallets.begin_mandate(c, 30))["text"]))
        async with session() as s:
            (await profile(s, c.id)).auto_enabled = True
        if fund:
            world.chain.fund(w.address, fund)
        return c, phantom, w.address
    return make


@pytest.fixture
def analysed(world, engine):
    async def make(*a, **k):
        mint = world.token(*a, **k)
        await market.analyse_now(engine.hub, mint)
        return mint
    return make


async def rows(model):
    async with session() as s:
        return list((await s.execute(select(model).order_by(model.id))).scalars())


async def test_buy_and_sell_are_booked_from_the_blockchain(world, engine, trader, analysed, key):
    c, _, wallet = await trader()
    mint = await analysed()
    before = world.chain.lamports(wallet)
    o = await engine.buy(c.id, mint, "test", "manual", key(), SOL // 10)
    assert o.status == "confirmed", o.error
    held = world.chain.tokens(wallet, mint)
    assert held > 0 and o.filled_tokens == held
    spent = before - world.chain.lamports(wallet)
    rent = world.chain.lamports(chain.ata(wallet, mint))
    assert o.filled_lamports == spent - rent == SOL // 10 + o.fee_lamports           # rent is a deposit, not a cost
    pos = (await rows(Position))[0]
    assert (pos.tokens, pos.cost_lamports, pos.status) == (held, o.filled_lamports, "open")

    world.market[mint]["price"] *= 1.5
    before = world.chain.lamports(wallet)
    half = await engine.sell(pos.id, 50, "half", "manual", key())
    assert half.status == "confirmed", half.error
    assert world.chain.lamports(wallet) - before == half.filled_lamports
    rest = await engine.sell(pos.id, 100, "rest", "manual", key())
    assert rest.status == "confirmed", rest.error
    assert world.chain.tokens(wallet, mint) == 0 and world.chain.lamports(chain.ata(wallet, mint)) == 0    # account closed, rent back
    pos = (await rows(Position))[0]
    assert pos.status == "closed" and pos.proceeds_lamports == half.filled_lamports + rest.filled_lamports
    assert 1.45 < pos.proceeds_lamports / pos.cost_lamports < 1.5


async def test_limits_hold_in_the_platform_and_in_the_signer(world, engine, trader, analysed, signer, signer_client, key):
    c, _, wallet = await trader(max_trade_sol=0.1, max_daily_sol=0.25, max_exposure_sol=1)
    mint = await analysed()
    with pytest.raises(AppError, match="above the maximum per trade"):
        await engine.buy(c.id, mint, "t", "manual", key(), SOL // 5)
    for _ in range(2):
        assert (await engine.buy(c.id, mint, "t", "manual", key(), SOL // 10)).status == "confirmed"
    with pytest.raises(AppError, match="daily maximum"):
        await engine.buy(c.id, mint, "t", "manual", key(), SOL // 10)
    # Somebody who controls platform and database still cannot get past the signer.
    async with session() as s:
        (await profile(s, c.id)).params = TradingSettings(**{**preset("balanced").model_dump(), "max_trade_sol": 2, "max_daily_sol": 2, "max_exposure_sol": 5}).model_dump()
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 2)
    assert o.status == "rejected" and "authorised maximum per trade" in o.error
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 10)
    assert o.status == "rejected" and "24 hours" in o.error
    assert signer.spent(wallet) == SOL // 5


async def test_the_signer_refuses_manipulated_transactions(world, engine, trader, signer, signer_client):
    c, _, wallet = await trader()
    mint, thief = world.token(), str(Keypair().pubkey())
    t = TradingSettings(**preset("balanced").model_dump())
    amount = SOL // 20

    async def attempt(tamper=lambda ixs: ixs, **changes):
        plan = await engine.quote("buy", mint, amount, t.max_slippage_bps, wallet)
        ixs = tamper([chain.from_json(i) for i in plan.instructions])
        blockhash, height = await engine.hub.rpc.latest_blockhash()
        tx = chain.unsigned(wallet, ixs, {}, blockhash, 400_000, changes.pop("unit_price", 1000))
        body = {"address": wallet, "side": "buy", "mint": mint, "token_program": TOKEN_PROGRAM, "amount_in": amount, "min_out": plan.min_out, "tx": tx,
                "last_valid_height": height, **changes}
        return await signer_client.call("/swap", **body)

    async def refused(match, *a, **k):
        with pytest.raises(AppError, match=match):
            await attempt(*a, **k)
    steal = transfer(TransferParams(from_pubkey=P(wallet), to_pubkey=P(thief), lamports=1000))
    await refused("foreign address", lambda x: [*x, steal])
    await refused("syncing and closing", lambda x: [*x, chain.transfer_checked(chain.ata(wallet, mint), mint, thief, wallet, 1, 6, TOKEN_PROGRAM)])
    await refused("pay somebody else", lambda x: [*x[:-1], chain.Instruction(x[-1].program_id, bytes(x[-1].data), [x[-1].accounts[0], chain.AccountMeta(P(thief), False, True), x[-1].accounts[2]])])
    await refused("somebody else", lambda x: [chain.create_ata(wallet, thief, mint, TOKEN_PROGRAM), *x])
    await refused("exactly one swap", lambda x: [i for i in x if str(i.program_id) != "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"])
    await refused("is not allowed", lambda x: [*x, chain.Instruction(P(thief), b"", [])])
    await refused("priority fee", unit_price=80_000_000)
    await refused("agreed amount", amount_in=amount + 1)
    await refused("more SOL would be wrapped|agreed amount", amount_in=amount // 2)
    await refused("below the current price|agreed", min_out=1)
    # Tokens that would arrive somewhere else: the instruction looks right, the simulation shows that nothing arrives.
    other = str(Keypair().pubkey())
    world.chain.give(other, mint, 1)

    def redirect(x):
        i = next(n for n, k in enumerate(x) if str(k.program_id).startswith("JUP6"))
        acc = list(x[i].accounts)
        acc[3] = chain.AccountMeta(P(chain.ata(other, mint)), False, True)
        return [*x[:i], chain.Instruction(x[i].program_id, bytes(x[i].data), acc), *x[i + 1:]]
    await refused("bring less than agreed", redirect)
    assert signer.spent(wallet) == 0
    assert (await attempt())["signature"]


async def test_authorisation_revoked_expired_and_replayed(world, engine, trader, analysed, signer, signer_client, key):
    c, phantom, wallet = await trader()
    mint = await analysed()
    body, sig = signer.db.execute("SELECT body, signature FROM mandates").fetchone()
    await wallets.revoke_mandate(signer_client, c)
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    assert o.status == "rejected" and "not authorised" in o.error
    import json
    with pytest.raises(AppError, match="already used"):
        await signer_client.call("/authorise", mandate=json.loads(body), signature=sig)
    # A mandate whose limits were changed in the signer's own database fails its signature.
    signer.db.execute("UPDATE mandates SET revoked=0, body=?", (body.replace('"max_trade_lamports":100000000', '"max_trade_lamports":900000000'),))
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    assert "damaged" in o.error
    # Withdrawals need no authorisation and reach only the owner.
    r = await wallets.withdraw(signer_client, engine.hub, c, "SOL", None)
    assert r["to"] == str(phantom.pubkey()) and world.chain.lamports(str(phantom.pubkey())) == r["amount"]
    assert world.chain.lamports(wallet) == 0


async def test_withdraw_tokens_to_the_owner(world, engine, trader, analysed, signer_client, key):
    c, phantom, wallet = await trader()
    mint = await analysed()
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    r = await wallets.withdraw(signer_client, engine.hub, c, mint, None)
    assert world.chain.tokens(str(phantom.pubkey()), mint) == o.filled_tokens == r["amount"] and world.chain.tokens(wallet, mint) == 0
    pos = (await rows(Position))[0]
    assert await engine.sell(pos.id, 100, "t", "manual", key()) is None
    assert (await rows(Position))[0].close_reason.startswith("The tokens are no longer")


async def test_a_transaction_that_never_lands_is_not_a_trade(world, engine, trader, analysed, signer, key):
    c, _, wallet = await trader()
    mint = await analysed()
    world.chain.drop = True
    job = asyncio.create_task(engine.buy(c.id, mint, "t", "manual", key(), SOL // 20))
    while not world.chain.sent:  # noqa: ASYNC110
        await asyncio.sleep(0.01)
    assert signer.spent(wallet) == SOL // 20
    world.chain.height += 400
    o = await job
    assert o.status == "expired" and "Nothing was traded" in o.error and len(set(world.chain.sent)) == 1
    assert await rows(Position) == [] and signer.spent(wallet) == 0                      # the daily allowance is back


async def test_restart_between_signing_and_confirmation(world, engine, trader, analysed, key):
    """The process dies after signing. The next one finds the stored transaction and books exactly one position."""
    c, _, wallet = await trader()
    mint = await analysed()
    settle, engine.settle = engine.settle, lambda i: asyncio.sleep(0, result=i)
    await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    engine.settle = settle
    o = (await rows(Order))[0]
    assert o.status == "signed" and o.signed_tx
    done = await asyncio.gather(*(engine.settle(o.id) for _ in range(4)))
    assert any(d.status == "confirmed" for d in done)
    pos = await rows(Position)
    assert len(pos) == 1 and pos[0].tokens == world.chain.tokens(wallet, mint)


async def test_failure_on_chain_is_reported_as_failure(world, engine, trader, analysed, key):
    c, _, _ = await trader()
    mint = await analysed()
    send = world.chain.send

    def late(raw):
        world.chain.approve(mint, str(Keypair().pubkey()), 0)                             # the pool takes its offer back in between
        return send(raw)
    world.chain.send = late
    o = await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    assert o.status == "failed" and "rejected the transaction" in o.error and await rows(Position) == []


async def test_same_key_twice_is_one_order_and_parallel_orders_respect_limits(world, engine, trader, analysed, key):
    c, _, _ = await trader(max_trade_sol=0.1, max_daily_sol=0.1, max_exposure_sol=0.5)
    mint, k = await analysed(), key()
    results = await asyncio.gather(*(engine.buy(c.id, mint, "t", "auto", k, SOL // 10) for _ in range(3)),
                                   *(engine.buy(c.id, mint, "t", "auto", key(), SOL // 10) for _ in range(3)), return_exceptions=True)
    assert sum(isinstance(r, Order) and r.status == "confirmed" for r in results) == 1


async def test_automatic_cycle_from_discovery_to_exit(world, engine, trader):
    """Scan, analysis, purchase, take-profit in two steps, all without a person."""
    c, _, wallet = await trader(min_score=50, max_risk=80)
    mint = world.token("MOON")
    bad = world.token("RUG", freeze=True, change_1h=30)
    pot = world.token("POT", honeypot=True)
    await market.scan(engine.hub)
    async with session() as s:
        assert (await s.get(Token, bad)).security["blockers"] and (await s.get(Token, pot)).security["blockers"]
        assert (await s.get(Token, mint)).score > 50, (await s.get(Token, mint)).analysis
    await positions.auto_trade(engine)
    await engine.drain()
    pos = (await rows(Position))[0]
    assert pos.mint == mint
    await positions.auto_trade(engine)                                                     # not twice
    await positions.monitor(engine)
    await engine.drain()
    assert len(await rows(Order)) == 1
    world.market[mint]["price"] *= 1.6                                                     # first step at +50%: half
    await positions.monitor(engine)
    await engine.drain()
    pos = (await rows(Position))[0]
    assert pos.done_steps == [0] and pos.status == "open" and abs(float(pos.tokens / pos.bought_tokens) - 0.5) < 0.001
    await positions.monitor(engine)
    await engine.drain()
    assert len(await rows(Order)) == 2
    world.market[mint]["price"] *= 0.7                                                     # 30% below the peak: trailing exit
    await positions.monitor(engine)
    await engine.drain()
    pos = (await rows(Position))[0]
    assert pos.status == "closed" and "Trailing" in pos.close_reason and world.chain.tokens(wallet, mint) == 0


async def test_emergency_stop_and_expired_subscription(world, engine, trader, analysed, key):
    c, _, _ = await trader()
    mint = await analysed()
    await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    await positions.emergency_stop(engine, c.id, True)
    with pytest.raises(AppError, match="emergency stop"):
        await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    world.market[mint]["price"] *= 0.5
    await positions.monitor(engine)
    await engine.drain()
    assert (await rows(Position))[0].status == "open"                                      # stopped means stopped
    await positions.emergency_stop(engine, c.id, False)
    async with session() as s:
        assert (await s.get(TradingProfile, c.id)).auto_enabled is False
        sub = await s.get(Subscription, c.id)
        sub.expires_at = sub.started_at
    with pytest.raises(AppError, match="active subscription"):
        await engine.buy(c.id, mint, "t", "manual", key(), SOL // 20)
    await positions.monitor(engine)                                                        # the stop-loss of an open position keeps working
    await engine.drain()
    assert (await rows(Position))[0].status == "closed"


async def test_customers_are_isolated(world, engine, trader, analysed, signer_client, key):
    a, _, _ = await trader(1001)
    b, phantom_b, _ = await trader(1002)
    mint = await analysed()
    await engine.buy(a.id, mint, "t", "manual", key(), SOL // 20)
    pos = (await rows(Position))[0]
    with pytest.raises(AppError, match="does not exist"):
        await engine.sell(pos.id, 100, "t", "manual", key(), customer_id=b.id)
    taken = (await rows(wallets.Wallet))
    ext_a = next(w for w in taken if w.customer_id == a.id and w.kind == "external")
    text = await wallets.begin_connect(b, ext_a.address)
    with pytest.raises(AppError, match="does not belong"):
        await wallets.finish_connect(b, str(phantom_b.sign_message(text.encode())))


async def test_phantom_order_counts_only_with_the_customers_own_transaction(world, engine, customer, trader, analysed):
    c, phantom, _ = await trader()
    me, mint = str(phantom.pubkey()), await analysed()
    world.chain.fund(me, SOL)
    o, p = await engine.phantom_prepare(c.id, "buy", mint, SOL // 10)
    from solders.transaction import VersionedTransaction
    signed = VersionedTransaction(VersionedTransaction.from_bytes(b64decode(p.tx)).message, [phantom])
    sig = world.chain.send(b64encode(bytes(signed)).decode())
    await engine.phantom_submitted(c.id, o.id, sig)
    o = await engine.settle(o.id)
    assert o.status == "confirmed" and o.filled_tokens == Decimal(world.chain.tokens(me, mint))
    pos = (await rows(Position))[0]
    with pytest.raises(AppError, match="Only you can sell"):
        await engine.sell(pos.id, 100, "t", "auto", "x")
    # A foreign transaction does not become a position.
    o2, _ = await engine.phantom_prepare(c.id, "buy", mint, SOL // 10)
    foreign = next(s for s in world.chain.txs)
    with pytest.raises(AppError, match="already recorded"):
        await engine.phantom_submitted(c.id, o2.id, foreign)


async def test_price_impact_and_missing_data_stop_a_purchase(world, engine, trader, analysed, key):
    c, _, _ = await trader()
    mint = await analysed()
    world.impact = 0.09
    o = await engine.buy(c.id, mint, "t", "auto", key(), SOL // 20)
    assert o.status == "rejected" and "price impact would be 9.0%" in o.error and not world.chain.sent
    world.impact = 0.001
    world.down.add("jupiter.test")
    o = await engine.buy(c.id, mint, "t", "auto", key(), SOL // 20)
    assert o.status == "rejected" and "jupiter" in o.error
    assert WSOL


async def test_signer_backup_and_wrong_master_key(tmp_path):
    from cryptography.exceptions import InvalidTag

    from reportintel.signer.service import Signer
    owner = Keypair()
    text = f"Create.\n\nOwner: {owner.pubkey()}\nNonce: 1"
    a = Signer("m" * 40, str(tmp_path / "a.db"), None, backup_dir=str(tmp_path / "copies"))
    address = a.create(str(owner.pubkey()), text, str(owner.sign_message(text.encode())))
    copy = tmp_path / "copies/signer-latest.db"
    assert bytes(a._wallet(address)[0]) not in copy.read_bytes()
    restored = Signer("m" * 40, str(copy), None)                                     # the disk is gone, the copy takes over
    assert str(restored._wallet(address)[0].pubkey()) == address
    with pytest.raises(InvalidTag):
        Signer("x" * 40, str(copy), None)
    good = copy.read_bytes()
    with pytest.raises(RuntimeError, match="Restore the backup first"):               # an empty server must not replace the backup
        Signer("m" * 40, str(tmp_path / "new.db"), None, backup_dir=str(tmp_path / "copies"))
    assert copy.read_bytes() == good


async def test_the_signers_own_rpc_survives_a_rate_limit(monkeypatch):
    import httpx

    from reportintel.signer.service import OwnRpc
    answers = iter([httpx.Response(429), httpx.Response(200, json={"result": {"value": 7}})])
    rpc = OwnRpc(["https://rpc.test/"], httpx.MockTransport(lambda r: next(answers)))
    async def sleep(_): return None
    monkeypatch.setattr("reportintel.providers.http.asyncio.sleep", sleep)
    assert await rpc.balance("x") == 7
