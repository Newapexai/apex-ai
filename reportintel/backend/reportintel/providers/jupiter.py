"""Jupiter: token information (Tokens V2), prices (Price V3) and swaps (Swap V2 /build, which replaced the V1 quote and swap calls)."""

from typing import Any

from pydantic import BaseModel

from ..cache import redis
from ..errors import AppError, Unavailable
from .http import ProviderClient, in_trade
from .models import TokenMarket, https, num, when, whole


class SwapPlan(BaseModel):
    """A quote together with the instructions that carry it out."""

    input_mint: str
    output_mint: str
    amount_in: int
    out: int
    min_out: int
    slippage_bps: int
    price_impact_pct: float | None
    route: list[str]
    instructions: list[dict[str, Any]]
    lookup_tables: dict[str, list[str]]


class Jupiter:
    def __init__(self, client: ProviderClient):
        self.client = client

    @staticmethod
    def parse(t: dict[str, Any]) -> TokenMarket:
        audit, s5, s1, s6, s24 = ({**(t.get(k) or {})} for k in ("audit", "stats5m", "stats1h", "stats6h", "stats24h"))

        def volume(s: dict[str, Any]) -> float | None:
            b, v = num(s.get("buyVolume")), num(s.get("sellVolume"))
            return None if b is None and v is None else (b or 0) + (v or 0)

        organic, v1 = [num(s1.get(k)) for k in ("buyOrganicVolume", "sellOrganicVolume")], volume(s1)
        pool = t.get("firstPool") or {}
        return TokenMarket(
            mint=t["id"],
            symbol=str(t.get("symbol") or "?")[:32],
            name=str(t.get("name") or "?")[:80],
            decimals=whole(t.get("decimals")),
            image=https(t.get("icon")),
            launchpad=t.get("launchpad"),
            pool_created_at=when(pool.get("createdAt")),
            price=num(t.get("usdPrice")),
            market_cap=num(t.get("mcap")),
            fdv=num(t.get("fdv")),
            liquidity=num(t.get("liquidity")),
            volume_5m=volume(s5),
            volume_1h=v1,
            volume_6h=volume(s6),
            volume_24h=volume(s24),
            change_5m=num(s5.get("priceChange")),
            change_1h=num(s1.get("priceChange")),
            change_6h=num(s6.get("priceChange")),
            change_24h=num(s24.get("priceChange")),
            buys_5m=whole(s5.get("numBuys")),
            sells_5m=whole(s5.get("numSells")),
            buys_1h=whole(s1.get("numBuys")),
            sells_1h=whole(s1.get("numSells")),
            traders_1h=whole(s1.get("numTraders")),
            organic_volume_share_1h=min(1.0, sum(x or 0 for x in organic) / v1) if v1 and any(x is not None for x in organic) else None,
            organic_score=num(t.get("organicScore")),
            holders=whole(t.get("holderCount")),
            holders_change_1h=num(s1.get("holderChange")),
            liquidity_change_1h=num(s1.get("liquidityChange")),
            top_holders_pct=num(audit.get("topHoldersPercentage")),
            dev_pct=num(audit.get("devBalancePercentage")),
            mint_authority_disabled=audit.get("mintAuthorityDisabled"),
            freeze_authority_disabled=audit.get("freezeAuthorityDisabled"),
            flagged_suspicious=audit.get("isSus"),
            verified=t.get("isVerified"),
            sources=["jupiter"],
        )

    def _many(self, rows: Any) -> list[TokenMarket]:
        out = []
        for r in rows if isinstance(rows, list) else []:
            try:
                out.append(self.parse(r))
            except (KeyError, TypeError, ValueError):
                continue
        return out

    async def recent(self) -> list[TokenMarket]:
        return self._many(await self.client.get("/tokens/v2/recent"))

    async def trending(self, interval: str = "1h") -> list[TokenMarket]:
        return self._many(await self.client.get(f"/tokens/v2/toptrending/{interval}", limit=100))

    async def tokens(self, mints: list[str]) -> list[TokenMarket]:
        out = []
        for i in range(0, len(mints), 100):
            out += self._many(await self.client.get("/tokens/v2/search", query=",".join(mints[i : i + 100])))
        return out

    async def search(self, query: str) -> list[TokenMarket]:
        return self._many(await self.client.get("/tokens/v2/search", query=query[:60]))

    async def prices(self, mints: list[str]) -> dict[str, float]:
        """Prices in US dollars. Position monitoring always asks; for everything else a price may be ten seconds old."""
        out: dict[str, float] = {}
        mints = list(dict.fromkeys(mints))
        if not in_trade() and mints:
            known = zip(mints, await redis().mget([f"price:{m}" for m in mints]), strict=True)
            out = {m: float(p) for m, p in known if p is not None}
        missing = [m for m in mints if m not in out]
        for i in range(0, len(missing), 50):
            data = await self.client.get("/price/v3", ids=",".join(missing[i : i + 50]))
            fresh = {mint: p for mint, row in data.items() if row and (p := num(row.get("usdPrice")))}
            pipe = redis().pipeline(transaction=False)
            for mint, p in fresh.items():
                pipe.set(f"price:{mint}", p, ex=10)
            await pipe.execute()
            out |= fresh
        return out

    async def quote(self, input_mint: str, output_mint: str, amount: int) -> tuple[int, float | None]:
        """Price only, for nobody in particular: what this amount would bring and its price impact."""
        d = await self.client.get("/swap/v2/order", inputMint=input_mint, outputMint=output_mint, amount=str(amount))
        return whole(d.get("outAmount")) or 0, impact(d)

    async def swap(self, input_mint: str, output_mint: str, amount: int, slippage_bps: int, taker: str) -> SwapPlan:
        d = await self.client.get(
            "/swap/v2/build", inputMint=input_mint, outputMint=output_mint, amount=str(amount), slippageBps=slippage_bps, taker=taker
        )
        try:
            ixs = [
                *(d.get("setupInstructions") or []),
                d["swapInstruction"],
                *([d["cleanupInstruction"]] if d.get("cleanupInstruction") else []),
                *(d.get("otherInstructions") or []),
            ]
            plan = SwapPlan(
                input_mint=d["inputMint"],
                output_mint=d["outputMint"],
                amount_in=int(d["inAmount"]),
                out=int(d["outAmount"]),
                min_out=int(d["otherAmountThreshold"]),
                slippage_bps=int(d["slippageBps"]),
                price_impact_pct=impact(d),
                route=[str((r.get("swapInfo") or {}).get("label") or "?") for r in d.get("routePlan") or []],
                instructions=ixs,
                lookup_tables=d.get("addressesByLookupTableAddress") or {},
            )
        except (KeyError, TypeError, ValueError) as e:
            raise Unavailable("Jupiter answered in an unknown format. No transaction was made.") from e
        if (plan.input_mint, plan.output_mint, plan.amount_in) != (input_mint, output_mint, amount) or plan.slippage_bps > slippage_bps:
            raise AppError("Jupiter's quote does not match the request. No transaction was made.")
        if plan.out <= 0 or not 0 < plan.min_out <= plan.out:
            raise AppError("There is no usable price for this trade.")
        return plan


def impact(d: dict[str, Any]) -> float | None:
    """Price impact in per cent as a positive number. Jupiter sends a fraction."""
    v = num(d.get("priceImpactPct", d.get("priceImpact")))
    return None if v is None else abs(v) * 100
