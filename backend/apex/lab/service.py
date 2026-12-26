"""AI performance lab: record forecasts, wait, compare with what happened, and never touch the record again."""

import hashlib
import json
import logging
import math
from typing import Any, Literal

import numpy as np

from ..ai.evidence import Evidence, fmt_pct, fmt_price
from ..ai.ollama import AIUnavailable, Ollama
from ..clock import iso, now
from ..db import Database
from ..market.service import MarketService, UnknownAsset, split_id
from ..models import INTERVAL_SECONDS
from ..net.cache import DataUnavailable
from ..quant.snapshot import snapshot

log = logging.getLogger("apex.lab")
HORIZONS = {"24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
Horizon = Literal["24h", "7d", "30d"]
BASELINE = "rules-v1"
COLUMNS = ("created_at", "due_at", "author", "batch", "asset_id", "symbol", "horizon", "direction", "expected_return", "confidence", "flat_band",
           "price", "price_source", "price_as_of", "regime", "rationale", "synthetic")
SCHEMA = {"type": "object", "required": ["direction", "expected_return_pct", "confidence", "rationale"], "properties": {
    "direction": {"type": "string", "enum": ["up", "down", "flat"]}, "expected_return_pct": {"type": "number"},
    "confidence": {"type": "number", "minimum": 0, "maximum": 1}, "rationale": {"type": "string"}}}
REAL_COLUMNS = {"created_at", "due_at", "expected_return", "confidence", "flat_band", "price", "price_as_of"}
DEFAULT_AUTO = {"enabled": True, "use_ai": True, "horizons": ["24h", "7d"],
                "assets": ["crypto:bitcoin", "crypto:ethereum", "crypto:solana", "etf:SPY", "stock:NVDA"]}


def as_stored(column: str, value: Any) -> Any:
    """The value exactly as SQLite gives it back: 0 comes back as 0.0 from a REAL column, and so does -0.0."""
    return value if column not in REAL_COLUMNS or value is None else float(value) + 0.0


def row_hash(prev: str, row: dict[str, Any]) -> str:
    return hashlib.sha256((prev + json.dumps([as_stored(c, row[c]) for c in COLUMNS], separators=(",", ":"))).encode()).hexdigest()


def wilson(hits: int, n: int) -> tuple[float, float] | None:
    """95% confidence interval for a share."""
    if not n:
        return None
    z, p = 1.96, hits / n
    mid, spread = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (mid - spread) / (1 + z * z / n), (mid + spread) / (1 + z * z / n)


def judge(direction: str, actual: float, band: float) -> bool:
    """Up and down are right when the sign is right. Flat is right when the move stayed inside the band."""
    return abs(actual) <= band if direction == "flat" else actual > 0 if direction == "up" else actual < 0


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Rows are resolved predictions of one author."""
    n = len(rows)
    if not n:
        return {"resolved": 0}
    hits = sum(r["correct"] for r in rows)
    error = float(np.mean([abs(r["expected_return"] - r["actual_return"]) for r in rows]))
    no_change = float(np.mean([abs(r["actual_return"]) for r in rows]))
    bins = []
    for low in (0.0, 0.5, 0.55, 0.6, 0.7, 0.8, 0.9):
        high = {0.0: 0.5, 0.5: 0.55, 0.55: 0.6, 0.6: 0.7, 0.7: 0.8, 0.8: 0.9, 0.9: 1.01}[low]
        inside = [r for r in rows if low <= r["confidence"] < high]
        if inside:
            bins.append({"from": low, "to": min(high, 1.0), "n": len(inside), "said": float(np.mean([r["confidence"] for r in inside])),
                         "was": sum(r["correct"] for r in inside) / len(inside)})
    ci = wilson(hits, n)
    return {"resolved": n, "accuracy": hits / n, "accuracy_low": ci[0], "accuracy_high": ci[1], "error": error, "error_no_change": no_change,
            "skill": 1 - error / no_change if no_change else None, "brier": float(np.mean([(r["confidence"] - r["correct"]) ** 2 for r in rows])),
            "calibration": bins, "enough": n >= 30}


class LabService:
    def __init__(self, db: Database, market: MarketService, ollama: Ollama):
        self.db, self.market, self.ollama = db, market, ollama

    # --- recording --------------------------------------------------------------------------------------
    def record(self, row: dict[str, Any]) -> dict[str, Any]:
        with self.db.transaction():
            last = self.db.one("SELECT hash FROM predictions ORDER BY id DESC LIMIT 1")
            prev = last["hash"] if last else "genesis"
            values = [as_stored(c, row[c]) for c in COLUMNS]
            new = self.db.execute(f"INSERT INTO predictions ({','.join(COLUMNS)}, prev_hash, hash) VALUES ({','.join('?' * (len(COLUMNS) + 2))})",  # noqa: S608
                                  (*values, prev, row_hash(prev, row)))
        return self.db.one("SELECT * FROM predictions WHERE id=?", (new,))

    def verify(self) -> dict[str, Any]:
        """Recompute the chain. Any later change to any prediction breaks it."""
        prev, rows = "genesis", self.db.query("SELECT * FROM predictions ORDER BY id")
        for r in rows:
            if r["prev_hash"] != prev or r["hash"] != row_hash(prev, r):
                return {"ok": False, "checked": len(rows), "broken_at": r["id"]}
            prev = r["hash"]
        return {"ok": True, "checked": len(rows), "broken_at": None}

    async def forecast(self, asset_id: str, horizon: Horizon, use_ai: bool = True) -> dict[str, Any]:
        kind, _ = split_id(asset_id)
        if kind == "dex":
            raise ValueError("DEX tokens are too young and too thin for forecasts that can be checked fairly")
        quote = await self.market.quote(asset_id)
        if quote.provenance.status == "stale":
            raise DataUnavailable(quote.symbol, ["the last price is too old to start a forecast from"])
        candles, _ = await self.market.candles(asset_id, "1d", int(now()) - 420 * 86400)
        snap = snapshot(candles, kind, "1d")
        if snap["bars"] < 60 or not snap.get("volatility"):
            raise DataUnavailable(quote.symbol, ["not enough price history for a forecast"])
        days = HORIZONS[horizon] / 86400
        year = 365 if kind == "crypto" else 252
        sigma = snap["volatility"] * math.sqrt(days * (1 if kind == "crypto" else 5 / 7) / year)
        band = max(0.25, 0.25 * sigma)
        base = {"created_at": now(), "due_at": now() + HORIZONS[horizon], "batch": f"{asset_id}@{int(now())}", "asset_id": asset_id,
                "symbol": quote.symbol, "horizon": horizon, "flat_band": round(band, 4), "price": quote.price, "price_source": quote.provenance.source,
                "price_as_of": quote.provenance.as_of or quote.provenance.fetched_at, "regime": snap["regime"]["label"],
                "synthetic": int(quote.provenance.synthetic)}
        out = {"predictions": [self.record({**base, **self._rules(snap, sigma)})], "ai_error": None}
        if use_ai:
            try:
                out["predictions"].append(self.record({**base, **await self._ai(quote, snap, horizon, sigma)}))
            except AIUnavailable as exc:
                out["ai_error"] = str(exc)
        return out

    @staticmethod
    def _rules(s: dict[str, Any], sigma: float) -> dict[str, Any]:
        """A deliberately simple trend-following baseline, for comparison with the AI."""
        votes = []
        if s["ema50"]:
            votes.append((1 if s["price"] > s["ema50"] else -1, "price against EMA 50"))
        if s["ema20"] and s["ema50"]:
            votes.append((1 if s["ema20"] > s["ema50"] else -1, "EMA 20 against EMA 50"))
        if s["macd_hist"] is not None:
            votes.append((1 if s["macd_hist"] > 0 else -1, "MACD histogram"))
        if s["rsi14"] is not None and (s["rsi14"] > 75 or s["rsi14"] < 25):
            votes.append((-1 if s["rsi14"] > 75 else 1, "RSI extreme"))
        score = sum(v for v, _ in votes) / max(len(votes), 1)
        direction = "up" if score > 0.3 else "down" if score < -0.3 else "flat"
        return {"author": BASELINE, "direction": direction, "expected_return": round(0 if direction == "flat" else 0.25 * sigma * score, 4),
                "confidence": round(0.5 + 0.06 * abs(score), 4),
                "rationale": "Votes: " + ", ".join(f"{name} {'+' if v > 0 else '−'}" for v, name in votes)}

    async def _ai(self, quote: Any, s: dict[str, Any], horizon: str, sigma: float) -> dict[str, Any]:
        ev = Evidence()
        ev.fact("price", fmt_price(quote.price), quote.provenance)
        for label, text in (("change over 7 days", fmt_pct(s["change_7"])), ("change over 30 days", fmt_pct(s["change_30"])), ("RSI 14", f"{s['rsi14']:.1f}"),
                            ("EMA 20 / EMA 50", f"{fmt_price(s['ema20'])} / {fmt_price(s['ema50'])}"), ("market condition", s["regime"]["label"]),
                            ("typical move for this horizon", f"±{sigma:.1f}% (one standard deviation)")):
            ev.calc(label, text)
        status = await self.ollama.status()
        answer = await self.ollama.structured([
            {"role": "system", "content": "You make forecasts that will be scored later. Use only the evidence. Short-term moves are close to random, so an "
                                          "honest confidence is usually between 0.50 and 0.60. Answer in the requested JSON format. Keep the rationale under 40 words."},
            {"role": "user", "content": f"Asset: {quote.name} ({quote.symbol})\nHorizon: {horizon}\n\n{ev.prompt()}\n\nForecast the return over the horizon in percent."}],
            SCHEMA)
        try:
            direction, expected, confidence = answer["direction"], float(answer["expected_return_pct"]), float(answer["confidence"])
        except (KeyError, TypeError, ValueError) as exc:
            raise AIUnavailable("The model's forecast was incomplete and was not recorded") from exc
        consistent = direction in ("up", "down", "flat") and (direction == "flat" or (expected > 0) == (direction == "up"))
        if not (math.isfinite(expected) and 0 <= confidence <= 1 and consistent and abs(expected) <= 4 * sigma):
            raise AIUnavailable("The model's forecast contradicted itself or was implausibly large, so it was not recorded")
        return {"author": f"ai:{status['model']}", "direction": direction, "expected_return": round(expected, 4), "confidence": round(confidence, 4),
                "rationale": str(answer.get("rationale", ""))[:500]}

    # --- resolving --------------------------------------------------------------------------------------
    async def resolve(self) -> int:
        done = 0
        due = self.db.query("SELECT p.* FROM predictions p LEFT JOIN prediction_outcomes o ON o.prediction_id=p.id WHERE o.prediction_id IS NULL "
                            "AND p.due_at<=? ORDER BY p.due_at LIMIT 200", (now(),))
        for p in due:
            interval = "1d" if p["horizon"] == "30d" else "1h"
            step = INTERVAL_SECONDS[interval]
            try:
                candles, prov = await self.market.candles(p["asset_id"], interval, int(p["due_at"]) - 3 * step, int(p["due_at"]) + 12 * 86400)
            except (DataUnavailable, UnknownAsset) as exc:
                log.info("prediction %s waits for data: %s", p["id"], exc)
                continue
            # The first bar that closed at or after the due time. Never an earlier one.
            bar = next((c for c in candles if c.closed and c.ts + step >= p["due_at"]), None)
            if not bar:
                continue
            actual = (bar.close / p["price"] - 1) * 100
            correct = judge(p["direction"], actual, p["flat_band"])
            real = "flat" if abs(actual) <= p["flat_band"] else "up" if actual > 0 else "down"
            self.db.execute("INSERT INTO prediction_outcomes VALUES (?,?,?,?,?,?,?,?)", (
                p["id"], now(), bar.close, bar.ts + step, prov.source, actual, real, int(correct)))
            done += 1
        return done

    def auto_config(self) -> dict[str, Any]:
        return {**DEFAULT_AUTO, **self.db.get_setting("lab_auto", {})}

    async def run_auto(self) -> int:
        """Once a day, forecast the chosen assets so that a track record builds up."""
        cfg = self.auto_config()
        if not cfg["enabled"] or iso(now())[:10] == self.db.get_setting("lab_auto_day"):
            return 0
        made = 0
        for asset_id in cfg["assets"]:
            for horizon in cfg["horizons"]:
                try:
                    made += len((await self.forecast(asset_id, horizon, cfg["use_ai"]))["predictions"])
                except (DataUnavailable, UnknownAsset, ValueError) as exc:
                    log.info("no automatic forecast for %s: %s", asset_id, exc)
        if made:
            self.db.set_setting("lab_auto_day", iso(now())[:10])
        return made

    # --- reading ----------------------------------------------------------------------------------------
    def _resolved(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT p.*, o.actual_return, o.actual_direction, o.correct FROM predictions p "
                             "JOIN prediction_outcomes o ON o.prediction_id=p.id ORDER BY p.id")

    def overview(self) -> dict[str, Any]:
        rows = self._resolved()
        counts = {r["author"]: r["n"] for r in self.db.query("SELECT author, COUNT(*) n FROM predictions GROUP BY author")}
        authors = []
        for author in sorted(counts, key=lambda a: (a == BASELINE, a)):
            mine = [r for r in rows if r["author"] == author]
            groups = {}
            for name, key in (("asset", "symbol"), ("horizon", "horizon"), ("regime", "regime")):
                groups[name] = [{"key": k, **{x: y for x, y in summarise([r for r in mine if r[key] == k]).items() if x != "calibration"}}
                                for k in sorted({r[key] for r in mine})]
            authors.append({"author": author, "is_ai": author.startswith("ai:"), "total": counts[author], **summarise(mine), "by": groups})
        return {"authors": authors, "pending": self.db.one("SELECT COUNT(*) n FROM predictions WHERE id NOT IN "
                "(SELECT prediction_id FROM prediction_outcomes)")["n"], "integrity": self.verify(), "auto": self.auto_config(),
                "synthetic": self.market.settings.simulated}

    def predictions(self, limit: int = 100, before: int | None = None) -> list[dict[str, Any]]:
        return self.db.query(
            "SELECT p.*, o.resolved_at, o.price AS actual_price, o.price_ts, o.actual_return, o.actual_direction, o.correct FROM predictions p "
            "LEFT JOIN prediction_outcomes o ON o.prediction_id=p.id WHERE p.id<? ORDER BY p.id DESC LIMIT ?", (before or 2**62, limit))
