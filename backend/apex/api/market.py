"""Market data, search, scanner, meme coins and news."""

from typing import Annotated, Any

import numpy as np
from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from ..clock import now
from ..market import universe
from ..market.hours import market_status
from ..models import INTERVAL_SECONDS, Interval
from ..net.cache import DataUnavailable
from ..quant import indicators as ind
from ..quant import risk
from ..quant.snapshot import snapshot
from ..scanner.service import ScannerConfig
from .deps import S

router = APIRouter(prefix="/api")
SPAN = {"5m": 5 * 86400, "15m": 12 * 86400, "1h": 45 * 86400, "4h": 150 * 86400, "1d": 3 * 365 * 86400, "1w": 8 * 365 * 86400}


# --- tables ---------------------------------------------------------------------------------------------
@router.get("/crypto")
async def crypto(s: S) -> dict[str, Any]:
    rows, prov = await s.market.crypto_table()
    return {"rows": [{**r, "asset_id": f"crypto:{r['id']}", "meme": r["id"] in universe.MEMES} for r in rows], "provenance": prov}


@router.get("/crypto/global")
async def crypto_global(s: S) -> dict[str, Any]:
    r = await s.market.global_stats()
    return {"value": r.value, "provenance": r.provenance}


@router.get("/crypto/trending")
async def trending(s: S) -> dict[str, Any]:
    r = await s.market.trending()
    return {"value": r.value, "provenance": r.provenance}


@router.get("/crypto/sentiment")
async def sentiment(s: S) -> dict[str, Any]:
    r = await s.market.fear_greed()
    return {"value": r.value, "provenance": r.provenance}


@router.get("/crypto/{coin_id}/detail")
async def coin_detail(coin_id: str, s: S) -> dict[str, Any]:
    ref = await s.market.asset(f"crypto:{coin_id}")
    r = await s.market.coin_detail(ref.id.split(":", 1)[1])
    return {"value": r.value, "provenance": r.provenance}


@router.get("/stocks")
async def stocks(s: S) -> dict[str, Any]:
    rows, prov = await s.market.stock_table()
    return {"rows": [{**r, "asset_id": f"stock:{r['symbol']}"} for r in rows], "provenance": prov, "market": market_status()}


@router.get("/stocks/etfs")
async def etfs(s: S) -> dict[str, Any]:
    rows, prov = await s.market.etfs()
    return {"rows": [{**r, "asset_id": f"etf:{r['symbol']}"} for r in rows], "provenance": prov, "market": market_status()}


@router.get("/stocks/indices")
async def indices(s: S) -> dict[str, Any]:
    rows, prov = await s.market.indices()
    return {"rows": [{**r, "asset_id": f"index:{r['symbol']}"} for r in rows], "provenance": prov, "market": market_status()}


@router.get("/movers")
async def movers(s: S, kind: Annotated[str, Query(pattern="^(crypto|stock)$")] = "crypto", limit: Annotated[int, Query(ge=1, le=25)] = 6) -> dict[str, Any]:
    """Gainers and losers among assets with real trading volume, so a dead token cannot top the list."""
    if kind == "crypto":
        rows, prov = await s.market.crypto_table()
        pool = [{**r, "asset_id": f"crypto:{r['id']}", "change": r["change_24h"]} for r in rows
                if (r["volume_24h"] or 0) >= 1e6 and r["change_24h"] is not None and r["symbol"] not in universe.STABLECOINS]
        rule = "coins with at least $1M traded in 24 h"
    else:
        rows, prov = await s.market.stock_table()
        pool = [{**r, "asset_id": f"stock:{r['symbol']}", "change": r["change_pct"]} for r in rows
                if r["change_pct"] is not None]
        rule = f"the {len(universe.STOCKS)} large companies in the stock table"
    keep = ("asset_id", "symbol", "name", "image", "price", "change", "volume_24h", "volume", "sparkline")
    slim = [{k: r.get(k) for k in keep} for r in sorted(pool, key=lambda r: r["change"])]
    return {"gainers": [r for r in slim[::-1] if r["change"] > 0][:limit], "losers": [r for r in slim if r["change"] < 0][:limit],
            "up": sum(r["change"] > 0 for r in slim), "down": sum(r["change"] < 0 for r in slim), "rule": rule, "provenance": prov}


