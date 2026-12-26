"""DexScreener and GeckoTerminal, both normalised to DexPair."""

from typing import Any

from ..clock import now, parse_iso
from ..models import Candle, DexPair, HolderInfo, clean_candles, finite
from ..net.client import ProviderClient

# GeckoTerminal and DexScreener use different names for the same chain. DexScreener's are used internally.
GT_TO_DS = {"eth": "ethereum", "bsc": "bsc", "solana": "solana", "base": "base", "arbitrum": "arbitrum",
            "polygon_pos": "polygon", "avax": "avalanche", "sui-network": "sui", "ton": "ton", "tron": "tron"}
DS_TO_GT = {v: k for k, v in GT_TO_DS.items()}


def _https(urls: list[Any]) -> list[str]:
    return [u for u in urls if isinstance(u, str) and u.startswith("https://")][:5]


def _int(value: Any) -> int | None:
    number = finite(value)
    return None if number is None else int(number)


class DexScreener:
    def __init__(self, client: ProviderClient):
        self.client = client

    @staticmethod
    def parse(p: dict[str, Any]) -> DexPair:
        volume, change, txns = p.get("volume") or {}, p.get("priceChange") or {}, p.get("txns") or {}
        info = p.get("info") or {}
        base, quote = p["baseToken"], p.get("quoteToken") or {}
        created = finite(p.get("pairCreatedAt"))
        h1, h24 = txns.get("h1") or {}, txns.get("h24") or {}
        return DexPair(
            network=p["chainId"], dex=p.get("dexId", "unknown"), pair_address=p["pairAddress"],
            base_address=base["address"], base_symbol=(base.get("symbol") or "?")[:24], base_name=(base.get("name") or "?")[:80],
            quote_symbol=(quote.get("symbol") or "?")[:24], price=p.get("priceUsd"),
            liquidity=(p.get("liquidity") or {}).get("usd"), fdv=p.get("fdv"), market_cap=p.get("marketCap"),
            volume_5m=volume.get("m5"), volume_1h=volume.get("h1"), volume_6h=volume.get("h6"), volume_24h=volume.get("h24"),
            change_5m=change.get("m5"), change_1h=change.get("h1"), change_6h=change.get("h6"), change_24h=change.get("h24"),
            buys_1h=_int(h1.get("buys")), sells_1h=_int(h1.get("sells")),
            buys_24h=_int(h24.get("buys")), sells_24h=_int(h24.get("sells")),
            created_at=created / 1000 if created else None, url=next(iter(_https([p.get("url")])), None),
            image=next(iter(_https([info.get("imageUrl")])), None),
            websites=_https([w.get("url") for w in info.get("websites") or []]),
            socials=_https([s.get("url") for s in info.get("socials") or []]),
            boosts=_int((p.get("boosts") or {}).get("active")) or 0, labels=p.get("labels") or [])

    def _pairs(self, rows: list[dict[str, Any]] | None) -> list[DexPair]:
        out = []
        for row in rows or []:
            try:
                out.append(self.parse(row))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    async def search(self, query: str) -> list[DexPair]:
        return self._pairs((await self.client.get_json("/latest/dex/search", {"q": query})).get("pairs"))

    async def pair(self, network: str, address: str) -> DexPair | None:
        data = await self.client.get_json(f"/latest/dex/pairs/{network}/{address}")
        return next(iter(self._pairs(data.get("pairs"))), None)

    async def tokens(self, network: str, addresses: list[str]) -> list[DexPair]:
        out = []
        for i in range(0, len(addresses), 30):
            out += self._pairs(await self.client.get_json(f"/tokens/v1/{network}/{','.join(addresses[i:i + 30])}"))
        return out

    async def promoted(self) -> list[dict[str, str]]:
        """Tokens somebody paid to boost or profile. This is promotion, not organic interest."""
        seen: dict[tuple[str, str], dict[str, str]] = {}
        for path, kind in (("/token-boosts/latest/v1", "boost"), ("/token-boosts/top/v1", "boost"),
                           ("/token-profiles/latest/v1", "profile")):
            for r in await self.client.get_json(path) or []:
                if r.get("chainId") and r.get("tokenAddress"):
                    seen.setdefault((r["chainId"], r["tokenAddress"]),
                                    {"network": r["chainId"], "address": r["tokenAddress"], "kind": kind})
        return list(seen.values())


