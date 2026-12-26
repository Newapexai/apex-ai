"""MarketService: the only way features get market data. Owns fallback order, caching and the candle store."""

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any

from ..clock import now
from ..config import Settings
from ..db import Database
from ..models import INTERVAL_SECONDS, AssetRef, Candle, CoinRow, DexPair, GlobalStats, Provenance, Quote, StockRow
from ..net.cache import Cache, Cached, DataUnavailable, Source
from ..net.client import BadResponse, ProviderError
from ..providers.registry import Providers
from . import universe
from .hours import last_session_settled, market_status

log = logging.getLogger("apex.market")
STOCK_DELAY = 15
MISMATCH = 0.05

CandleLoader = Callable[[int, int], Awaitable[list[Candle]]]


class UnknownAsset(Exception):
    pass


def split_id(asset_id: str) -> tuple[str, str]:
    kind, _, ref = asset_id.partition(":")
    valid = {"crypto": r"[a-z0-9._-]{1,100}", "stock": r"[A-Z][A-Z0-9.]{0,9}", "etf": r"[A-Z][A-Z0-9.]{0,9}",
             "index": r"\^[A-Z0-9]{1,10}", "dex": r"[a-z0-9_-]{1,40}:[A-Za-z0-9_:-]{8,120}"}
    if kind not in valid or not re.fullmatch(valid[kind], ref):
        raise UnknownAsset(f"'{asset_id[:80]}' is not a valid asset id")
    return kind, ref


