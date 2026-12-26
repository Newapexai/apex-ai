"""Ask every data source for real data and check the values this app reads.

    backend/.venv/bin/python scripts/check_providers.py          (Windows: backend\\.venv\\Scripts\\python.exe)

Uses the app's own clients and parsers, so "works" means that the app can use the answer. It makes about 40 requests
and changes nothing in the app's database. Exit code 1 if a source that needs no key fails.
"""

import asyncio
import json
import sys
import tempfile
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402

from apex.config import get_settings  # noqa: E402
from apex.db import Database  # noqa: E402
from apex.net.cache import Cache  # noqa: E402
from apex.net.client import RateLimited  # noqa: E402
from apex.news.service import NewsService  # noqa: E402
from apex.providers.registry import build  # noqa: E402

DAY = 86400


def need(ok: bool, what: str) -> None:
    if not ok:
        raise ValueError(what)


def bars(rows: list, newest_days: float = 6) -> str:
    need(len(rows) > 20, f"only {len(rows)} bars")
    need(all(b.high >= max(b.open, b.close) and b.low <= min(b.open, b.close) for b in rows), "high or low does not fit open and close")
    need(all(a.ts < b.ts for a, b in zip(rows, rows[1:], strict=False)), "bars are not in order")
    age = (time.time() - rows[-1].ts) / DAY
    need(age < newest_days, f"newest bar is {age:.1f} days old")
    return f"{len(rows)} bars, last close {rows[-1].close:,.2f}, {age:.1f} days old"


