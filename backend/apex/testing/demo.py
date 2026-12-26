"""Fills the database of simulated mode with five weeks of use, by letting the clock run through them.

    python -m apex.testing.demo

It never touches the live database. Everything it writes is synthetic and marked as such.
"""

import asyncio
import random

import httpx

from .. import clock
from ..alerts.service import AlertRequest
from ..backtest.service import BacktestRequest
from ..backtest.strategy import PRESETS
from ..config import DataMode, Settings, get_settings
from ..container import Services
from ..db import Database
from ..paper.ledger import OrderError
from ..paper.service import OrderRequest
from .simulator import Simulator

DAY = 86400
PLAN = [(0, "crypto:bitcoin", "18000", "Trend"), (1, "etf:SPY", "15000", "Core"), (3, "stock:NVDA", "9000", "Trend"), (5, "crypto:ethereum", "8000", "Trend"),
        (8, "crypto:solana", "5000", "Breakout"), (12, "stock:AAPL", "7000", "Core"), (15, "crypto:dogecoin", "1500", "Breakout"), (20, "crypto:chainlink", "3000", "Breakout"),
        (24, "stock:MSFT", "6000", "Core")]
SALES = {10: ("crypto:solana", 0.5), 18: ("crypto:dogecoin", 1.0), 22: ("stock:NVDA", 0.4), 27: ("crypto:ethereum", 0.5), 31: ("crypto:chainlink", 1.0)}


def at(offset: float) -> None:
    clock.travel(0)
    clock.travel(offset)


async def build(settings: Settings, days: int = 35) -> None:
    if settings.data_mode != DataMode.SIMULATED:
        raise SystemExit("Demo data belongs in simulated mode only")
    for f in settings.data_dir.glob("apex-simulated.db*"):
        f.unlink()
    random.seed(7)
    waited = [0.0]

    async def sleep(seconds: float) -> None:
        waited[0] += seconds

    simulator = Simulator()
    simulator.ollama = True
    http, db = httpx.AsyncClient(transport=simulator.transport()), Database(settings.db_path)
    s = Services(settings, http, db, client_options={"sleep": sleep, "monotonic": lambda: waited[0]})
    try:
        at(-days * DAY)
        await s.paper.reset(100_000)
        for a in ("crypto:bitcoin", "crypto:ethereum", "stock:NVDA", "etf:SPY", "crypto:solana"):
            ref = await s.market.asset(a)
            db.execute("INSERT INTO watchlist_items VALUES (1,?,?,?,?,?)", (a, ref.symbol, ref.name, len(a), clock.now()))
        for step in range(days * 4 + 1):
            at(-days * DAY + step * DAY / 4)
            waited[0] += DAY / 4
            day, first = divmod(step, 4)
            try:
                for when, asset, amount, strategy in PLAN:
                    if first == 0 and when == day:
                        await s.paper.place(OrderRequest(asset_id=asset, side="buy", amount=amount, strategy=strategy))
                if first == 0 and day in SALES:
                    asset, part = SALES[day]
                    held = s.paper.positions().get(asset)
                    if held:
                        quantity = (held.quantity * int(part * 10) / 10).quantize(held.quantity)
                        await s.paper.place(OrderRequest(asset_id=asset, side="sell", quantity=str(quantity), strategy="Trend"))
            except OrderError as exc:
                print("order skipped:", exc)
            await s.paper.match()
            await s.paper.record_equity()
            if first == 1:
                await s.lab.run_auto()
                await s.lab.resolve()
        clock.travel(0)
        await s.lab.resolve()
        await s.news.refresh()
        await s.scanner.run()
        await s.paper.place(OrderRequest(asset_id="crypto:bitcoin", side="buy", type="limit", quantity="0.05", limit_price="90000", strategy="Dip"))
        for alert in (AlertRequest(kind="price_above", asset_id="crypto:bitcoin", threshold=1e6),
                      AlertRequest(kind="change_24h", asset_id="crypto:ethereum", threshold=8, repeat=True),
                      AlertRequest(kind="scanner_score", threshold=60, repeat=True), AlertRequest(kind="news", keyword="ETF", repeat=True)):
            await s.alerts.create(alert)
        at(-300)
        low = await s.alerts.create(AlertRequest(kind="price_above", asset_id="crypto:solana", threshold=1))
        db.execute("UPDATE alerts SET last_state=0 WHERE id=?", (low["id"],))
        await s.alerts.check()
        clock.travel(0)
        for preset in PRESETS[:2]:
            await s.backtests.run(BacktestRequest(strategy=preset["strategy"], assets=["crypto:bitcoin"], start=clock.now() - 1095 * DAY))
        p = await s.paper.portfolio()
        print(f"Simulated account: {p['equity']:,.2f} USD, {len(p['positions'])} positions, {len(s.lab.predictions(500))} forecasts")
    finally:
        await http.aclose()
        db.close()


if __name__ == "__main__":
    asyncio.run(build(get_settings()))
