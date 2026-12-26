"""Collects the saved data that is built into the iPhone app.

    python scripts/phone_data.py --url http://127.0.0.1:8787 --out frontend/phone/data

Reads a running APEX AI (live mode) and writes small JSON files: the market tables, news, tokens, and price history. Only public market
data is read. Nothing from the paper account, watchlists, conversations or settings is copied.
An interrupted run goes on where it stopped, because each history is kept in --work first.
With --previous, whatever a source does not deliver this time is taken from the last collection, with its old date.
"""

import argparse
import concurrent.futures
import json
import re
import time
from pathlib import Path

import httpx

# Weekly bars, and 4-hour bars of stocks, are put together on the phone.
COIN_DAYS = {"1d": 1825, "4h": 150, "1h": 40}
STOCK_DAYS = {"1d": 1825, "1h": 150}
ROOT = Path(__file__).resolve().parent.parent
SHARDS = 24
NEWS_FIELDS = ("id", "url", "title", "summary", "source", "category", "published_at", "fetched_at", "assets", "topics", "relevance", "also")


def short(x: float | None, digits: int = 7) -> float | int | None:
    if x is None:
        return None
    y = float(f"{x:.{digits}g}")
    return int(y) if y == int(y) and abs(y) < 1e15 else y


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9.-]", "_", name)


def shard(asset_id: str) -> int:
    """The same small hash as in frontend/src/phone/data.ts."""
    h = 0
    for ch in asset_id:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h % SHARDS


class App:
    def __init__(self, url: str):
        self.client = httpx.Client(base_url=url.rstrip("/") + "/api/", timeout=180, headers={"origin": url.rstrip("/")})

    def get(self, path: str):
        r = self.client.get(path)
        r.raise_for_status()
        return r.json()


def history(app: App, work: Path, until: float, asset_id: str, interval: str, days: int) -> str:
    file = work / f"{safe(asset_id)}.{interval}.json"
    if file.exists():
        return "kept"
    for attempt in range(6):
        if time.time() > until:
            return f"{asset_id} {interval}: no time left"
        try:
            d = app.get(f"assets/{asset_id}/candles?interval={interval}&days={days}")
        except httpx.HTTPStatusError as exc:
            message = exc.response.text
            if re.search(r"429|limit|paused|too many|did not answer|timed? ?out", message, re.I):
                time.sleep(15 * (attempt + 1))
                continue
            return f"{asset_id} {interval}: {message[:400]}"
        except httpx.TimeoutException:
            continue
        p = d["provenance"]
        if p["status"] == "stale":
            time.sleep(15)
            continue
        bars = [[c["ts"], short(c["open"]), short(c["high"]), short(c["low"]), short(c["close"]), short(c["volume"], 5)] for c in d["candles"]]
        open_bar = bool(d["candles"]) and not d["candles"][-1]["closed"]
        file.write_text(json.dumps({"source": p["source"], "fetched_at": p["fetched_at"], "delay": p["delay_minutes"], "note": p["note"],
                                    "open": open_bar, "bars": bars}, separators=(",", ":")))
        return "ok"
    return f"{asset_id} {interval}: gave up"


def promotion(token: dict) -> str | None:
    text = next((f["evidence"] for f in token["flags"] if f["key"] == "promoted"), "")
    return "profile" if "profile" in text else "boost" if text else None


def source_of(work: Path, asset_id: str) -> str:
    file = work / f"{safe(asset_id)}.1d.json"
    return json.loads(file.read_text())["source"] if file.exists() else ""


class Previous:
    """The files of the last collection. Empty when there are none."""

    def __init__(self, folder: Path | None):
        self.folder = folder
        self.tables = self.read("tables.json")
        self.histories: dict[str, dict] = {}
        for kind in "dh":
            for i in range(SHARDS):
                for asset_id, intervals in self.read(f"{kind}{i:02d}.json").items():
                    self.histories.setdefault(asset_id, {}).update(intervals)

    def read(self, name: str) -> dict:
        try:
            return json.loads((self.folder / name).read_text(encoding="utf-8")) if self.folder else {}
        except (OSError, ValueError):
            return {}


