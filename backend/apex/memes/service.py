"""Finds DEX tokens, remembers how they change, and scores them. Research only: there is nothing to buy here."""

import asyncio
from typing import Any

from ..clock import now
from ..db import Database
from ..market.service import MarketService
from ..models import DexPair, HolderInfo, Provenance
from ..net.cache import Cache, DataUnavailable, Source
from ..net.client import ProviderError
from ..providers.registry import Providers
from .engine import assess

QUOTES = {"USDC", "USDT", "SOL", "WSOL", "ETH", "WETH", "BNB", "WBNB", "DAI", "WBTC", "CBBTC", "USD1", "USDS"}


class MemeService:
    def __init__(self, db: Database, cache: Cache, market: MarketService, providers: Providers, synthetic: bool = False):
        self.db, self.cache, self.market, self.p, self.synthetic = db, cache, market, providers, synthetic

    async def _dexscreener(self) -> list[dict[str, Any]]:
        promoted = await self.p.dexscreener.promoted()
        kinds = {p["address"]: p["kind"] for p in promoted}
        by_network: dict[str, list[str]] = {}
        for p in promoted:
            by_network.setdefault(p["network"], []).append(p["address"])
        out = []
        for network, addresses in sorted(by_network.items(), key=lambda kv: -len(kv[1]))[:5]:
            for pair in await self.p.dexscreener.tokens(network, addresses[:60]):
                out.append({"pair": pair.model_dump(exclude={"key"}), "promoted": kinds.get(pair.base_address), "found_by": "DexScreener promotion"})
        return out

    async def _pools(self, which: str) -> list[dict[str, Any]]:
        pools = await (self.p.geckoterminal.trending() if which == "trending" else self.p.geckoterminal.new_pools())
        label = "GeckoTerminal trending" if which == "trending" else "GeckoTerminal new pools"
        return [{"pair": p.model_dump(exclude={"key"}), "promoted": None, "found_by": label} for p in pools]

    def _history(self, key: str) -> list[dict[str, Any]]:
        return self.db.query("SELECT ts, price, liquidity, volume_24h FROM dex_snapshots WHERE pair_key=? AND ts>? ORDER BY ts",
                             (key, now() - 2 * 86400))

    def _remember(self, pairs: list[tuple[DexPair, str]]) -> None:
        stamp = now()
        with self.db.transaction():
            for pair, source in pairs:
                last = self.db.one("SELECT MAX(ts) t FROM dex_snapshots WHERE pair_key=?", (pair.key,))
                if not last["t"] or stamp - last["t"] > 240:
                    self.db.execute("INSERT INTO dex_snapshots VALUES (?,?,?,?,?,?,?)", (
                        pair.key, stamp, pair.price, pair.liquidity, pair.volume_24h, pair.volume_1h, source))
            self.db.execute("DELETE FROM dex_snapshots WHERE ts<?", (stamp - 14 * 86400,))

    async def discover(self) -> dict[str, Any]:
        """Merge all sources. Each may fail on its own; only when all fail is it an error."""
        jobs = {
            "DexScreener": self.cache.fetch("memes:ds", 180, [Source("DexScreener", self._dexscreener)], "DexScreener tokens", 6 * 3600),
            "GeckoTerminal trending": self.cache.fetch("memes:trending", 180, [Source("GeckoTerminal", lambda: self._pools("trending"))],
                                                       "Trending pools", 6 * 3600),
            "GeckoTerminal new pools": self.cache.fetch("memes:new", 180, [Source("GeckoTerminal", lambda: self._pools("new"))],
                                                        "New pools", 6 * 3600),
        }
        results = dict(zip(jobs, await asyncio.gather(*jobs.values(), return_exceptions=True), strict=True))
        sources, merged = [], {}
        for name, result in results.items():
            if isinstance(result, DataUnavailable):
                sources.append({"name": name, "error": str(result), "provenance": None})
                continue
            if isinstance(result, BaseException):
                raise result
            sources.append({"name": name, "error": None, "provenance": result.provenance})
            for item in result.value:
                pair = DexPair(**item["pair"])
                if pair.base_symbol.upper() in QUOTES or not pair.price:
                    continue
                known = merged.get(pair.key)
                if known is None:
                    merged[pair.key] = {"pair": pair, "promoted": item["promoted"], "found_by": [item["found_by"]], "prov": result.provenance}
                    continue
                known["promoted"] = known["promoted"] or item["promoted"]
                known["found_by"].append(item["found_by"])
        if not merged and all(s["error"] for s in sources):
            raise DataUnavailable("DEX token data", [s["error"] for s in sources])
        # One token can have many pools; keep the deepest.
        best: dict[tuple[str, str], dict[str, Any]] = {}
        for item in merged.values():
            token = (item["pair"].network, item["pair"].base_address)
            if token not in best or (item["pair"].liquidity or 0) > (best[token]["pair"].liquidity or 0):
                best[token] = item
        fresh = [(i["pair"], i["prov"].source) for i in best.values() if i["prov"].status != "stale"]
        rows = [{**assess(i["pair"], self._history(i["pair"].key), None, i["promoted"]), "found_by": i["found_by"],
                 "provenance": i["prov"]} for i in best.values()]
        self._remember(fresh)
        rows.sort(key=lambda r: -r["activity"])
        return {"tokens": rows, "sources": sources, "synthetic": self.synthetic}

    async def detail(self, asset_id: str) -> dict[str, Any]:
        pair, prov = await self.market.dex_pair(asset_id)
        holders: HolderInfo | None = None
        holder_prov: Provenance | None = None

        async def load() -> dict[str, Any]:
            return (await self.p.geckoterminal.holders(pair.network, pair.base_address)).model_dump()

        try:
            found = await self.cache.fetch(f"holders:{pair.network}:{pair.base_address}", 3600, [Source("GeckoTerminal", load)], "Holders")
            holders, holder_prov = HolderInfo(**found.value), found.provenance
        except (DataUnavailable, ProviderError):
            pass
        ds = self.cache.peek("memes:ds")
        promoted = next((i["promoted"] for i in (ds.value if ds else []) if i["pair"]["base_address"] == pair.base_address), None)
        history = self._history(pair.key)
        self._remember([(pair, prov.source)] if prov.status != "stale" else [])
        return {**assess(pair, history, holders, promoted), "history": history, "provenance": prov, "holders_provenance": holder_prov}

    async def search(self, query: str) -> list[dict[str, Any]]:
        async def load() -> list[dict[str, Any]]:
            return [p.model_dump(exclude={"key"}) for p in await self.p.dexscreener.search(query)]

        result = await self.cache.fetch(f"memes:search:{query.lower()[:60]}", 120, [Source("DexScreener", load)], "Token search", 3600)
        pairs = [DexPair(**p) for p in result.value]
        return [{**assess(p, self._history(p.key)), "found_by": ["Search"], "provenance": result.provenance}
                for p in sorted(pairs, key=lambda p: -(p.liquidity or 0))[:20]]