@router.get("/volatility")
async def volatility(s: S) -> dict[str, Any]:
    """30-day realised volatility and where it stands within the past year."""
    out = []
    for asset_id in ("crypto:bitcoin", "crypto:ethereum", "crypto:solana", "etf:SPY", "etf:QQQ"):
        ref = await s.market.asset(asset_id)
        try:
            candles, prov = await s.market.candles(asset_id, "1d", int(now()) - 420 * 86400)
        except DataUnavailable as exc:
            out.append({"asset": ref, "error": str(exc)})
            continue
        closes = np.array([c.close for c in candles if c.closed])
        year = risk.periods_per_year(ref.kind, "1d")
        if closes.size < 40:
            out.append({"asset": ref, "error": "Not enough history"})
            continue
        series = ind.rolling_std(np.diff(np.log(closes)), 30)[29:] * np.sqrt(30 / 29 * year) * 100
        out.append({"asset": ref, "value": float(series[-1]), "low": float(series.min()), "high": float(series.max()),
                    "percentile": float(np.mean(series <= series[-1]) * 100), "provenance": prov})
    return {"rows": out}


@router.get("/search")
async def search(s: S, q: Annotated[str, Query(max_length=60)]) -> list[dict[str, Any]]:
    return await s.market.search(q)


# --- one asset ------------------------------------------------------------------------------------------
@router.get("/assets/{asset_id}")
async def asset(asset_id: str, s: S) -> dict[str, Any]:
    ref = await s.market.asset(asset_id)
    quote = await s.market.quote(asset_id)
    row = None
    if ref.kind == "crypto":
        row, _ = await s.market.coin_row(asset_id.split(":", 1)[1])
    elif ref.kind == "stock":
        rows, _ = await s.market.stock_table()
        row = next((r for r in rows if r["symbol"] == ref.symbol), None)
    return {"asset": {**ref.model_dump(), "name": quote.name if ref.name == ref.symbol else ref.name}, "quote": quote, "row": row,
            "market": market_status() if ref.kind in ("stock", "etf", "index") else None}


