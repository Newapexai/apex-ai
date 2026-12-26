import random
from decimal import Decimal as D

import pytest

from apex import clock
from apex.clock import now
from apex.events import EventBus
from apex.market import hours
from apex.models import Provenance, Quote
from apex.paper import service as paper_service
from apex.paper.ledger import Costs, OrderError, Position, execute, money, positions_from_fills, whole_units
from apex.paper.service import OrderRequest, PaperConfig, PaperService

FREE = Costs(D(0), D(0), False)


# --- ledger ---------------------------------------------------------------------------------------------
def test_execution_costs_by_hand():
    buy = execute("buy", D(100), D(10), Costs(D(10), D(50), False))
    assert (buy.price, buy.gross, buy.fee, buy.slippage_cost) == (D("100.5"), D(1005), D("1.005"), D(5))
    sell = execute("sell", D(100), D(10), Costs(D(10), D(50), False))
    assert sell.price == D("99.5") and sell.cash_effect["sell"] == D(995) - D("0.995")


def test_size_impact():
    book = execute("buy", D(1), D(10_000), Costs(D(0), D(0)), volume_24h=D(1_000_000))
    assert float(book.slippage_pct) == pytest.approx(0.1)
    pool = execute("sell", D(1), D(1000), Costs(D(0), D(0)), liquidity=D(100_000))
    assert float(pool.slippage_pct) == pytest.approx(-2)
    with pytest.raises(OrderError, match="too large"):
        execute("buy", D(1), D(50_000), Costs(D(0), D(0)), liquidity=D(100_000))


def test_limit_is_never_exceeded():
    assert execute("buy", D(100), D(1), Costs(D(0), D(100), False), limit=D("100.2")).price == D("100.2")
    assert execute("sell", D(100), D(1), Costs(D(0), D(100), False), limit=D("99.9")).price == D("99.9")


def test_average_cost_by_hand():
    p = Position("a", "A")
    p.buy(D(10), D(1000), D(1), 1)
    p.buy(D(10), D(2000), D(2), 2)
    assert p.average_cost == D("150.15")
    assert p.sell(D(5), D(1000), D(1)) == D(1000) - 1 - D("750.75")
    assert p.quantity == 15 and p.cost == D("2252.25")
    with pytest.raises(OrderError):
        p.sell(D(16), D(1), D(0))


def test_books_balance_for_random_histories():
    rnd = random.Random(11)
    for _ in range(60):
        start = cash = D(10_000)
        fills, book = [], {}
        for i in range(80):
            asset = rnd.choice("xyz")
            price = D(str({"x": 1e-9, "y": 0.37, "z": 61234.5}[asset] * rnd.uniform(.5, 2)))
            held = book.get(asset, D(0))
            side = "sell" if held and rnd.random() < .5 else "buy"
            quantity = held if side == "sell" and rnd.random() < .3 else money(
                held * D(str(rnd.random()))) if side == "sell" else (cash * D(str(rnd.random() * .3)) / price)
            quantity = whole_units(quantity)
            if quantity <= 0:
                continue
            ex = execute(side, price, quantity, Costs(D(13), D(7), False))
            if side == "buy" and ex.gross + ex.fee > cash:
                continue
            cash += ex.cash_effect[side]
            book[asset] = held + (quantity if side == "buy" else -quantity)
            fills.append({"asset_id": asset, "symbol": asset, "side": side, "quantity": str(quantity), "price": str(ex.price), "fee": str(ex.fee),
                          "ts": i, "strategy": ""})
        positions = positions_from_fills(fills)
        assert cash + sum(p.cost for p in positions.values()) == start + sum(p.realized for p in positions.values())
        assert all(positions[a].quantity == q for a, q in book.items() if a in positions) and cash >= 0


# --- service --------------------------------------------------------------------------------------------
class FixedMarket:
    """A market whose price the test sets by hand."""

    def __init__(self, settings):
        self.settings, self.price, self.status, self.age = settings, 100.0, "live", 0
        self.volume = None

    async def quote(self, asset_id):
        kind = asset_id.split(":")[0]
        return Quote(asset_id=asset_id, symbol=asset_id.split(":")[1][:4].upper(), name="X", kind=kind, price=self.price, volume_24h=self.volume,
                     provenance=Provenance(source="Test", fetched_at=now() - self.age, status=self.status))


@pytest.fixture
def fixed(settings):
    return FixedMarket(settings)


@pytest.fixture
def paper(db, fixed):
    service = PaperService(db, fixed, EventBus())
    service.save_config(PaperConfig(starting_cash=10_000, fee_crypto_bps=10, slippage_bps=0, size_impact=False))
    return service


@pytest.fixture
async def account(paper):
    await paper.reset()
    return paper


def order(side="buy", **kw):
    return OrderRequest(**{"asset_id": "crypto:bitcoin", "side": side, **({} if "amount" in kw else {"quantity": "10"}), **kw})


