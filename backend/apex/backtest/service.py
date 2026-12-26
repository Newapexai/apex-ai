"""Loads history, runs a backtest and stores it."""

import asyncio
import json
from typing import Any

import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator

from ..clock import iso, now
from ..db import Database
from ..market.service import MarketService, split_id
from ..models import INTERVAL_SECONDS, Interval
from ..quant import risk
from . import engine
from .strategy import Strategy

MAX_BARS = 60_000


class BacktestRequest(BaseModel):
    strategy: Strategy
    assets: list[str] = Field(min_length=1, max_length=12)
    interval: Interval = "1d"
    start: float
    end: float | None = None
    starting_cash: float = Field(10_000, ge=100, le=1e9)
    fee_bps: float = Field(10, ge=0, le=500)
    slippage_bps: float = Field(5, ge=0, le=500)
    position_pct: float = Field(100, gt=0, le=100)
    max_positions: int = Field(1, ge=1, le=12)

    @field_validator("assets")
    @classmethod
    def _assets(cls, value):
        for a in value:
            if split_id(a)[0] == "dex":
                raise ValueError("DEX tokens have too little history to backtest")
        return list(dict.fromkeys(value))

    @model_validator(mode="after")
    def _range(self):
        step = INTERVAL_SECONDS[self.interval]
        if self.start < 0 or (self.end or now()) - self.start < 30 * step:
            raise ValueError("The date range must cover at least 30 bars")
        if ((self.end or now()) - self.start) / step * len(self.assets) > MAX_BARS:
            raise ValueError("Too much data: use a longer interval, fewer assets or a shorter period")
        return self


class BacktestService:
    def __init__(self, db: Database, market: MarketService):
        self.db, self.market = db, market

    async def run(self, req: BacktestRequest) -> dict[str, Any]:
        step = INTERVAL_SECONDS[req.interval]
        crypto_only = all(a.startswith("crypto") for a in req.assets)
        # Stocks trade on about 5 of 7 days, and only part of each day.
        stretch = 1.2 if crypto_only else 1.7 if req.interval in ("1d", "1w") else 6
        start, end = int(req.start) // step * step, int(req.end or now())
        first = start - int((req.strategy.warmup + 5) * step * stretch)
        series, sources, warnings = {}, [], []
        for asset_id in req.assets:
            candles, prov = await self.market.candles(asset_id, req.interval, first, end)
            bars = [c for c in candles if c.closed]
            ref = await self.market.asset(asset_id)
            inside = [c for c in bars if c.ts >= start]
            if len(inside) < 10:
                raise ValueError(f"{ref.symbol} has only {len(inside)} bars in this period")
            if req.strategy.needs_volume and any(c.volume is None for c in inside):
                raise ValueError(f"{prov.source} has no volume data for {ref.symbol}, but the strategy uses volume")
            if inside[0].ts > start + 7 * max(step, 86400):
                warnings.append(f"{ref.symbol} history starts on {iso(inside[0].ts)[:10]}, later than requested.")
            if prov.status == "stale":
                warnings.append(f"{ref.symbol} uses stored history; providers could not be reached.")
            series[asset_id] = {
                "ts": np.array([c.ts for c in bars]), **{k: np.array([getattr(c, k) for c in bars], float) for k in ("open", "high", "low", "close")},
                "volume": np.array([c.volume or 0.0 for c in bars], float)}
            sources.append({"asset_id": asset_id, "symbol": ref.symbol, "name": ref.name, "source": prov.source, "note": prov.note,
                            "bars": len(inside), "from": inside[0].ts, "to": inside[-1].ts})
        kind = "stock" if not any(a.startswith("crypto") for a in req.assets) else "crypto"
        per_year = risk.periods_per_year(kind, req.interval)
        out = await asyncio.to_thread(engine.run, series, req.strategy, start, req.starting_cash, req.fee_bps, req.slippage_bps,
                                      req.position_pct, req.max_positions, per_year)
        m = out["metrics"]
        if m["trades"] == 0:
            warnings.insert(0, "The entry rule never triggered.")
        elif m["trades"] < 30:
            warnings.insert(0, f"Only {m['trades']} trades. Results from fewer than 30 trades are mostly luck.")
        warnings.append("These assets were chosen with today's knowledge, which flatters past results (survivorship bias).")
        warnings.append("Trying many settings until one looks good fits the past, not the future.")
        half = len(out["equity"]) // 2
        eq = np.r_[req.starting_cash, out["equity"]]
        bench = np.r_[req.starting_cash, out["benchmark"]]
        halves = [{"label": label, "strategy": float((e[-1] / e[0] - 1) * 100), "benchmark": float((b[-1] / b[0] - 1) * 100)}
                  for label, e, b in (("First half", eq[:half + 1], bench[:half + 1]), ("Second half", eq[half:], bench[half:]))]
        n = len(out["timeline"])
        keep = sorted({*range(0, n, max(1, n // 1200)), n - 1})
        dd, bdd = risk.drawdown_series(out["equity"]), risk.drawdown_series(out["benchmark"])
        result = {
            "metrics": m, "benchmark_metrics": out["benchmark_metrics"], "halves": halves, "trades": out["trades"], "open_at_end": out["open_at_end"],
            "curve": [{"ts": out["timeline"][i], "equity": out["equity"][i], "benchmark": out["benchmark"][i], "drawdown": float(dd[i]),
                       "benchmark_drawdown": float(bdd[i])} for i in keep],
            "sources": sources, "warnings": warnings, "synthetic": self.market.settings.simulated}
        config = req.model_dump(mode="json")
        run_id = self.db.execute("INSERT INTO backtests (created_at, name, config, result) VALUES (?,?,?,?)",
                                 (now(), req.strategy.name, json.dumps(config), json.dumps(result)))
        return {"id": run_id, "created_at": now(), "name": req.strategy.name, "config": config, "result": result}

    def list(self) -> list[dict[str, Any]]:
        return [{"id": r["id"], "created_at": r["created_at"], "name": r["name"], "assets": json.loads(r["config"])["assets"],
                 "interval": json.loads(r["config"])["interval"], "metrics": json.loads(r["m"])}
                for r in self.db.query("SELECT id, created_at, name, config, json_extract(result,'$.metrics') m FROM backtests ORDER BY id DESC LIMIT 100")]

    def get(self, run_id: int) -> dict[str, Any] | None:
        r = self.db.one("SELECT * FROM backtests WHERE id=?", (run_id,))
        return {**r, "config": json.loads(r["config"]), "result": json.loads(r["result"])} if r else None

    def delete(self, run_id: int) -> bool:
        return bool(self.db.execute("DELETE FROM backtests WHERE id=?", (run_id,)))
