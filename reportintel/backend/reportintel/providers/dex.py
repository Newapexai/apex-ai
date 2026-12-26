"""DexScreener, GeckoTerminal and Birdeye. All three are turned into TokenMarket."""

from typing import Any

from .http import ProviderClient
from .models import TokenMarket, https, num, when, whole


class DexScreener:
    def __init__(self, client: ProviderClient):
        self.client = client

    @staticmethod
    def parse(p: dict[str, Any]) -> TokenMarket:
        v, c, t = p.get("volume") or {}, p.get("priceChange") or {}, p.get("txns") or {}
        h1, m5, base = t.get("h1") or {}, t.get("m5") or {}, p["baseToken"]
        return TokenMarket(
            mint=base["address"],
            symbol=str(base.get("symbol") or "?")[:32],
            name=str(base.get("name") or "?")[:80],
            image=https((p.get("info") or {}).get("imageUrl")),
            dex=p.get("dexId"),
            pool=p.get("pairAddress"),
            pool_created_at=when(p["pairCreatedAt"]) if p.get("pairCreatedAt") else None,
            price=num(p.get("priceUsd")),
            market_cap=num(p.get("marketCap")),
            fdv=num(p.get("fdv")),
            liquidity=num((p.get("liquidity") or {}).get("usd")),
            volume_5m=num(v.get("m5")),
            volume_1h=num(v.get("h1")),
            volume_6h=num(v.get("h6")),
            volume_24h=num(v.get("h24")),
            change_5m=num(c.get("m5")),
            change_1h=num(c.get("h1")),
            change_6h=num(c.get("h6")),
            change_24h=num(c.get("h24")),
            buys_5m=whole(m5.get("buys")),
            sells_5m=whole(m5.get("sells")),
            buys_1h=whole(h1.get("buys")),
            sells_1h=whole(h1.get("sells")),
            promoted=bool((p.get("boosts") or {}).get("active")),
            sources=["dexscreener"],
        )

    async def tokens(self, mints: list[str]) -> list[TokenMarket]:
        """The pool with the most liquidity stands for the token."""
        best: dict[str, TokenMarket] = {}
        for i in range(0, len(mints), 30):
            for row in await self.client.get(f"/tokens/v1/solana/{','.join(mints[i : i + 30])}") or []:
                try:
                    m = self.parse(row)
                except (KeyError, TypeError, ValueError):
                    continue
                if m.mint in mints and (m.mint not in best or (m.liquidity or 0) > (best[m.mint].liquidity or 0)):
                    best[m.mint] = m
        return list(best.values())

    async def promoted(self) -> list[str]:
        """Tokens somebody paid to show. That is advertising, so it only leads to a look at the token, never to a better score."""
        out: list[str] = []
        for path in ("/token-boosts/top/v1", "/token-profiles/latest/v1"):
            out += [r["tokenAddress"] for r in await self.client.get(path) or [] if r.get("chainId") == "solana" and r.get("tokenAddress")]
        return list(dict.fromkeys(out))


class GeckoTerminal:
    def __init__(self, client: ProviderClient):
        self.client = client

    @staticmethod
    def parse(pool: dict[str, Any], tokens: dict[str, dict[str, Any]]) -> TokenMarket:
        a, rel = pool["attributes"], pool["relationships"]
        base_id = rel["base_token"]["data"]["id"]
        base, h1, m5 = tokens.get(base_id, {}), *(((a.get("transactions") or {}).get(k) or {}) for k in ("h1", "m5"))
        v, c = a.get("volume_usd") or {}, a.get("price_change_percentage") or {}
        name = (a.get("name") or "?").split(" / ")[0]
        return TokenMarket(
            mint=base.get("address") or base_id.removeprefix("solana_"),
            symbol=str(base.get("symbol") or name)[:32],
            name=str(base.get("name") or name)[:80],
            decimals=whole(base.get("decimals")),
            image=https(base.get("image_url")),
            dex=((rel.get("dex") or {}).get("data") or {}).get("id"),
            pool=a["address"],
            pool_created_at=when(a.get("pool_created_at")),
            price=num(a.get("base_token_price_usd")),
            market_cap=num(a.get("market_cap_usd")),
            fdv=num(a.get("fdv_usd")),
            liquidity=num(a.get("reserve_in_usd")),
            volume_5m=num(v.get("m5")),
            volume_1h=num(v.get("h1")),
            volume_6h=num(v.get("h6")),
            volume_24h=num(v.get("h24")),
            change_5m=num(c.get("m5")),
            change_1h=num(c.get("h1")),
            change_6h=num(c.get("h6")),
            change_24h=num(c.get("h24")),
            buys_5m=whole(m5.get("buys")),
            sells_5m=whole(m5.get("sells")),
            buys_1h=whole(h1.get("buys")),
            sells_1h=whole(h1.get("sells")),
            buyers_1h=whole(h1.get("buyers")),
            sellers_1h=whole(h1.get("sellers")),
            sources=["geckoterminal"],
        )

    async def _pools(self, path: str) -> list[TokenMarket]:
        d = await self.client.get(path, include="base_token,quote_token,dex", page=1)
        tokens = {i["id"]: i.get("attributes") or {} for i in d.get("included") or [] if i.get("type") == "token"}
        out = []
        for p in d.get("data") or []:
            try:
                out.append(self.parse(p, tokens))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    async def trending(self) -> list[TokenMarket]:
        return await self._pools("/networks/solana/trending_pools")

    async def new_pools(self) -> list[TokenMarket]:
        """Fresh pools on Raydium, Pump.fun, PumpSwap, Meteora, Orca and others."""
        return await self._pools("/networks/solana/new_pools")

    async def token(self, mint: str) -> TokenMarket | None:
        pools = [p for p in await self._pools(f"/networks/solana/tokens/{mint}/pools") if p.mint == mint]
        return max(pools, key=lambda p: p.liquidity or 0, default=None)

    async def candles(self, pool: str, interval: str) -> list[list[float]]:
        unit, size = {"5m": ("minute", 5), "15m": ("minute", 15), "1h": ("hour", 1), "4h": ("hour", 4), "1d": ("day", 1)}[interval]
        d = await self.client.get(f"/networks/solana/pools/{pool}/ohlcv/{unit}", aggregate=size, limit=300, currency="usd")
        rows = [[num(x) for x in r[:6]] for r in d["data"]["attributes"]["ohlcv_list"]]
        return sorted(r for r in rows if all(x is not None for x in r))  # type: ignore[type-var,misc]


class Birdeye:
    """Optional. Used only when the operator has a key."""

    def __init__(self, client: ProviderClient):
        self.client = client

    async def token(self, mint: str) -> TokenMarket | None:
        d = (await self.client.get("/defi/token_overview", address=mint)).get("data")
        if not d:
            return None
        return TokenMarket(
            mint=mint,
            symbol=str(d.get("symbol") or "?")[:32],
            name=str(d.get("name") or "?")[:80],
            decimals=whole(d.get("decimals")),
            price=num(d.get("price")),
            market_cap=num(d.get("marketCap", d.get("mc"))),
            fdv=num(d.get("fdv")),
            liquidity=num(d.get("liquidity")),
            volume_1h=num(d.get("v1hUSD")),
            volume_24h=num(d.get("v24hUSD")),
            change_1h=num(d.get("priceChange1hPercent")),
            change_24h=num(d.get("priceChange24hPercent")),
            buys_1h=whole(d.get("buy1h")),
            sells_1h=whole(d.get("sell1h")),
            traders_1h=whole(d.get("uniqueWallet1h")),
            holders=whole(d.get("holder")),
            sources=["birdeye"],
        )
