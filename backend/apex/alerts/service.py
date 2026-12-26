"""Alerts fire when a condition becomes true, not while it stays true, and never on stale data."""

import logging
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from ..clock import now
from ..db import Database
from ..events import EventBus
from ..market.service import MarketService, UnknownAsset, split_id
from ..net.cache import DataUnavailable
from ..news.service import NewsService
from ..push import PushService
from ..quant.snapshot import snapshot
from ..scanner.service import ScannerService

log = logging.getLogger("apex.alerts")
Kind = Literal["price_above", "price_below", "change_24h", "volume_ratio", "volatility", "news", "scanner_score"]
LABELS = {"price_above": "Price above", "price_below": "Price below", "change_24h": "24 h move", "volume_ratio": "Unusual volume",
          "volatility": "Volatility", "news": "News", "scanner_score": "Scanner score"}


class AlertRequest(BaseModel):
    kind: Kind
    asset_id: str | None = None
    threshold: float | None = Field(None, gt=0, lt=1e15)
    keyword: str | None = Field(None, max_length=80)
    repeat: bool = False
    cooldown_s: int = Field(3600, ge=60, le=7 * 86400)

    @model_validator(mode="after")
    def _complete(self):
        self.keyword = (self.keyword or "").strip() or None
        if self.asset_id:
            split_id(self.asset_id)
        if self.kind == "news":
            if not self.asset_id and not self.keyword:
                raise ValueError("Choose an asset or enter a word to watch for")
        elif self.threshold is None:
            raise ValueError("Enter a value")
        elif self.kind != "scanner_score" and not self.asset_id:
            raise ValueError("Choose an asset")
        return self


