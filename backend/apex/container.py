"""Builds the services once and hands them to the API."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from .ai.analyst import Analyst
from .ai.ollama import Ollama
from .alerts.service import AlertService
from .backtest.service import BacktestService
from .clock import now
from .config import Settings
from .db import Database
from .events import EventBus
from .lab.service import LabService
from .market.service import MarketService
from .memes.service import MemeService
from .net.cache import Cache, DataUnavailable
from .news.service import NewsService
from .paper.service import PaperService
from .providers import registry
from .push import PushService
from .scanner.service import ScannerService
from .scheduler import Scheduler
from .security import Access

# seconds: (default, minimum, maximum)
INTERVALS: dict[str, tuple[int, int, int]] = {
    "market": (120, 60, 3600), "news": (600, 300, 7200), "scanner": (1800, 600, 86400), "alerts": (60, 30, 3600), "orders": (30, 15, 600),
    "equity": (900, 300, 86400), "lab": (900, 300, 86400)}
UI_DEFAULTS: dict[str, Any] = {"tone": "charcoal", "direction": "green-red", "density": "compact", "motion": True, "analyst_open": True,
                               "nav_open": True, "activity_open": False}


@dataclass
class Services:
    settings: Settings
    http: httpx.AsyncClient
    db: Database
    events: EventBus = field(default_factory=EventBus)
    client_options: dict[str, Any] = field(default_factory=dict)  # tests replace the clock of the rate limiters

    def __post_init__(self):
        s, db = self.settings, self.db
        self.cache = Cache(db, s.simulated)
        self.providers = registry.build(s, self.http, db, **self.client_options)
        self.market = MarketService(s, db, self.cache, self.providers)
        clients = self.providers.clients
        self.news = NewsService(db, self.cache, clients["rss"], clients["gdelt"], s.simulated)
        self.scanner = ScannerService(db, self.market)
        self.memes = MemeService(db, self.cache, self.market, self.providers, s.simulated)
        self.paper = PaperService(db, self.market, self.events)
        self.backtests = BacktestService(db, self.market)
        self.ollama = Ollama(s, self.http, db)
        self.analyst = Analyst(db, self.market, self.news, self.scanner, self.paper, self.ollama)
        self.lab = LabService(db, self.market, self.ollama)
        self.push = PushService(db, s.data_dir)
        self.alerts = AlertService(db, self.market, self.news, self.scanner, self.events, self.push)
        self.access = Access(s, db)
        self.jobs = Scheduler()
        self._add_jobs()

    def interval(self, name: str) -> float:
        default, low, high = INTERVALS[name]
        return min(max(self.db.get_setting("intervals", {}).get(name, default), low), high)

    def _add_jobs(self) -> None:
        def every(name: str):
            return lambda: self.interval(name)

        async def market() -> None:
            until, failed = now() + 90, None
            for asset_id, load in (("crypto:bitcoin", self.market.crypto_table), ("index:^GSPC", self.market.indices),
                                   ("stock:AAPL", self.market.stock_table), ("etf:SPY", self.market.etfs)):
                try:
                    await self.market.patiently(asset_id, load, until)
                    self.events.publish("market")
                except DataUnavailable as exc:  # one missing table must not stop the others
                    failed = exc
            if failed:
                raise failed

        async def news() -> None:
            result = await self.news.refresh()
            if not result["feeds_ok"]:
                raise RuntimeError("no news feed answered")
            self.events.publish("news", result)

        async def scan() -> None:
            if not self.scanner.latest():  # first start: show the coins while the stocks still load
                await self.scanner.run([a for a in await self.market.ids_for_scan() if a.startswith("crypto:")])
                self.events.publish("scanner")
            run = await self.scanner.run()
            self.events.publish("scanner", {"scanned": run.get("scanned")})

        async def orders() -> None:
            if self.paper.open_orders():
                await self.paper.match()

        async def lab() -> None:
            if await self.lab.resolve() + await self.lab.run_auto():
                self.events.publish("lab")

        async def upkeep() -> None:
            self.cache.prune()
            today = datetime.now(UTC).strftime("%Y-%m-%d")
            folder = self.settings.data_dir / "backups"
            target = folder / f"{self.settings.db_path.stem}-{today}.db"
            if not target.exists():
                self.db.backup(target)
            for old in sorted(folder.glob(f"{self.settings.db_path.stem}-20*.db"))[:-7]:
                old.unlink()

        self.jobs.add("market", "Market tables", market, every("market"), delay=1)
        self.jobs.add("news", "News feeds", news, every("news"), delay=3)
        self.jobs.add("scanner", "Market scanner", scan, every("scanner"), delay=12, timeout=1500)
        self.jobs.add("orders", "Open paper orders", orders, every("orders"), delay=5)
        self.jobs.add("equity", "Paper account value", self.paper.record_equity, every("equity"), delay=20)
        self.jobs.add("alerts", "Alerts", self.alerts.check, every("alerts"), delay=25)
        self.jobs.add("lab", "Forecast lab", lab, every("lab"), delay=60, timeout=3000)
        self.jobs.add("upkeep", "Backup and clean-up", upkeep, 6 * 3600, delay=90)
