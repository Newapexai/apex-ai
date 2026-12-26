"""Writes what the iPhone app shares with the PC version: names, word lists and thresholds, plus test values.

    backend/.venv/bin/python scripts/phone_rules.py

`rules.json` keeps one source of truth. `golden.json` holds results of the Python engine, which the tests of the
TypeScript engine must reproduce. Run it again after changing a rule on the Python side.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from apex.ai import analyst, glossary  # noqa: E402
from apex.backtest import engine as backtest  # noqa: E402
from apex.backtest import strategy  # noqa: E402
from apex.lab import service as lab  # noqa: E402
from apex.market import hours, universe  # noqa: E402
from apex.memes import engine as memes  # noqa: E402
from apex.models import Candle, DexPair  # noqa: E402
from apex.news import feeds  # noqa: E402
from apex.news import service as news  # noqa: E402
from apex.paper import ledger  # noqa: E402
from apex.quant import indicators as ind  # noqa: E402
from apex.quant import risk  # noqa: E402
from apex.quant.snapshot import snapshot  # noqa: E402
from apex.scanner import engine as scanner  # noqa: E402

OUT = ROOT / "frontend" / "src" / "phone"


def clean(x):
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(x) else float(x)
    return x.item() if isinstance(x, np.generic) else x


def rules() -> dict:
    return {
        "crypto": universe.CRYPTO, "memes": sorted(universe.MEMES), "stablecoins": sorted(universe.STABLECOINS),
        "stocks": universe.STOCKS, "etfs": universe.ETFS, "indices": universe.INDICES, "scan_stocks": universe.SCAN_STOCKS,
        "topics": feeds.TOPICS, "aliases": feeds.ALIASES, "market_words": feeds.MARKET_WORDS, "stopwords": sorted(news.STOPWORDS), "feeds": feeds.FEEDS,
        "terms": glossary.TERMS, "term_patterns": glossary.PATTERNS, "intents": analyst.INTENTS, "flags": memes.FLAGS, "quotes": sorted(
            {"USDC", "USDT", "SOL", "WSOL", "ETH", "WETH", "BNB", "WBNB", "DAI", "WBTC", "CBBTC", "USD1", "USDS"}),
        "scanner": {k: {**v, "label": scanner.LABELS[k], "help": scanner.THRESHOLD_HELP[k]} for k, v in scanner.DEFAULTS.items()},
        "catalogue": strategy.catalogue()}


def walk(seed: int, n: int, drift: float, start: float = 100.0, first: int = 1_700_006_400) -> list[Candle]:
    rng = np.random.default_rng(seed)
    out, price = [], start
    for i in range(n):
        opened = price * (1 + rng.normal(0, 0.003))
        price = opened * math.exp(rng.normal(drift, 0.028) + (0.12 if rng.random() < 0.01 else 0))
        high, low = max(opened, price) * (1 + abs(rng.normal(0, 0.008))), min(opened, price) * (1 - abs(rng.normal(0, 0.008)))
        out.append(Candle(ts=first + i * 86400, open=opened, high=high, low=low, close=price, volume=float(np.exp(rng.normal(14, 0.6))), closed=True))
    return out


def golden() -> dict:
    series = {"A": walk(1, 420, 0.001), "B": walk(2, 420, -0.002, 0.004), "C": walk(3, 300, 0.0, 41000.0)}
    out: dict = {"bars": {k: [[c.ts, c.open, c.high, c.low, c.close, c.volume] for c in v] for k, v in series.items()}}
    a = series["A"]
    h, lo, c, v = (np.array([getattr(b, k) for b in a], float) for k in ("high", "low", "close", "volume"))
    line, signal, hist = ind.macd(c)
    lower, _, upper = ind.bollinger(c)
    full = {"sma20": ind.sma(c, 20), "ema50": ind.ema(c, 50), "rsi": ind.rsi(c), "macd": line, "signal": signal, "hist": hist, "lower": lower, "upper": upper,
            "atr": ind.atr(h, lo, c), "vwap": ind.vwap(h, lo, c, v, period=20), "obv": ind.obv(c, v), "roc": ind.roc(c, 10), "dlow": ind.donchian(h, lo, 20)[0],
            "dhigh": ind.donchian(h, lo, 20)[1], "session": ind.vwap(h, lo, c, v, session=np.array([b.ts // (86400 * 7) for b in a]))}
    out["indicators"] = {k: [x[i] for i in (0, 13, 14, 19, 20, 33, 49, 50, 200, 419)] for k, x in full.items()}
    out["snapshot"] = {f"{k}:{kind}": snapshot(b, kind, "1d") for k, b in series.items() for kind in ("crypto", "stock")}
    out["scan"] = {}
    for k, b in series.items():
        for cut in (len(b), 200, 90):
            for breadth in (None, 88.0, 12.0):
                out["scan"][f"{k}:{cut}:{breadth}"] = scanner.score(b[:cut], breadth)
    out["scan"]["novolume"] = scanner.score([x.model_copy(update={"volume": None}) for x in a], 50.0)
    out["correlation"] = risk.correlation([x.close for x in a[:300]], [x.close for x in series["C"]])
    out["backtests"] = []
    for i, preset in enumerate(strategy.PRESETS):
        s = strategy.Strategy(**preset["strategy"])
        names = ["A", "B", "C"][: 1 + i % 3]
        arrays = {n: {"ts": np.array([x.ts for x in series[n]]), **{f: np.array([getattr(x, f) for x in series[n]], float) for f in ("open", "high", "low", "close", "volume")}}
                  for n in names}
        args = dict(start=a[60].ts, cash=10000.0, fee_bps=10, slippage_bps=5, position_pct=100 / len(names), max_positions=len(names), per_year=365)
        r = backtest.run(arrays, s, **args)
        out["backtests"].append({"key": preset["key"], "assets": names, "args": args, "warmup": s.warmup, "metrics": r["metrics"], "benchmark_metrics": r["benchmark_metrics"],
                                 "trades": len(r["trades"]), "last": r["trades"][-1] if r["trades"] else None, "equity": r["equity"][::25], "benchmark": r["benchmark"][::25]})
    out["executions"] = []
    orders = (("buy", "48782.65", "0.1023414051", "21921823394", None, None), ("sell", "0.00000123", "4000000", "150000", None, None),
              ("buy", "345.67", "5", None, None, "345.7"), ("buy", "0.0312", "20000", None, "81000", None),
              ("sell", "98.1", "3.3333333333", "50000", None, "98.09"))
    for side, quote, qty, volume, pool, limit in orders:
        d = ledger.dec
        e = ledger.execute(side, d(quote), d(qty), ledger.Costs(d(10), d(5), True), d(volume) if volume else None, d(pool) if pool else None, d(limit) if limit else None)
        out["executions"].append({"args": [side, quote, qty, volume, pool, limit], "price": float(e.price), "gross": str(e.gross),
                                  "fee": str(e.fee), "slippage": str(e.slippage_cost)})
    now = 1_798_281_600
    memes.now = lambda: now
    out["memes"] = {"now": now, "cases": []}
    base = dict(network="solana", dex="raydium", pair_address="P" * 40, base_address="T" * 40, base_symbol="CATZ", base_name="Catz", quote_symbol="SOL", price=0.01,
                liquidity=180000, market_cap=2000000, fdv=2000000, volume_1h=20000, volume_24h=300000, change_1h=3, change_6h=5, change_24h=12, buys_24h=900, sells_24h=800,
                created_at=now - 40 * 86400, url="https://dexscreener.com/solana/x", websites=["https://a.example"], socials=[])
    for change in ({}, {"liquidity": 9000, "sells_24h": 3}, {"base_symbol": "PEPE", "created_at": now - 7000, "volume_24h": 9_000_000},
                   {"change_24h": -83, "change_1h": 40, "change_6h": -20, "websites": []},
                   {"liquidity": None, "buys_24h": None, "created_at": None, "url": "https://www.geckoterminal.com/x"},
                   {"change_1h": 90, "boosts": 5, "liquidity": 60000, "created_at": now - 3 * 86400}):
        pair = DexPair(**{**base, **change})
        old = [{"ts": now - 5 * 3600, "liquidity": 400000}] if change.get("liquidity") == 9000 else []
        out["memes"]["cases"].append({"pair": pair.model_dump(), "history": old, "result": {k: v for k, v in memes.assess(pair, old).items() if k != "pair"}})
    titles = ["Bitcoin falls below $50,000 as ETF outflows grow", "SEC sues crypto exchange over unregistered token sales",
              "Fed holds interest rates steady, Powell signals patience",
              "Apple and Nvidia lead rally, Nasdaq: up 2%", "$LINK token holders vote on upgrade", "Ten recipes for the holidays", "Solana wallet drained in $4M exploit",
              "GM shares jump after earnings beat"]
    out["news"] = [{"title": t, "assets": (found := news.find_assets(t)), "class": news.classify(t, "", found), "words": sorted(news.title_words(t))} for t in titles]
    out["rejoin"] = [["$10 , 000 In 2026 . It ( BTC ) Won", news.rejoin("$10 , 000 In 2026 . It ( BTC ) Won")]]
    moments = [1798281600, 1798468200, 1798468260, 1798491600, 1766588400, 1766600000, 1783089000, 1772000000, 1741530000, 1762180200, 1780000000]
    out["hours"] = [[m, hours.market_status(m), hours.last_session_settled(m)] for m in moments]
    rows = [{"expected_return": e, "actual_return": r, "correct": int(lab.judge(d, r, 0.5)), "confidence": q} for e, r, d, q in
            ((1, 2, "up", .55), (-1, 0.3, "down", .52), (0, 0.2, "flat", .5), (2, -3, "up", .61), (-2, -1, "down", .72))]
    out["lab"] = {"rows": rows, "summary": lab.summarise(rows), "rules": {k: lab.LabService._rules(snapshot(b, "crypto", "1d"), 6.0) for k, b in series.items()}}
    return out


if __name__ == "__main__":
    for name, value in (("rules.json", rules()), ("golden.json", golden())):
        (OUT / name).write_text(json.dumps(clean(value), separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
        print(name, (OUT / name).stat().st_size // 1024, "KB")