class AlertService:
    def __init__(self, db: Database, market: MarketService, news: NewsService, scanner: ScannerService, events: EventBus, push: PushService):
        self.db, self.market, self.news, self.scanner, self.events, self.push = db, market, news, scanner, events, push

    async def create(self, req: AlertRequest) -> dict[str, Any]:
        symbol = (await self.market.asset(req.asset_id)).symbol if req.asset_id else None
        new = self.db.execute(
            "INSERT INTO alerts (created_at, kind, asset_id, symbol, threshold, keyword, repeat, cooldown_s, cursor) VALUES (?,?,?,?,?,?,?,?,?)",
            (now(), req.kind, req.asset_id, symbol, req.threshold, req.keyword, int(req.repeat), req.cooldown_s, now()))
        alert = self.db.one("SELECT * FROM alerts WHERE id=?", (new,))
        already = False
        if req.kind not in ("news", "scanner_score"):
            try:
                already, _ = await self._measure(alert)
                self.db.execute("UPDATE alerts SET last_state=? WHERE id=?", (int(already), new))
            except (DataUnavailable, UnknownAsset):
                pass
        return {**self.db.one("SELECT * FROM alerts WHERE id=?", (new,)), "already_true": bool(already)}

    def list(self) -> list[dict[str, Any]]:
        return [{**a, "label": LABELS[a["kind"]]} for a in self.db.query("SELECT * FROM alerts ORDER BY enabled DESC, id DESC")]

    def set_enabled(self, alert_id: int, enabled: bool) -> bool:
        return bool(self.db.execute("UPDATE alerts SET enabled=?, last_state=NULL, cursor=? WHERE id=?", (int(enabled), now(), alert_id)))

    def delete(self, alert_id: int) -> bool:
        return bool(self.db.execute("DELETE FROM alerts WHERE id=?", (alert_id,)))

    def history(self, limit: int = 100) -> dict[str, Any]:
        return {"events": self.db.query("SELECT * FROM alert_events ORDER BY id DESC LIMIT ?", (limit,)),
                "unread": self.db.one("SELECT COUNT(*) n FROM alert_events WHERE read=0")["n"]}

    def mark_read(self) -> None:
        self.db.execute("UPDATE alert_events SET read=1 WHERE read=0")
        self.events.publish("alerts", {"kind": "read"})

    async def _measure(self, a: dict[str, Any]) -> tuple[bool, str]:
        """(condition holds, sentence). Raises DataUnavailable instead of judging old data."""
        limit = a["threshold"]
        if a["kind"] in ("price_above", "price_below", "change_24h"):
            q = await self.market.quote(a["asset_id"])
            if q.provenance.status == "stale":
                raise DataUnavailable(q.symbol, ["the price is stale"])
            if a["kind"] == "change_24h":
                if q.change_pct is None:
                    raise DataUnavailable(q.symbol, ["no 24 h change"])
                return abs(q.change_pct) >= limit, f"{q.symbol} moved {q.change_pct:+.2f}% (limit {limit:g}%). Price {q.price:,.8g} USD, {q.provenance.source}."
            hit = q.price >= limit if a["kind"] == "price_above" else q.price <= limit
            return hit, f"{q.symbol} is at {q.price:,.8g} USD (limit {limit:,.8g}), {q.provenance.source}."
        candles, prov = await self.market.candles(a["asset_id"], "1d", int(now()) - 120 * 86400)
        if prov.status == "stale":
            raise DataUnavailable(a["symbol"], ["the history is stale"])
        s = snapshot(candles, a["asset_id"].split(":")[0], "1d")
        value = s.get("volume_ratio" if a["kind"] == "volume_ratio" else "atr_pct")
        if value is None:
            raise DataUnavailable(a["symbol"], ["not enough data"])
        text = (f"{a['symbol']} volume is {value:.1f} times its 20-day average (limit {limit:g})." if a["kind"] == "volume_ratio" else
                f"{a['symbol']} average daily range is {value:.1f}% of its price (limit {limit:g}%).")
        return value >= limit, text

    async def _fire(self, a: dict[str, Any], text: str, link: str) -> None:
        title = f"{a['symbol'] or a['keyword'] or 'Market'}: {LABELS[a['kind']].lower()}"
        if self.market.settings.simulated:
            title = f"[Simulated data] {title}"
        new = self.db.execute("INSERT INTO alert_events (ts, alert_id, kind, asset_id, title, body, link) VALUES (?,?,?,?,?,?,?)",
                              (now(), a["id"], a["kind"], a["asset_id"], title, text, link))
        self.db.execute("UPDATE alerts SET last_fired_at=?, enabled=? WHERE id=?", (now(), int(a["repeat"]), a["id"]))
        self.events.publish("alerts", {"kind": "fired", "id": new, "title": title, "body": text, "link": link})
        await self.push.send(title, text, link)

    async def check(self) -> int:
        fired = 0
        for a in self.db.query("SELECT * FROM alerts WHERE enabled=1"):
            cooling = a["last_fired_at"] and now() - a["last_fired_at"] < a["cooldown_s"]
            try:
                if a["kind"] == "news":
                    if cooling:
                        continue  # the cursor stays, so stories that arrive meanwhile are reported afterwards
                    fired += await self._check_news(a)
                elif a["kind"] == "scanner_score":
                    if cooling:
                        continue
                    fired += await self._check_scanner(a)
                else:
                    hit, text = await self._measure(a)
                    crossed = hit and a["last_state"] == 0
                    if crossed and cooling:
                        continue
                    self.db.execute("UPDATE alerts SET last_state=? WHERE id=?", (int(hit), a["id"]))
                    if crossed:
                        await self._fire(a, text, f"/asset/{a['asset_id']}")
                        fired += 1
            except (DataUnavailable, UnknownAsset) as exc:
                log.info("alert %s waits: %s", a["id"], exc)
        return fired

    async def _check_news(self, a: dict[str, Any]) -> int:
        stories = [s for s in self.news.list(asset=a["asset_id"], text=a["keyword"], limit=50)["stories"] if s["fetched_at"] > a["cursor"]]
        if not stories:
            return 0
        self.db.execute("UPDATE alerts SET cursor=? WHERE id=?", (max(s["fetched_at"] for s in stories), a["id"]))
        # The first download brings in old stories; those are not news.
        recent = [s for s in stories if (s["published_at"] or s["fetched_at"]) > now() - 86400]
        if not recent:
            return 0
        more = f" (+{len(recent) - 1} more)" if len(recent) > 1 else ""
        await self._fire(a, f"{recent[0]['title']} ({recent[0]['source']}){more}", "/news")
        return 1

    async def _check_scanner(self, a: dict[str, Any]) -> int:
        latest = self.scanner.latest()
        if not latest or latest["finished_at"] <= a["cursor"]:
            return 0
        self.db.execute("UPDATE alerts SET cursor=? WHERE id=?", (latest["finished_at"], a["id"]))
        hits = [r for r in latest["results"] if r["score"] >= a["threshold"] and (not a["asset_id"] or r["asset"]["id"] == a["asset_id"])
                and (r["score_change"] is None or r["score"] - r["score_change"] < a["threshold"])]
        if not hits:
            return 0
        text = ", ".join(f"{r['asset']['symbol']} {r['score']:.0f} ({r['direction']})" for r in hits[:5])
        await self._fire(a, f"Score at or above {a['threshold']:g}: {text}", "/scanner")
        return 1