class MarketService:
    def __init__(self, settings: Settings, db: Database, cache: Cache, providers: Providers):
        self.settings, self.db, self.cache, self.p = settings, db, cache, providers
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}
        self._forming: dict[tuple[str, str, str], Candle | None] = {}
        self._searches: set[asyncio.Task] = set()
        self.table_ttl = 120

    # --- crypto tables ----------------------------------------------------------------------------------
    async def _paprika_rows(self) -> list[dict[str, Any]]:
        """CoinPaprika uses other ids. Only coins that can be matched with certainty are kept."""
        known = {**{s: (c, n) for c, (s, n) in universe.CRYPTO.items()}, **{
            s: tuple(v) for s, v in self.db.get_setting("symbol_map", {}).items()}}
        rows, used = [], set()
        for item in await self.p.coinpaprika.markets():
            row = item["row"]
            match = known.get(row["symbol"])
            if match and match[0] not in used and match[1].split()[0].lower() == row["name"].split()[0].lower():
                used.add(match[0])
                rows.append({**row, "id": match[0], "name": match[1]})
        return rows

    async def _gecko_rows(self) -> list[dict[str, Any]]:
        rows = await self.p.coingecko.markets()
        symbols: dict[str, list[str]] = {}
        for r in rows:
            symbols.setdefault(r.symbol, [r.id, r.name])  # rows are by market cap, so the largest coin wins
        self.db.set_setting("symbol_map", symbols)
        return [r.model_dump() for r in rows]

    async def _coincap_rows(self) -> list[dict[str, Any]]:
        out = []
        for r in await self.p.coincap.markets():
            coin = universe.SYMBOL_TO_COIN.get(r.symbol)
            if coin:
                out.append({**r.model_dump(), "id": coin})
        return out

    async def binance_tickers(self) -> Cached:
        return await self.cache.fetch("binance:tickers", 30, [Source("Binance", self.p.binance.tickers)], "Exchange prices")

    async def crypto_table(self) -> tuple[list[dict[str, Any]], Provenance]:
        """Top coins, with fresher exchange prices laid over the aggregator's where the symbol is confirmed."""
        chain = [Source("CoinGecko", self._gecko_rows), Source("CoinPaprika", self._paprika_rows),
                 Source("CoinCap", self._coincap_rows)]
        table = await self.cache.fetch("crypto:markets", self.table_ttl, chain, "Crypto market table")
        rows = [dict(r) for r in table.value]
        try:
            live = await self.binance_tickers()
        except DataUnavailable:
            live = None
        for r in rows:
            r["price_source"], r["price_as_of"] = table.provenance.source, table.provenance.fetched_at
            tick = live.value.get(r["symbol"]) if live and live.provenance.status != "stale" else None
            newer = live and live.provenance.fetched_at >= table.provenance.fetched_at - 5
            if tick and newer and abs(tick["price"] / r["price"] - 1) < MISMATCH:
                r["price"], r["change_24h"] = tick["price"], tick["change_24h"]
                r["price_source"], r["price_as_of"] = "Binance", live.provenance.fetched_at
        return rows, table.provenance

    async def global_stats(self) -> Cached:
        async def gecko() -> dict[str, Any]:
            return (await self.p.coingecko.global_stats()).model_dump()

        async def paprika() -> dict[str, Any]:
            return (await self.p.coinpaprika.global_stats()).model_dump()

        result = await self.cache.fetch("crypto:global", 600, [Source("CoinPaprika", paprika), Source("CoinGecko", gecko)],
                                        "Global crypto totals")
        GlobalStats.model_validate(result.value)
        return result

    async def trending(self) -> Cached:
        return await self.cache.fetch("crypto:trending", 900, [Source("CoinGecko", self.p.coingecko.trending)], "Trending coins")

    async def fear_greed(self) -> Cached:
        return await self.cache.fetch("crypto:feargreed", 3600, [
            Source("alternative.me", self.p.feargreed.index, as_of=lambda v: v["ts"])], "Fear & greed index")

    async def coin_detail(self, coin_id: str) -> Cached:
        return await self.cache.fetch(f"crypto:detail:{coin_id}", 6 * 3600, [
            Source("CoinGecko", lambda: self.p.coingecko.detail(coin_id))], "Coin details")

    async def coin_row(self, coin_id: str) -> tuple[dict[str, Any], Provenance]:
        error: DataUnavailable | None = None
        try:
            rows, prov = await self.crypto_table()
            row = next((r for r in rows if r["id"] == coin_id), None)
            if row:
                return row, prov
        except DataUnavailable as exc:
            error = exc

        async def single() -> dict[str, Any]:
            found = await self.p.coingecko.markets(ids=[coin_id])
            if not found:
                raise BadResponse(f"CoinGecko does not know '{coin_id}'")
            return found[0].model_dump()

        try:
            one = await self.cache.fetch(f"crypto:row:{coin_id}", 120, [Source("CoinGecko", single)], coin_id)
        except DataUnavailable:
            raise (error or UnknownAsset(f"No provider knows '{coin_id}'")) from None
        return {**one.value, "price_source": one.provenance.source, "price_as_of": one.provenance.fetched_at}, one.provenance

    # --- stock tables -----------------------------------------------------------------------------------
    async def _spark(self, wanted: dict[str, tuple[str, str]]) -> list[dict[str, Any]]:
        data = await self.p.yahoo.spark(list(wanted))
        rows = []
        for symbol, (name, kind) in wanted.items():
            q = data.get(symbol)
            if q:
                change = q["price"] - q["previous_close"] if q["previous_close"] else None
                rows.append(StockRow(symbol=symbol, name=name, kind=kind, price=q["price"], change=change,
                                     change_pct=q["change_pct"], previous_close=q["previous_close"], volume=q["volume"], as_of=q["as_of"],
                                     sparkline=q["sparkline"]).model_dump())
        return rows

    def _stock_note(self) -> str:
        status = market_status()
        return "" if status["open"] else f"US market closed ({status['reason']})"

    @staticmethod
    def _stock_ttl(while_open: int) -> float:
        """Prices do not change while the exchange is closed, so asking again would only waste the source's patience."""
        status = market_status()
        return while_open if status["open"] else min(1800, max(60, status["next_open"] - now()))

    async def stock_table(self) -> tuple[list[dict[str, Any]], Provenance]:
        rows, prov = await self._spark_table("stocks:table", {s: (n, "stock") for s, (n, _) in universe.STOCKS.items()}, "US stock table", 300)
        return [{**r, "sector": universe.STOCKS[r["symbol"]][1], "traded": r["volume"] * r["price"] if r["volume"] else None} for r in rows], prov

    async def _spark_table(self, key: str, wanted: dict[str, tuple[str, str]], what: str, ttl: int = 120) -> tuple[list[dict], Provenance]:
        result = await self.cache.fetch(key, self._stock_ttl(ttl), [Source("Yahoo Finance", lambda: self._spark(wanted), STOCK_DELAY,
                                        as_of=lambda rows: max((r["as_of"] or 0 for r in rows), default=None))], what)
        return result.value, result.provenance.model_copy(update={"note": self._stock_note() or result.provenance.note})

    async def indices(self) -> tuple[list[dict[str, Any]], Provenance]:
        return await self._spark_table("stocks:indices", {s: (n, "index") for s, n in universe.INDICES.items()}, "Index levels")

    async def etfs(self) -> tuple[list[dict[str, Any]], Provenance]:
        return await self._spark_table("stocks:etfs", {s: (n, "etf") for s, n in universe.ETFS.items()}, "ETF prices")

    # --- identity ---------------------------------------------------------------------------------------
    async def asset(self, asset_id: str) -> AssetRef:
        kind, ref = split_id(asset_id)
        if kind == "crypto":
            if ref in universe.CRYPTO:
                symbol, name = universe.CRYPTO[ref]
                row = next((r for r in (self.cache.peek("crypto:markets") or Cached([], None)).value if r["id"] == ref), {})
                return AssetRef(id=asset_id, symbol=symbol, name=name, kind="crypto", image=row.get("image"))
            row, _ = await self.coin_row(ref)
            return AssetRef(id=asset_id, symbol=row["symbol"], name=row["name"], kind="crypto", image=row.get("image"))
        if kind == "dex":
            pair, _ = await self.dex_pair(asset_id)
            return AssetRef(id=asset_id, symbol=pair.base_symbol, name=pair.base_name, kind="dex", image=pair.image)
        if kind == "index":
            return AssetRef(id=asset_id, symbol=ref, name=universe.INDICES.get(ref, ref), kind="index")
        name = universe.ETFS.get(ref) if kind == "etf" else (universe.STOCKS.get(ref) or (None,))[0]
        if not name:
            name = (await self.quote(asset_id)).name
        return AssetRef(id=asset_id, symbol=ref, name=name, kind=kind)

    async def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        q = query.strip().lower()
        if not q:
            return []
        pool: dict[str, dict[str, Any]] = {}

        def add(asset_id: str, symbol: str, name: str, kind: str, size: float, image: str | None = None) -> None:
            s, n = symbol.lower(), name.lower()
            score = 100 if s == q else 80 if s.startswith(q) else 70 if n.startswith(q) else 40 if q in n else 0
            if score:
                pool.setdefault(asset_id, {"id": asset_id, "symbol": symbol, "name": name, "kind": kind, "image": image,
                                           "_rank": (score, size)})

        for r in (self.cache.peek("crypto:markets") or Cached([], None)).value:
            add(f"crypto:{r['id']}", r["symbol"], r["name"], "crypto", r.get("market_cap") or 0, r.get("image"))
        for coin, (symbol, name) in universe.CRYPTO.items():
            add(f"crypto:{coin}", symbol, name, "crypto", 1)
        for i, (symbol, (name, _)) in enumerate(universe.STOCKS.items()):
            add(f"stock:{symbol}", symbol, name, "stock", 1e12 / (i + 1))
        for symbol, name in universe.ETFS.items():
            add(f"etf:{symbol}", symbol, name, "etf", 1e12)
        for symbol, name in universe.INDICES.items():
            add(f"index:{symbol}", symbol, name, "index", 1e13)
        found = sorted(pool.values(), key=lambda r: r.pop("_rank"), reverse=True)[:limit]
        if len(found) < 5 and len(q) >= 2:
            async def ask(source: str, load: Any) -> list[dict[str, Any]] | None:
                try:
                    return (await self.cache.fetch(f"search:{source}:{q[:40]}", 86400, [Source(source, load)], "Search")).value
                except DataUnavailable:
                    return None

            asked = [asyncio.create_task(ask("Yahoo Finance", lambda: self.p.yahoo.search(q[:40]))), asyncio.create_task(ask("CoinGecko", lambda: self.p.coingecko.search(q[:40])))]
            # A source that is waiting for its rate limit must not hold up the other. Its answer is used next time.
            self._searches |= set(asked)
            await asyncio.wait(asked, timeout=4)
            self._searches = {t for t in self._searches if not t.done()}
            stocks, coins = (t.result() if t.done() else None for t in asked)
            if stocks is None and re.fullmatch(r"[a-z]{1,5}(\.[a-z])?", q) and f"stock:{q.upper()}" not in pool:
                stocks = [{"id": f"stock:{q.upper()}", "symbol": q.upper(), "name": "US stock with this ticker, if there is one", "kind": "stock", "image": None}]
            found += [e for e in [*(stocks or []), *(coins or [])] if e["id"] not in pool]
            found.sort(key=lambda e: e["symbol"].lower() != q)  # an exact ticker first; the rest keeps its order
        return found[:limit]

    # --- quotes -----------------------------------------------------------------------------------------
    async def quote(self, asset_id: str) -> Quote:
        kind, ref = split_id(asset_id)
        if kind == "crypto":
            row, prov = await self.coin_row(ref)
            if row["price_source"] == "Binance":
                prov = Provenance(source="Binance", fetched_at=row["price_as_of"], synthetic=self.settings.simulated)
            return Quote(asset_id=asset_id, symbol=row["symbol"], name=row["name"], kind=kind, price=row["price"],
                         change_pct=row["change_24h"], volume_24h=row["volume_24h"], provenance=prov)
        if kind == "dex":
            pair, prov = await self.dex_pair(asset_id)
            if not pair.price:
                raise DataUnavailable(pair.base_symbol, ["no price for this pool"])
            return Quote(asset_id=asset_id, symbol=pair.base_symbol, name=pair.base_name, kind=kind, price=pair.price,
                         change_pct=pair.change_24h, volume_24h=pair.volume_24h, provenance=prov)
        return await self._stock_quote(asset_id, kind, ref)

    async def _stock_quote(self, asset_id: str, kind: str, symbol: str) -> Quote:
        async def yahoo() -> dict[str, Any]:
            return (await self.p.yahoo.quote(symbol, kind)).model_dump()

        async def table() -> dict[str, Any] | None:
            rows, prov = await self.stock_table()
            row = next((r for r in rows if r["symbol"] == symbol), None)
            return row if row and prov.status != "stale" else None

        chain = [Source("Yahoo Finance", yahoo, STOCK_DELAY, as_of=lambda v: v["as_of"])]
        if kind == "stock":
            chain.append(Source("Yahoo Finance", table, STOCK_DELAY, as_of=lambda v: v["as_of"]))
        try:
            result = await self.cache.fetch(f"quote:{asset_id}", 60, chain, symbol)
        except DataUnavailable:
            candles, prov = await self.candles(asset_id, "1d", int(now()) - 10 * 86400)
            prov = prov.model_copy(update={"status": "stale", "note": "last daily close"})
            name = universe.STOCKS.get(symbol, (symbol,))[0]
            return Quote(asset_id=asset_id, symbol=symbol, name=name, kind=kind, price=candles[-1].close, provenance=prov)
        v = result.value
        known = {"stock": universe.STOCKS.get(symbol, (None,))[0], "etf": universe.ETFS.get(symbol),
                 "index": universe.INDICES.get(symbol)}[kind]
        prov = result.provenance.model_copy(update={"note": self._stock_note() or result.provenance.note})
        return Quote(asset_id=asset_id, symbol=symbol, name=known or v["name"], kind=kind, price=v["price"],
                     change_pct=v["change_pct"], volume_24h=v["volume"], provenance=prov)

    async def dex_pair(self, asset_id: str) -> tuple[DexPair, Provenance]:
        _, ref = split_id(asset_id)
        network, _, address = ref.partition(":")

        async def load() -> dict[str, Any] | None:
            pair = await self.p.dexscreener.pair(network, address)
            return pair.model_dump(exclude={"key"}) if pair else None

        result = await self.cache.fetch(f"dex:pair:{ref}", 30, [Source("DexScreener", load)], "DEX pool")
        return DexPair(**result.value), result.provenance

    # --- candles ----------------------------------------------------------------------------------------
    async def _candle_chain(self, asset_id: str, interval: str) -> list[tuple[str, CandleLoader, int, str]]:
        """(source, loader, delay, note) in order of preference."""
        kind, ref = split_id(asset_id)
        p = self.p
        if kind == "dex":
            network, _, address = ref.partition(":")
            return [("GeckoTerminal", lambda s, e: p.geckoterminal.candles(network, address, interval), 0, "")]
        if kind != "crypto":
            note = "Prices adjusted for splits, not for dividends"
            chain = [("Yahoo Finance", lambda s, e: p.yahoo.candles(ref, interval, s, e), STOCK_DELAY, note)]
            for name, api in (("Stooq", p.stooq), ("Alpha Vantage", p.alphavantage)):
                if api.client.spec.configured:
                    chain.append((name, lambda s, e, api=api: api.candles(ref, interval, s, e, kind), STOCK_DELAY, note))
            return chain
        symbol = universe.CRYPTO[ref][0] if ref in universe.CRYPTO else (await self.asset(asset_id)).symbol
        chain: list[tuple[str, CandleLoader, int, str]] = []
        if symbol not in universe.STABLECOINS:
            on_binance, price = await self._listing(ref, symbol)
            if on_binance:
                chain.append(("Binance", lambda s, e: p.binance.candles(symbol, interval, s, e), 0, "USDT pair"))
            if on_binance or price or ref in universe.CRYPTO:
                for name, api in (("Coinbase", p.coinbase), ("Kraken", p.kraken)):
                    load = lambda s, e, api=api: api.candles(symbol, interval, s, e)  # noqa: E731
                    sure = on_binance or not price
                    chain.append((name, load if sure else self._checked(name, load, price, INTERVAL_SECONDS[interval]), 0, "USD pair"))
        chain.append(("CoinGecko", lambda s, e: p.coingecko.candles(ref, interval), 0, "No volume data"))
        return chain

    async def _listing(self, coin_id: str, symbol: str) -> tuple[bool, float | None]:
        """Whether Binance's pair is this coin, and the coin's price. Tickers are not unique, so the prices must agree."""
        try:
            row, _ = await self.coin_row(coin_id)
            tick = (await self.binance_tickers()).value.get(symbol)
        except (DataUnavailable, UnknownAsset):
            return coin_id in universe.CRYPTO, None
        return bool(tick) and abs(tick["price"] / row["price"] - 1) < 2 * MISMATCH, row["price"]

    @staticmethod
    def _checked(name: str, load: CandleLoader, price: float | None, step: int) -> CandleLoader:
        """For a coin that Binance does not confirm: the newest bar must be current and agree with the coin's price."""
        async def run(start: int, end: int) -> list[Candle]:
            bars = await load(start, end)
            if not bars or not price or bars[-1].ts < now() - max(3 * step, 2 * 86400) or abs(bars[-1].close / price - 1) > 2 * MISMATCH:
                raise BadResponse(f"{name}: the pair with this ticker could not be confirmed as the same coin")
            return bars
        return run

    def _stored(self, asset_id: str, interval: str, source: str, start: int, end: int) -> list[Candle]:
        rows = self.db.query("SELECT ts,open,high,low,close,volume FROM candles WHERE asset_id=? AND interval=? AND source=? "
                             "AND ts BETWEEN ? AND ? ORDER BY ts", (asset_id, interval, source, start, end))
        return [Candle(**r) for r in rows]

    def _store(self, asset_id: str, interval: str, source: str, candles: list[Candle], start: int, end: int) -> None:
        """`start`-`end` is the range that was asked for and is now fully known for this source."""
        with self.db.transaction():
            self.db.many("INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?,?,?,?)",
                         [(asset_id, interval, source, c.ts, c.open, c.high, c.low, c.close, c.volume)
                          for c in candles if c.closed])
            self.db.execute("INSERT INTO candle_meta VALUES (?,?,?,?,?) ON CONFLICT DO UPDATE SET "
                            "covered_from=MIN(covered_from, excluded.covered_from), covered_to=MAX(covered_to, excluded.covered_to)",
                            (asset_id, interval, source, start, end))

    def _rewritten(self, stored: list[Candle], fresh: list[Candle]) -> bool:
        """True when a provider re-adjusted old prices (after a split), which makes the stored series unusable."""
        old = {c.ts: c.close for c in stored}
        shared = [(old[c.ts], c.close) for c in fresh if c.ts in old and c.closed]
        return any(abs(a / b - 1) > 0.01 for a, b in shared)

    async def candles(self, asset_id: str, interval: str, start: int, end: int | None = None) -> tuple[list[Candle], Provenance]:
        """Candles from one single source. The last one may still be forming (`closed` is False)."""
        step = INTERVAL_SECONDS[interval]
        end = min(end or int(now()) + 1, int(now()) + 1)
        start = start // step * step
        fresh_for = min(max(step / 5, 60), 1800)
        async with self._locks.setdefault((asset_id, interval), asyncio.Lock()):
            reasons: list[str] = []
            for source, load, delay, note in await self._candle_chain(asset_id, interval):
                key = (asset_id, interval, source)
                meta = self.db.one("SELECT * FROM candle_meta WHERE asset_id=? AND interval=? AND source=?", key)
                stored = self._stored(*key, start, end)
                covered = bool(meta and stored and meta["covered_from"] <= start)
                # Nothing new can appear while the exchange is closed.
                settled = asset_id.startswith(("stock:", "etf:", "index:")) and not market_status()["open"] and bool(meta) and meta["covered_to"] >= last_session_settled()
                # The bar that is still forming is only kept in memory, so after a restart it has to be read again.
                if covered and (settled or (meta["covered_to"] >= end - fresh_for and key in self._forming)):
                    forming = self._forming.get(key)
                    tail = [forming] if forming and stored[-1].ts < forming.ts <= end else []
                    return stored + tail, self._candle_prov(source, min(meta["covered_to"], now()), delay, note)
                # Re-read a few known bars, so a later price adjustment is noticed. Never leave a gap behind.
                since = min(stored[-1].ts - 5 * step, meta["covered_to"]) if covered else start
                since, until = max(since, start), end if covered or not meta else max(end, meta["covered_to"])
                try:
                    loaded = await load(since, until)
                    if covered and self._rewritten(stored, loaded):
                        log.info("%s re-adjusted %s; reloading its history", source, asset_id)
                        with self.db.transaction():
                            self.db.execute("DELETE FROM candles WHERE asset_id=? AND interval=? AND source=?", key)
                            self.db.execute("DELETE FROM candle_meta WHERE asset_id=? AND interval=? AND source=?", key)
                        since, stored = start, []
                        loaded = await load(start, end)
                    if not loaded:
                        raise BadResponse(f"{source}: no candles")
                except ProviderError as exc:
                    reasons.append(str(exc))
                    continue
                except (KeyError, TypeError, ValueError, IndexError, StopIteration) as exc:
                    log.warning("%s candles changed format: %r", source, exc)
                    reasons.append(f"{source}: unexpected response format")
                    continue
                self._store(*key, loaded, since, until)
                self._forming[key] = next((c for c in reversed(loaded) if not c.closed), None)
                merged = {c.ts: c for c in stored} | {c.ts: c for c in loaded}
                series = [merged[ts] for ts in sorted(merged) if start <= ts <= end]
                if series:
                    return series, self._candle_prov(source, now(), delay, note)
                reasons.append(f"{source}: no candles in this range")
            return self._last_resort(asset_id, interval, start, end, reasons)

    def _last_resort(self, asset_id: str, interval: str, start: int, end: int, reasons: list[str]):
        best = self.db.one("SELECT source, COUNT(*) n FROM candles WHERE asset_id=? AND interval=? AND ts BETWEEN ? AND ? "
                           "GROUP BY source ORDER BY n DESC", (asset_id, interval, start, end))
        if not best:
            raise DataUnavailable(f"Price history for {asset_id.split(':', 1)[1]}", reasons or ["no provider covers it"])
        series = self._stored(asset_id, interval, best["source"], start, end)
        meta = self.db.one("SELECT covered_to FROM candle_meta WHERE asset_id=? AND interval=? AND source=?",
                           (asset_id, interval, best["source"]))
        prov = self._candle_prov(best["source"], meta["covered_to"], 0, reasons[0] if reasons else "")
        return series, prov.model_copy(update={"status": "stale"})

    def _candle_prov(self, source: str, fetched_at: float, delay: int, note: str) -> Provenance:
        return Provenance(source=source, fetched_at=fetched_at, status="delayed" if delay else "live", delay_minutes=delay,
                          note=note, synthetic=self.settings.simulated)

    def pause_left(self, asset_id: str) -> float:
        """Seconds until the main source of this kind of asset may be asked again."""
        kind = asset_id.partition(":")[0]
        return {"crypto": self.p.binance, "dex": self.p.geckoterminal}.get(kind, self.p.yahoo).client.pause_left

    async def patiently(self, asset_id: str, load: Callable[[], Awaitable[Any]], until: float) -> Any:
        """For background work. A source that asked for a pause gets it, and then the work goes on where it stopped."""
        for attempt in range(5):
            while (pause := self.pause_left(asset_id)) and now() + pause < until:  # noqa: ASYNC110
                await asyncio.sleep(pause + 0.05)
            try:
                return await load()
            except DataUnavailable:
                if attempt == 4 or not 0 < self.pause_left(asset_id) < until - now():
                    raise

    @staticmethod
    def pegged(row: dict[str, Any]) -> bool:
        """Stablecoins. New ones appear all the time, so the name and a flat price count too."""
        s = row["symbol"]
        flat = abs(row["price"] - 1) < 0.02 and abs(row["change_7d"] or 0) < 0.5
        return s in universe.STABLECOINS or "USD" in s or s.startswith("EUR") or flat

    async def ids_for_scan(self) -> list[str]:
        """Large liquid coins from the current table, or the static list when the table is unavailable."""
        try:
            rows, _ = await self.crypto_table()
            coins = [r["id"] for r in rows if not self.pegged(r) and (r["volume_24h"] or 0) > 5e6][:60]
            memes = [c for c in universe.MEMES if c not in coins and any(r["id"] == c for r in rows)]
            coins += memes
        except DataUnavailable:
            coins = universe.SCAN_CRYPTO
        return [f"crypto:{c}" for c in coins] + universe.SCAN_STOCKS


__all__ = ["CoinRow", "MarketService", "UnknownAsset", "split_id"]