class GeckoTerminal:
    def __init__(self, client: ProviderClient):
        self.client = client

    @staticmethod
    def parse(pool: dict[str, Any], tokens: dict[str, dict[str, Any]]) -> DexPair:
        a, rel = pool["attributes"], pool.get("relationships") or {}
        network = pool["id"].split("_" + a["address"])[0]
        base_id = rel["base_token"]["data"]["id"]
        quote_id = ((rel.get("quote_token") or {}).get("data") or {}).get("id", "")
        base, quote = tokens.get(base_id, {}), tokens.get(quote_id, {})
        names = (a.get("name") or "? / ?").split(" / ")
        change, volume, txns = a.get("price_change_percentage") or {}, a.get("volume_usd") or {}, a.get("transactions") or {}
        h1, h24 = txns.get("h1") or {}, txns.get("h24") or {}
        ds_network = GT_TO_DS.get(network, network)
        return DexPair(
            network=ds_network, dex=((rel.get("dex") or {}).get("data") or {}).get("id", "unknown"), pair_address=a["address"],
            base_address=base.get("address") or base_id.removeprefix(network + "_"),
            base_symbol=(base.get("symbol") or names[0])[:24], base_name=(base.get("name") or names[0])[:80],
            quote_symbol=(quote.get("symbol") or names[-1].split(" ")[0])[:24], price=a.get("base_token_price_usd"),
            liquidity=a.get("reserve_in_usd"), fdv=a.get("fdv_usd"), market_cap=a.get("market_cap_usd"),
            volume_5m=volume.get("m5"), volume_1h=volume.get("h1"), volume_6h=volume.get("h6"), volume_24h=volume.get("h24"),
            change_5m=change.get("m5"), change_1h=change.get("h1"), change_6h=change.get("h6"), change_24h=change.get("h24"),
            buys_1h=_int(h1.get("buys")), sells_1h=_int(h1.get("sells")),
            buys_24h=_int(h24.get("buys")), sells_24h=_int(h24.get("sells")),
            created_at=parse_iso(a.get("pool_created_at")),
            url=f"https://www.geckoterminal.com/{network}/pools/{a['address']}",
            image=next(iter(_https([base.get("image_url")])), None))

    async def _pools(self, path: str) -> list[DexPair]:
        data = await self.client.get_json(path, {"include": "base_token,quote_token,dex", "page": 1})
        tokens = {i["id"]: i.get("attributes") or {} for i in data.get("included") or [] if i.get("type") == "token"}
        out = []
        for pool in data["data"]:
            try:
                out.append(self.parse(pool, tokens))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    async def trending(self) -> list[DexPair]:
        return await self._pools("/networks/trending_pools")

    async def new_pools(self) -> list[DexPair]:
        return await self._pools("/networks/new_pools")

    async def holders(self, network: str, token: str) -> HolderInfo:
        gt = DS_TO_GT.get(network, network)
        a = (await self.client.get_json(f"/networks/{gt}/tokens/{token}/info"))["data"]["attributes"]
        h = a.get("holders") or {}
        return HolderInfo(holders=_int(h.get("count")), top10_pct=(h.get("distribution_percentage") or {}).get("top_10"),
                          as_of=parse_iso(h.get("last_updated")))

    async def candles(self, network: str, pool: str, interval: str) -> list[Candle]:
        unit, size = {"5m": ("minute", 5), "15m": ("minute", 15), "1h": ("hour", 1), "4h": ("hour", 4),
                      "1d": ("day", 1)}[interval]
        gt = DS_TO_GT.get(network, network)
        data = await self.client.get_json(f"/networks/{gt}/pools/{pool}/ohlcv/{unit}",
                                          {"aggregate": size, "limit": 500, "currency": "usd"})
        step = {"minute": 60, "hour": 3600, "day": 86400}[unit] * size
        return clean_candles([Candle(ts=int(r[0]), open=r[1], high=r[2], low=r[3], close=r[4], volume=r[5],
                                     closed=r[0] + step <= now())
                              for r in data["data"]["attributes"]["ohlcv_list"]])