def complete(name: str, new: dict | None, old: dict | None) -> dict:
    """A table with everything that is known: rows that are missing now come from the last collection. Each row has its own time."""
    if not new:
        if not old:
            raise SystemExit(f"No source answered for {name}, and there is no earlier collection")
        return old
    if not old or "rows" not in new:
        return new
    if name == "crypto":  # the reserve table has fewer details, so a recent full one is better
        reserve = new["provenance"]["source"] != old["provenance"]["source"] == "CoinGecko"
        return old if reserve and time.time() - old["provenance"]["fetched_at"] < 86400 else new
    have = {r["symbol"] for r in new["rows"] if r["price"] is not None}
    kept = [r for r in old["rows"] if r["symbol"] not in have]
    return {**new, "rows": [r for r in new["rows"] if r["symbol"] in have] + kept} if kept else new


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--url", default="http://127.0.0.1:8787")
    args.add_argument("--out", type=Path, default=ROOT / "frontend/phone/data")
    args.add_argument("--work", type=Path, default=ROOT / "data/phone-work")
    args.add_argument("--previous", type=Path, help="folder with the last collection, for whatever cannot be read now")
    args.add_argument("--history-hours", type=float, default=0, help="read the price history only if the last one is older than this")
    args.add_argument("--minutes", type=float, default=60, help="stop reading price histories after this time")
    args.add_argument("--tables-only", action="store_true", help="refresh tables, news and tokens, and keep the price history")
    a = args.parse_args()
    app = App(a.url)
    a.out.mkdir(parents=True, exist_ok=True)
    a.work.mkdir(parents=True, exist_ok=True)
    if app.get("status")["mode"] != "live":
        raise SystemExit("The app runs with simulated data. Start it in live mode first.")

    before = Previous(a.previous)

    def ask(path: str) -> dict | None:
        try:
            return app.get(path)
        except httpx.HTTPError as exc:
            print(f"{path}: {exc.response.text[:300] if isinstance(exc, httpx.HTTPStatusError) else exc!r}", flush=True)
            return None

    fresh = {k: ask(p) for k, p in {
        "crypto": "crypto", "stocks": "stocks", "etfs": "stocks/etfs", "indices": "stocks/indices", "global": "crypto/global",
        "trending": "crypto/trending", "sentiment": "crypto/sentiment"}.items()}
    tables = {k: complete(k, new, before.tables.get(k)) for k, new in fresh.items()}
    # The app shows this time at the top. Without any new answer it stays the old one.
    made_at = time.time() if fresh["crypto"] or fresh["stocks"] else before.tables["made_at"]
    rules = json.loads((ROOT / "frontend/src/phone/rules.json").read_text(encoding="utf-8"))
    coins = [r["id"] for r in tables["crypto"]["rows"]]
    for r in tables["crypto"]["rows"]:
        r["sparkline"] = [short(x, 5) for x in r["sparkline"]]
        for k in ("asset_id", "meme"):
            r.pop(k, None)
    ids = ([f"stock:{r['symbol']}" for r in tables["stocks"]["rows"]] + [f"etf:{r['symbol']}" for r in tables["etfs"]["rows"]]
           + [f"index:{r['symbol']}" for r in tables["indices"]["rows"]])
    news, memes = ask("news?limit=200"), ask("memes")
    if news and len(news["stories"]) >= 20:
        news = {"refreshed_at": news["refreshed_at"], "stories": [{k: s[k] for k in NEWS_FIELDS} for s in news["stories"]]}
    else:
        news = complete("news", None, before.read("news.json"))
    if memes and memes["tokens"]:
        memes = {"sources": memes["sources"], "tokens": [
            {"pair": t["pair"], "promoted": promotion(t), "found_by": t["found_by"], "provenance": t["provenance"]} for t in memes["tokens"]]}
    else:
        memes = complete("memes", None, before.read("memes.json"))
    tokens = [t["pair"]["key"] for t in memes["tokens"][:30]]  # sorted by activity

    history_at = before.tables.get("history_at", 0)
    if not a.tables_only and time.time() - history_at >= a.history_hours * 3600:
        history_at = time.time()
        until = history_at + a.minutes * 60
        started, problems = time.time(), []

        def run(pool, jobs) -> None:
            futures = [pool.submit(history, App(a.url), a.work, until, *job) for job in jobs]
            problems.extend(r for f in concurrent.futures.as_completed(futures) if (r := f.result()) not in ("ok", "kept"))

        def coins_run() -> None:
            # Many workers, because a coin that waits for a slow source must not hold up the others.
            with concurrent.futures.ThreadPoolExecutor(30) as pool:
                run(pool, [(f"crypto:{c}", "1d", COIN_DAYS["1d"]) for c in coins])
                fast = [c for c in coins if source_of(a.work, f"crypto:{c}") == "Binance"]
                print(f"daily coin histories after {time.time() - started:.0f} s, {len(fast)} from Binance", flush=True)
                run(pool, [(f"crypto:{c}", i, COIN_DAYS[i]) for i in ("1h", "4h") for c in fast])

        def stocks_run() -> None:
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                run(pool, [(s, i, d) for i, d in STOCK_DAYS.items() for s in ids])

        def tokens_run() -> None:
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                run(pool, [(t, "1h", 20) for t in tokens])

        # Coins, stocks and tokens come from different sources with their own limits.
        with concurrent.futures.ThreadPoolExecutor(3) as groups:
            for f in [groups.submit(coins_run), groups.submit(stocks_run), groups.submit(tokens_run)]:
                f.result()
        print(f"finished after {time.time() - started:.0f} s")
        print(f"{len(problems)} histories are missing")
        for p in problems[:400]:
            print("  ", p)

    shards: dict[str, list[dict]] = {"d": [{} for _ in range(SHARDS)], "h": [{} for _ in range(SHARDS)]}
    known = {}
    for asset_id in [f"crypto:{c}" for c in coins] + ids + tokens:
        for interval in ("1d", "4h", "1h"):
            file = a.work / f"{safe(asset_id)}.{interval}.json"
            bars = json.loads(file.read_text()) if file.exists() else before.histories.get(asset_id, {}).get(interval)
            if bars:
                shards["d" if interval == "1d" else "h"][shard(asset_id)].setdefault(asset_id, {})[interval] = bars
                known.setdefault(asset_id, []).append(interval)

    def write(name: str, value) -> None:
        text = json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        (a.out / name).write_text(text, encoding="utf-8")

    for kind, parts in shards.items():
        for i, part in enumerate(parts):
            write(f"{kind}{i:02d}.json", part)
    # The scanner looks at many assets but only at the last 200 days, so it gets one small file.
    likely = {f"crypto:{r['id']}" for r in tables["crypto"]["rows"][:110]} | {f"crypto:{c}" for c in rules["memes"]} | set(rules["scan_stocks"])
    write("scan.json", {k: {**v["1d"], "bars": v["1d"]["bars"][-210:]} for part in shards["d"] for k, v in part.items() if k in likely and "1d" in v})
    write("tables.json", {"made_at": made_at, "history_at": history_at, "history": known, **tables})
    write("news.json", news)
    write("memes.json", memes)
    size = sum(f.stat().st_size for f in a.out.iterdir())
    print(f"{len(list(a.out.iterdir()))} files, {size / 1e6:.1f} MB, history for {len(known)} assets")


if __name__ == "__main__":
    main()