async def test_round_trip(account, fixed):
    done = await account.place(order())
    assert done["status"] == "filled"
    p = await account.portfolio()
    assert p["cash"] == pytest.approx(10_000 - 1000 - 1) and p["equity"] == pytest.approx(9_999) and p["unrealized"] == pytest.approx(-1)
    fixed.price = 120
    assert (await account.portfolio())["unrealized"] == pytest.approx(199)
    await account.place(order("sell", strategy="swing"))
    p = await account.portfolio()
    assert p["positions"] == [] and p["realized"] == pytest.approx(1200 - 1.2 - 1001) and p["equity"] == p["cash"] == pytest.approx(10_197.8)
    perf = account.performance()
    assert perf["closed_trades"] == 1 and perf["win_rate"] == 100 and {s["strategy"] for s in perf["strategies"]} == {"Untagged", "swing"}


async def test_spending_an_amount_never_costs_more(account):
    await account.place(order(amount="1000"))
    spent = 10_000 - (await account.portfolio())["cash"]
    assert 999.99 < spent <= 1000


async def test_preview_equals_fill(account):
    preview = await account.preview(order(amount="2500"))
    await account.place(order(amount="2500"))
    assert (await account.portfolio())["cash"] == pytest.approx(preview["cash_after"], abs=1e-6)


async def test_cannot_overspend_or_oversell(account):
    with pytest.raises(OrderError, match="available"):
        await account.place(order(quantity="100"))
    with pytest.raises(OrderError, match="available"):
        await account.place(order("sell"))
    assert "only" in (await account.preview(order(quantity="500")))["problem"]
    for bad in ("0", "-5", "abc", "NaN", "Infinity", "1e30"):
        with pytest.raises(OrderError):
            await account.place(order(quantity=bad))
    with pytest.raises(OrderError, match="either"):
        await account.place(order(amount="5", quantity="5"))


async def test_limit_order_waits_reserves_and_fills_when_touched(account, fixed):
    placed = await account.place(order(type="limit", limit_price="90", quantity="100"))
    assert placed["status"] == "open"
    assert (await account.portfolio())["available_cash"] == pytest.approx(10_000 - 9000 - 9)
    with pytest.raises(OrderError):
        await account.place(order(quantity="50"))
    clock.travel(5)
    assert await account.match() == 0
    fixed.price = 88
    assert await account.match() == 1
    assert D(account.fills()[0]["price"]) == 88 and account.open_orders() == []


async def test_old_price_cannot_fill_a_new_limit_order(account, fixed):
    await account.place(order(type="limit", limit_price="90", quantity="1"))
    fixed.price, fixed.age = 80, 60
    assert await account.match() == 0


async def test_sell_limit_reserves_quantity_and_cancel_releases_it(account):
    await account.place(order())
    waiting = await account.place(order("sell", type="limit", limit_price="150"))
    with pytest.raises(OrderError):
        await account.place(order("sell"))
    assert await account.cancel(waiting["id"]) and not await account.cancel(waiting["id"])
    assert (await account.place(order("sell")))["status"] == "filled"


async def test_stale_price_is_refused(account, fixed):
    fixed.status = "stale"
    with pytest.raises(OrderError, match="current price"):
        await account.place(order())
    with pytest.raises(OrderError, match="ETF"):
        await account.place(order(asset_id="index:^GSPC"))


async def test_stock_order_waits_for_the_open(account, fixed, monkeypatch):
    state = {"open": False, "reason": "Weekend", "next_open": now() + 3600, "closes_at": None}
    monkeypatch.setattr(paper_service, "market_status", lambda: state)
    placed = await account.place(order(asset_id="stock:AAPL"))
    assert placed["status"] == "open" and (await account.preview(order(asset_id="stock:AAPL")))["waits_for"] == "market open"
    assert await account.match() == 0
    state["open"] = True
    clock.travel(60)
    assert await account.match() == 1
    assert hours.market_status  # the real calendar is tested in test_market.py


async def test_reset_keeps_old_account(account, db):
    await account.place(order())
    await account.reset(5000)
    p = await account.portfolio()
    assert p["equity"] == 5000 and p["positions"] == [] and db.one("SELECT COUNT(*) n FROM paper_fills")["n"] == 1


async def test_drawdown_and_survival_after_restart(account, fixed, db):
    await account.place(order(quantity="50"))
    for price in (150, 75, 90):
        clock.travel(3600)
        fixed.price = price
        await account.record_equity()
    peak, low = 10_000 - 5 + 50 * 50, 10_000 - 5 - 25 * 50
    assert account.performance()["max_drawdown"] == pytest.approx((low / peak - 1) * 100)
    again = PaperService(db, fixed, EventBus())
    assert (await again.portfolio())["equity"] == pytest.approx(10_000 - 5 - 10 * 50)


async def test_against_the_simulated_market(db, market):
    service = PaperService(db, market, EventBus())
    await service.place(OrderRequest(asset_id="crypto:pepe", side="buy", amount="500"))
    pair = next(p for p in await market.p.geckoterminal.trending() if p.base_symbol == "SIMMOON")
    await service.place(OrderRequest(asset_id=pair.key, side="buy", amount="1000"))
    p = await service.portfolio()
    assert len(p["positions"]) == 2 and p["complete"] and p["synthetic"] and 99_900 < p["equity"] < 100_000
    assert all(f["synthetic"] for f in service.fills())