async def main() -> int:
    now = int(time.time())
    span = (now - 60 * DAY, now)
    results: list[dict] = []
    with tempfile.TemporaryDirectory() as folder:
        settings = get_settings()
        db = Database(Path(folder) / "check.db")
        async with httpx.AsyncClient(follow_redirects=True, max_redirects=4) as http:
            p = build(settings, http, db)

            async def run(name: str, what: str, action) -> None:
                started = time.monotonic()
                for attempt in range(3):
                    try:
                        note, state = await action(), "works"
                    except RateLimited as exc:  # the source is there, but wants a pause
                        note, state = str(exc), "busy"
                        for client in p.clients.values():
                            client._failures = client._open_until = 0
                        await asyncio.sleep(6 * (attempt + 1))
                        continue
                    except Exception as exc:
                        note, state = f"{type(exc).__name__}: {exc}"[:200], "failed"
                    break
                for client in p.clients.values():  # one failure must not hide the next answer
                    client._failures = client._open_until = 0
                results.append({"provider": name, "what": what, "state": state, "ms": round((time.monotonic() - started) * 1000), "note": note})
                print(f"{state:7} {name:14} {what:22} {note}", flush=True)

            def candles(client, *args, **kw):
                async def go() -> str:
                    return bars(await client.candles(*args, **kw))
                return go

            async def binance_tickers() -> str:
                t = await p.binance.tickers()
                need(len(t) > 200 and t["BTC"]["price"] > 0, "BTC price is missing")
                return f"{len(t)} coins, BTC {t['BTC']['price']:,.0f}"

            async def table(source) -> str:
                rows = await source()
                first = rows[0]["row"] if isinstance(rows[0], dict) else rows[0].model_dump()
                need(len(rows) >= 50 and first["price"] > 0 and first["market_cap"] > 0, "price or market value is missing")
                return f"{len(rows)} rows, first {first['symbol']} {first['price']:,.0f}"

            async def globals_(source) -> str:
                g = (await source()).model_dump()
                need(all(g.values()) or g.get("market_cap", 1), "values are missing")
                return ", ".join(f"{k} {v:,.0f}" if isinstance(v, (int, float)) else f"{k} {v}" for k, v in list(g.items())[:3])

            async def count(source, *args, least=1) -> str:
                rows = await source(*args)
                need(rows is not None and len(rows) >= least, f"only {len(rows or [])} results")
                return f"{len(rows)} results"

            async def pairs(source, *args) -> str:
                rows = await source(*args)
                need(rows and any(r.price and r.liquidity for r in rows), "price or liquidity is missing")
                r = rows[0]
                return f"{len(rows)} pairs, first {r.base_symbol} on {r.network}, liquidity {r.liquidity or 0:,.0f}"

            async def dex_candles() -> str:
                pool = (await p.geckoterminal.trending())[0]
                rows = await p.geckoterminal.candles(pool.network, pool.pair_address, "1h")
                need(len(rows) > 5, f"only {len(rows)} bars")
                return f"{len(rows)} bars of {pool.base_symbol}"

            async def fear() -> str:
                f = await p.feargreed.index()
                need(0 <= f["value"] <= 100, "value out of range")
                return f"{f['value']} ({f.get('label') or f.get('classification')})"

            async def quote(symbol: str, kind: str) -> str:
                q = await p.yahoo.quote(symbol, kind)
                need(bool(q.price) and q.change_pct is not None, "price or change is missing")
                return f"{symbol} {q.price:,.2f} {q.change_pct:+.2f}%"

            async def crypto() -> None:
                await run("binance", "24 h prices", binance_tickers)
                await run("binance", "daily candles", candles(p.binance, "BTC", "1d", *span))
                await run("coinbase", "daily candles", candles(p.coinbase, "BTC", "1d", *span))
                await run("kraken", "daily candles", candles(p.kraken, "BTC", "1d", *span))

            async def gecko() -> None:
                await run("coingecko", "market table", lambda: table(p.coingecko.markets))
                await run("coingecko", "global totals", lambda: globals_(p.coingecko.global_stats))
                await run("coingecko", "trending", lambda: count(p.coingecko.trending))
                await run("coingecko", "coin detail", lambda: count(p.coingecko.detail, "bitcoin", least=5))

            async def paprika() -> None:
                await run("coinpaprika", "market table", lambda: table(p.coinpaprika.markets))
                await run("coinpaprika", "global totals", lambda: globals_(p.coinpaprika.global_stats))
                await run("alternative.me", "fear and greed", fear)

            async def dex() -> None:
                await run("dexscreener", "promoted tokens", lambda: count(p.dexscreener.promoted))
                await run("dexscreener", "search", lambda: pairs(p.dexscreener.search, "pepe"))
                await run("geckoterminal", "trending pools", lambda: pairs(p.geckoterminal.trending))
                await run("geckoterminal", "new pools", lambda: pairs(p.geckoterminal.new_pools))
                await run("geckoterminal", "pool candles", dex_candles)

            async def stocks() -> None:
                await run("yahoo", "stock quote", lambda: quote("AAPL", "stock"))
                await run("yahoo", "index quote", lambda: quote("^GSPC", "index"))
                await run("yahoo", "daily candles", candles(p.yahoo, "AAPL", "1d", *span))
                await run("yahoo", "hourly candles", candles(p.yahoo, "AAPL", "1h", now - 20 * DAY, now))
                await run("yahoo", "small charts", lambda: count(p.yahoo.spark, ["AAPL", "MSFT", "SPY"], least=3))
                await run("yahoo", "search", lambda: count(p.yahoo.search, "snap"))

            async def news() -> None:
                service = NewsService(db, Cache(db), p.clients["rss"], p.clients["gdelt"])
                await service.refresh()
                for feed in service.feeds():
                    async def read(f=feed) -> str:
                        need(f["state"] == "ok", f.get("error") or "no answer")
                        return f"{f['stories']} stories"
                    await run("news feed", feed["name"], read)

                async def search() -> str:
                    found = await service.search_web("federal reserve")
                    need(len(found["stories"]) > 0, p.clients["gdelt"].last_error or "no stories")
                    return f"{len(found['stories'])} stories"
                await run("gdelt", "news search", search)

            async def keys() -> None:
                for name, client in (("coincap", p.coincap), ("stooq", p.stooq), ("alphavantage", p.alphavantage)):
                    if not p.clients[name].spec.has_key:
                        results.append({"provider": name, "what": "free key needed", "state": "skipped", "ms": 0, "note": "no key in .env"})
                        print(f"skipped {name:14} no key in .env")
                    elif name == "coincap":
                        await run(name, "market table", lambda c=client: table(c.markets))
                    else:
                        await run(name, "daily candles", candles(client, "AAPL", "1d", *span))

            await asyncio.gather(crypto(), gecko(), paprika(), dex(), stocks(), news(), keys())
        db.close()
    failed = [r for r in results if r["state"] == "failed"]
    count = Counter(r["state"] for r in results)
    print(f"\n{count['works']} work, {len(failed)} failed, {count['busy']} asked for a pause, {count['skipped']} skipped  ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)")
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1))
    return 1 if failed else 0


sys.exit(asyncio.run(main()))