@router.get("/assets/{asset_id}/candles")
async def candles(asset_id: str, s: S, interval: Interval = "1d", days: Annotated[int | None, Query(ge=1, le=4000)] = None) -> dict[str, Any]:
    span = days * 86400 if days else SPAN[interval]
    bars, prov = await s.market.candles(asset_id, interval, int(now()) - span)
    o, h, lo, c = (np.array([getattr(b, k) for b in bars], float) for k in ("open", "high", "low", "close"))
    v = np.array([b.volume if b.volume is not None else np.nan for b in bars], float)
    has_volume = bool(np.isfinite(v).any())
    line, signal, hist = ind.macd(c)
    lower, middle, upper = ind.bollinger(c)

    def clean(x: np.ndarray) -> list[float | None]:
        return [None if not np.isfinite(y) else float(f"{y:.8g}") for y in x]

    series = {"sma20": ind.sma(c, 20), "sma50": ind.sma(c, 50), "sma200": ind.sma(c, 200), "ema20": ind.ema(c, 20), "ema50": ind.ema(c, 50),
              "bb_lower": lower, "bb_middle": middle, "bb_upper": upper, "rsi": ind.rsi(c), "macd": line, "macd_signal": signal, "macd_hist": hist,
              "atr": ind.atr(h, lo, c)}
    if has_volume:
        series["volume_sma"] = ind.sma(np.nan_to_num(v), 20)
        # Within the day VWAP restarts every session; on longer bars it is a rolling 20-bar average.
        short = INTERVAL_SECONDS[interval] < 14400
        days_ = np.array([b.ts // 86400 for b in bars])
        series["vwap"] = ind.vwap(h, lo, c, v, session=days_) if short else ind.vwap(h, lo, c, v, period=20)
    return {"interval": interval, "candles": [b.model_dump() for b in bars], "indicators": {k: clean(x) for k, x in series.items()},
            "vwap_kind": "session" if INTERVAL_SECONDS[interval] < 14400 else "rolling 20 bars", "provenance": prov, "open": float(o[0]) if o.size else None}


@router.get("/assets/{asset_id}/analysis")
async def analysis(asset_id: str, s: S, interval: Interval = "1d") -> dict[str, Any]:
    ref = await s.market.asset(asset_id)
    span = {"5m": 5, "15m": 15, "1h": 60, "4h": 200, "1d": 420, "1w": 3000}[interval] * 86400
    bars, prov = await s.market.candles(asset_id, interval, int(now()) - span)
    try:
        scan = await s.scanner.explain(asset_id) if ref.kind != "index" else None
    except DataUnavailable:
        scan = None
    return {"asset": ref, "snapshot": snapshot(bars, ref.kind, interval), "scan": scan, "provenance": prov}


@router.get("/correlation")
async def correlation(s: S, assets: Annotated[str, Query(max_length=600)], days: Annotated[int, Query(ge=30, le=365)] = 90) -> dict[str, Any]:
    ids = list(dict.fromkeys(a for a in assets.split(",") if a))[:8]
    closes, refs, missing, error = {}, [], [], None
    for a in ids:
        ref = await s.market.asset(a)
        try:
            bars, _ = await s.market.candles(a, "1d", int(now()) - (days + 5) * 86400)
        except DataUnavailable as exc:
            missing.append(ref.symbol)
            error = exc
            continue
        refs.append(ref)
        closes[a] = {b.ts: b.close for b in bars if b.closed}
    if error and len(closes) < 2:
        raise error
    matrix = []
    for a in closes:
        line = []
        for b in closes:
            shared = sorted(set(closes[a]) & set(closes[b]))[-days:]
            line.append(1.0 if a == b else risk.correlation([closes[a][t] for t in shared], [closes[b][t] for t in shared]))
        matrix.append(line)
    return {"assets": refs, "matrix": matrix, "days": days, "missing": missing, "note": "Pearson correlation of daily returns on shared trading days"}


class RiskReward(BaseModel):
    entry: float = Field(gt=0)
    stop: float = Field(gt=0)
    target: float = Field(gt=0)


@router.post("/tools/risk-reward")
async def risk_reward(body: RiskReward) -> dict[str, Any]:
    result = risk.risk_reward(body.entry, body.stop, body.target)
    if not result:
        raise HTTPException(400, "Entry must lie between stop and target")
    return result


# --- scanner --------------------------------------------------------------------------------------------
@router.get("/scanner")
async def scanner(s: S) -> dict[str, Any]:
    return {"latest": s.scanner.latest(), "progress": s.scanner.progress}


@router.post("/scanner/run", status_code=202)
async def scanner_run(s: S, tasks: BackgroundTasks) -> dict[str, Any]:
    async def job() -> None:
        run = await s.scanner.run()
        s.events.publish("scanner", {"scanned": run.get("scanned")})
    if not s.scanner.progress["running"]:
        tasks.add_task(job)
    return s.scanner.progress


@router.get("/scanner/config")
async def scanner_config(s: S) -> dict[str, Any]:
    return s.scanner.config()


@router.put("/scanner/config")
async def scanner_save(body: ScannerConfig, s: S) -> dict[str, Any]:
    return s.scanner.save_config(body)


# --- meme coins -----------------------------------------------------------------------------------------
@router.get("/memes")
async def memes(s: S) -> dict[str, Any]:
    return await s.memes.discover()


@router.get("/memes/search")
async def meme_search(s: S, q: Annotated[str, Query(min_length=2, max_length=60)]) -> list[dict[str, Any]]:
    return await s.memes.search(q)


@router.get("/memes/{asset_id}")
async def meme(asset_id: str, s: S) -> dict[str, Any]:
    if not asset_id.startswith("dex:"):
        raise HTTPException(404, "Not a DEX token")
    return await s.memes.detail(asset_id)


# --- news -----------------------------------------------------------------------------------------------
@router.get("/news")
async def news(s: S, category: Annotated[str | None, Query(pattern="^(crypto|stocks|economy|companies)$")] = None, asset: str | None = None,
               topic: Annotated[str | None, Query(pattern="^[a-z]+$")] = None, q: Annotated[str | None, Query(max_length=80)] = None,
               relevance: Annotated[str | None, Query(pattern="^(high|medium|low|relevant)$")] = None, limit: Annotated[int, Query(ge=1, le=200)] = 60) -> dict[str, Any]:
    return s.news.list(category, asset, topic, q, relevance, None, limit)


@router.get("/news/web")
async def news_web(s: S, q: Annotated[str, Query(min_length=3, max_length=80)]) -> dict[str, Any]:
    return await s.news.search_web(q)


@router.post("/news/refresh")
async def news_refresh(s: S) -> dict[str, Any]:
    return await s.news.refresh()


class FeedSettings(BaseModel):
    off: list[str] = Field(default_factory=list, max_length=100)
    extra: list[dict[str, str]] = Field(default_factory=list, max_length=30)

    @field_validator("extra")
    @classmethod
    def _web_only(cls, value):
        from ..news.service import canonical_url
        out = []
        for f in value:
            url, name = f.get("url", "").strip()[:500], f.get("name", "").strip()[:60]
            if not name or not url.startswith("https://") or not canonical_url(url):
                raise ValueError("A feed needs a name and an https:// address")
            if f.get("category") not in ("crypto", "stocks", "economy", "companies"):
                raise ValueError("Unknown category")
            out.append({"name": name, "url": url, "category": f["category"]})
        return out


@router.get("/news/feeds")
async def feeds(s: S) -> list[dict[str, Any]]:
    return s.news.feeds()


@router.put("/news/feeds")
async def save_feeds(body: FeedSettings, s: S) -> list[dict[str, Any]]:
    s.db.set_setting("feeds_off", body.off)
    s.db.set_setting("feeds_extra", body.extra)
    return s.news.feeds()
