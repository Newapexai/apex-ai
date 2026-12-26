"""Domain models shared by providers, services and the API."""

import math
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, computed_field

from .clock import now


def _finite(value: Any) -> float | None:
    """Numbers from upstream arrive as numbers, strings, null, '' or 'NaN'. Unknown stays None, never 0."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


Num = Annotated[float | None, BeforeValidator(_finite)]
Status = Literal["live", "delayed", "cached", "stale"]
AssetClass = Literal["crypto", "stock", "etf", "index", "dex"]
Interval = Literal["5m", "15m", "1h", "4h", "1d", "1w"]
INTERVAL_SECONDS: dict[str, int] = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}

finite = _finite


class Provenance(BaseModel):
    """Where a value came from and how far it can be trusted to be current."""

    source: str
    fetched_at: float
    as_of: float | None = None
    status: Status = "live"
    delay_minutes: int = 0
    note: str = ""
    synthetic: bool = False

    @computed_field
    @property
    def age_s(self) -> float:
        return round(max(0.0, now() - (self.as_of or self.fetched_at)), 1)


class AssetRef(BaseModel):
    id: str
    symbol: str
    name: str
    kind: AssetClass
    image: str | None = None


class CoinRow(BaseModel):
    """One line of the crypto market table."""

    id: str
    symbol: str
    name: str
    image: str | None = None
    price: float
    rank: int | None = None
    market_cap: Num = None
    fdv: Num = None
    volume_24h: Num = None
    change_1h: Num = None
    change_24h: Num = None
    change_7d: Num = None
    change_30d: Num = None
    high_24h: Num = None
    low_24h: Num = None
    ath: Num = None
    ath_change: Num = None
    circulating: Num = None
    total_supply: Num = None
    max_supply: Num = None
    sparkline: list[float] = []


class StockRow(BaseModel):
    symbol: str
    name: str
    kind: Literal["stock", "etf", "index"] = "stock"
    price: float
    change: Num = None
    change_pct: Num = None
    volume: Num = None
    traded: Num = None  # shares times price in the newest session
    sector: str | None = None
    previous_close: Num = None
    as_of: float | None = None
    sparkline: list[float] = []


class GlobalStats(BaseModel):
    market_cap: Num = None
    volume_24h: Num = None
    market_cap_change_24h: Num = None
    btc_dominance: Num = None
    eth_dominance: Num = None
    active_coins: int | None = None


class Candle(BaseModel):
    ts: int
    open: float
    high: float
    low: float
    close: float
    volume: Num = None
    closed: bool = True


class Quote(BaseModel):
    asset_id: str
    symbol: str
    name: str
    kind: AssetClass
    price: float
    change_pct: Num = None
    volume_24h: Num = None
    provenance: Provenance


class DexPair(BaseModel):
    """A DEX pool, normalised from DexScreener or GeckoTerminal."""

    network: str
    dex: str
    pair_address: str
    base_address: str
    base_symbol: str
    base_name: str
    quote_symbol: str
    price: Num = None
    liquidity: Num = None
    fdv: Num = None
    market_cap: Num = None
    volume_5m: Num = None
    volume_1h: Num = None
    volume_6h: Num = None
    volume_24h: Num = None
    change_5m: Num = None
    change_1h: Num = None
    change_6h: Num = None
    change_24h: Num = None
    buys_1h: int | None = None
    sells_1h: int | None = None
    buys_24h: int | None = None
    sells_24h: int | None = None
    created_at: float | None = None
    url: str | None = None
    image: str | None = None
    websites: list[str] = []
    socials: list[str] = []
    boosts: int = 0
    labels: list[str] = []

    @computed_field
    @property
    def key(self) -> str:
        return f"dex:{self.network}:{self.pair_address}"


class HolderInfo(BaseModel):
    holders: int | None = None
    top10_pct: Num = None
    as_of: float | None = None


def clean_candles(candles: list[Candle]) -> list[Candle]:
    """Sort, de-duplicate and drop physically impossible bars."""
    good: dict[int, Candle] = {}
    for c in candles:
        prices = (c.open, c.high, c.low, c.close)
        if not all(math.isfinite(p) and p > 0 for p in prices):
            continue
        if c.high < max(c.open, c.close, c.low) * (1 - 1e-9) or c.low > min(c.open, c.close) * (1 + 1e-9):
            continue
        good[c.ts] = c
    return [good[ts] for ts in sorted(good)]
