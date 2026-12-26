from datetime import UTC, datetime
from math import isfinite
from typing import Any

from pydantic import BaseModel, Field

from ..clock import now


def num(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if isfinite(x) else None


def whole(v: Any) -> int | None:
    x = num(v)
    return None if x is None else int(x)


def when(v: Any) -> datetime | None:
    if isinstance(v, int | float):
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, UTC)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None


def https(v: Any) -> str | None:
    return v if isinstance(v, str) and v.startswith("https://") and len(v) < 500 else None


class TokenMarket(BaseModel):
    """What the providers say about one token. A field nobody delivered stays None and is shown as unknown."""

    mint: str
    symbol: str = "?"
    name: str = "?"
    decimals: int | None = None
    image: str | None = None
    launchpad: str | None = None
    dex: str | None = None
    pool: str | None = None
    pool_created_at: datetime | None = None
    price: float | None = None
    market_cap: float | None = None
    fdv: float | None = None
    liquidity: float | None = None
    volume_5m: float | None = None
    volume_1h: float | None = None
    volume_6h: float | None = None
    volume_24h: float | None = None
    change_5m: float | None = None
    change_1h: float | None = None
    change_6h: float | None = None
    change_24h: float | None = None
    buys_5m: int | None = None
    sells_5m: int | None = None
    buys_1h: int | None = None
    sells_1h: int | None = None
    buyers_1h: int | None = None
    sellers_1h: int | None = None
    traders_1h: int | None = None
    organic_volume_share_1h: float | None = None
    organic_score: float | None = None
    holders: int | None = None
    holders_change_1h: float | None = None
    liquidity_change_1h: float | None = None
    top_holders_pct: float | None = None
    dev_pct: float | None = None
    mint_authority_disabled: bool | None = None
    freeze_authority_disabled: bool | None = None
    flagged_suspicious: bool | None = None
    verified: bool | None = None
    promoted: bool = False
    sources: list[str] = Field(default_factory=list)
    as_of: datetime = Field(default_factory=now)

    def merge(self, other: "TokenMarket") -> "TokenMarket":
        """Keeps own values and fills the gaps. The main source therefore stays the main source."""
        mine = self.model_dump()
        for k, v in other.model_dump().items():
            if k not in ("sources", "as_of", "promoted") and (mine[k] is None or mine[k] == "?") and v is not None:
                mine[k] = v
        mine["sources"] = list(dict.fromkeys(self.sources + other.sources))
        mine["promoted"] = self.promoted or other.promoted
        return TokenMarket(**mine)

    @property
    def age_minutes(self) -> float | None:
        return None if self.pool_created_at is None else max(0.0, (now() - self.pool_created_at).total_seconds() / 60)
