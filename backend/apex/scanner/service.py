"""Runs the scanner over the market in the background and stores the results."""

import asyncio
import json
import logging
from typing import Any

from pydantic import BaseModel, Field, field_validator

from ..clock import now
from ..db import Database
from ..market.service import MarketService, UnknownAsset, split_id
from ..models import Candle
from ..net.cache import DataUnavailable
from .engine import DEFAULTS, LABELS, THRESHOLD_HELP, score

log = logging.getLogger("apex.scanner")
HISTORY = 200 * 86400


class FactorConfig(BaseModel):
    weight: float = Field(ge=0, le=100)
    threshold: float = Field(gt=0, le=1000)


class ScannerConfig(BaseModel):
    factors: dict[str, FactorConfig]

    @field_validator("factors")
    @classmethod
    def _known(cls, value):
        if unknown := set(value) - set(DEFAULTS):
            raise ValueError(f"unknown factors: {', '.join(sorted(unknown))}")
        for key in ("breakout", "trend", "divergence"):
            if key in value and not 2 <= value[key].threshold <= 50:
                raise ValueError(f"{LABELS[key]}: use between 2 and 50 bars")
        if value and sum(value.get(k, FactorConfig(**DEFAULTS[k])).weight for k in DEFAULTS) <= 0:
            raise ValueError("at least one weight must be above zero")
        return value


class ScannerService:
    def __init__(self, db: Database, market: MarketService, concurrency: int = 3, patience: float = 900):
        self.db, self.market = db, market
        # Crypto and stocks come from different sources, so a pause of one must not hold up the other.
        self._limits = {"crypto": asyncio.Semaphore(concurrency), "stock": asyncio.Semaphore(2)}
        self.patience, self._until = patience, 0.0
        self._lock = asyncio.Lock()
        self.progress: dict[str, Any] = {"running": False, "done": 0, "total": 0}

    def config(self) -> dict[str, Any]:
        saved = self.db.get_setting("scanner", {})
        return {k: {**v, **saved.get(k, {}), "label": LABELS[k], "help": THRESHOLD_HELP[k], "default": v} for k, v in DEFAULTS.items()}

    def save_config(self, config: ScannerConfig) -> dict[str, Any]:
        self.db.set_setting("scanner", {k: v.model_dump() for k, v in config.factors.items()})
        return self.config()

    async def _load(self, asset_id: str) -> tuple[str, list[Candle] | None, str]:
        async with self._limits["crypto" if asset_id.startswith("crypto") else "stock"]:
            try:
                candles, prov = await self.market.patiently(
                    asset_id, lambda: self.market.candles(asset_id, "1d", int(now()) - HISTORY), self._until)
                stale = prov.status == "stale"
                return asset_id, None if stale else candles, prov.source
            except (DataUnavailable, UnknownAsset) as exc:
                log.info("scanner skipped %s: %s", asset_id, exc)
                return asset_id, None, ""
            finally:
                self.progress["done"] += 1

    @staticmethod
    def _breadth(loaded: list[tuple[str, list[Candle] | None, str]]) -> dict[str, float]:
        up: dict[str, list[bool]] = {}
        for asset_id, candles, _ in loaded:
            closed = [c for c in candles or [] if c.closed][-2:]
            if len(closed) == 2:
                up.setdefault("crypto" if asset_id.startswith("crypto") else "stock", []).append(closed[1].close > closed[0].close)
        return {k: sum(v) / len(v) * 100 for k, v in up.items() if len(v) >= 10}

    async def run(self, asset_ids: list[str] | None = None) -> dict[str, Any]:
        """One scan at a time. A second request while one is running returns the running state."""
        if self._lock.locked():
            return {"started": False, **self.progress}
        async with self._lock:
            started = now()
            self._until = started + self.patience
            ids = asset_ids or await self.market.ids_for_scan()
            self.progress = {"running": True, "done": 0, "total": len(ids)}
            try:
                loaded = await asyncio.gather(*(self._load(a) for a in ids))
                breadth = self._breadth(loaded)
                config = self.db.get_setting("scanner", {})
                rows = []
                for asset_id, candles, source in loaded:
                    result = score(candles, breadth.get("crypto" if asset_id.startswith("crypto") else "stock"), config) if candles else None
                    if result:
                        ref = await self.market.asset(asset_id)
                        result |= {"asset": ref.model_dump(), "source": source}
                        rows.append((asset_id, result))
                with self.db.transaction():
                    run_id = self.db.execute("INSERT INTO scan_runs (started_at, finished_at, scanned, note) VALUES (?,?,?,?)", (
                        started, now(), len(rows), json.dumps({"requested": len(ids), "breadth": breadth})))
                    self.db.many("INSERT INTO scan_results VALUES (?,?,?,?,?)",
                                 [(run_id, a, r["score"], r["direction"], json.dumps(r)) for a, r in rows])
                    self.db.execute("DELETE FROM scan_runs WHERE id NOT IN (SELECT id FROM scan_runs ORDER BY id DESC LIMIT 50)")
                return {"started": True, "run_id": run_id, "scanned": len(rows), "requested": len(ids)}
            finally:
                self.progress["running"] = False

    def latest(self) -> dict[str, Any] | None:
        run = self.db.one("SELECT * FROM scan_runs ORDER BY id DESC LIMIT 1")
        if not run:
            return None
        previous = {r["asset_id"]: r["score"] for r in self.db.query(
            "SELECT asset_id, score FROM scan_results WHERE run_id=(SELECT MAX(id) FROM scan_runs WHERE id<?)", (run["id"],))}
        results = []
        for r in self.db.query("SELECT asset_id, payload FROM scan_results WHERE run_id=? ORDER BY score DESC", (run["id"],)):
            before = previous.get(r["asset_id"])
            item = json.loads(r["payload"])
            results.append({**item, "score_change": round(item["score"] - before, 1) if before is not None else None})
        note = json.loads(run["note"] or "{}")
        return {"run_id": run["id"], "started_at": run["started_at"], "finished_at": run["finished_at"], "scanned": run["scanned"],
                "requested": note.get("requested"), "breadth": note.get("breadth", {}), "results": results,
                "synthetic": self.market.settings.simulated}

    async def explain(self, asset_id: str) -> dict[str, Any] | None:
        """Score one asset now, with the market breadth of the last full scan."""
        kind, _ = split_id(asset_id)
        candles, prov = await self.market.candles(asset_id, "1d", int(now()) - HISTORY)
        run = self.db.one("SELECT note FROM scan_runs ORDER BY id DESC LIMIT 1")
        breadth = json.loads(run["note"] or "{}").get("breadth", {}) if run else {}
        group = "crypto" if kind == "crypto" else None if kind == "dex" else "stock"
        result = score(candles, breadth.get(group), self.db.get_setting("scanner", {}))
        return {**result, "provenance": prov.model_dump()} if result else None
