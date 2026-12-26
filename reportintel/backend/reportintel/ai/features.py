"""Turns market data into numbers for the score and the model. A missing input stays None."""

from collections.abc import Sequence
from math import exp, log, log1p, sqrt

from ..market.safety import Safety
from ..providers.models import TokenMarket

NAMES = [
    "mom_5m",
    "mom_1h",
    "mom_6h",
    "mom_24h",
    "accel_5m",
    "accel_1h",
    "turnover",
    "buy_share",
    "buy_share_5m",
    "liquidity",
    "liq_ratio",
    "age",
    "holders",
    "holder_growth",
    "top10",
    "organic",
    "risk",
    "volatility",
    "breadth",
]


def _slog(pct: float | None) -> float | None:
    """Signed logarithm of a change in per cent, so that +3000% does not drown everything else."""
    return None if pct is None else (1 if pct >= 0 else -1) * log1p(abs(pct) / 100)


def _ratio(a: float | None, b: float | None, scale: float = 1) -> float | None:
    return None if a is None or not b else a * scale / b


def _log_ratio(a: float | None, b: float | None, scale: float) -> float | None:
    r = _ratio(a, b, scale)
    return None if r is None else max(-3.0, min(3.0, log(max(r, 1e-3))))


def hourly_volatility(m: TokenMarket, prices: Sequence[tuple[float, float]] = ()) -> tuple[float, bool]:
    """Standard deviation of one hour's logarithmic return, and whether it was measured (else derived from the last changes).
    prices are (unix seconds, price), oldest first."""
    steps = [
        (log(b[1] / a[1]) ** 2, b[0] - a[0]) for a, b in zip(prices, prices[1:], strict=False) if a[1] > 0 and b[1] > 0 and 0 < b[0] - a[0] <= 3600
    ]
    if len(steps) >= 20 and sum(d for _, d in steps) >= 3600:
        return min(3.0, max(0.005, sqrt(sum(r for r, _ in steps) / sum(d for _, d in steps) * 3600))), True
    guesses = [
        abs(x) / sqrt(h)
        for x, h in ((_slog(m.change_5m), 1 / 12), (_slog(m.change_1h), 1), (_slog(m.change_6h), 6), (_slog(m.change_24h), 24))
        if x is not None
    ]
    return (min(3.0, max(0.02, 1.25 * sum(guesses) / len(guesses))) if guesses else 0.25), False


def buy_share(m: TokenMarket) -> float | None:
    """Unique buyers when known, otherwise the number of purchases."""
    b, s = (m.buyers_1h, m.sellers_1h) if m.buyers_1h is not None and m.sellers_1h is not None else (m.buys_1h, m.sells_1h)
    return None if b is None or s is None or b + s < 10 else b / (b + s)


def build(m: TokenMarket, safety: Safety | None, volatility: float, breadth: float | None) -> dict[str, float | None]:
    five = None if m.buys_5m is None or m.sells_5m is None or m.buys_5m + m.sells_5m < 5 else m.buys_5m / (m.buys_5m + m.sells_5m)
    f = {
        "mom_5m": _slog(m.change_5m),
        "mom_1h": _slog(m.change_1h),
        "mom_6h": _slog(m.change_6h),
        "mom_24h": _slog(m.change_24h),
        "accel_5m": _log_ratio(m.volume_5m, m.volume_1h, 12),
        "accel_1h": _log_ratio(m.volume_1h, m.volume_6h, 6),
        "turnover": None if (t := _ratio(m.volume_1h, m.liquidity)) is None else log1p(t),
        "buy_share": buy_share(m),
        "buy_share_5m": five,
        "liquidity": None if m.liquidity is None else log(max(m.liquidity, 1)),
        "liq_ratio": None if (r := _ratio(m.liquidity, m.market_cap)) is None else min(r, 2.0),
        "age": None if m.age_minutes is None else log1p(m.age_minutes / 60),
        "holders": None if m.holders is None else log1p(m.holders),
        "holder_growth": _slog(m.holders_change_1h),
        "top10": None if safety is None or safety.top10_pct is None else safety.top10_pct / 100,
        "organic": m.organic_volume_share_1h,
        "risk": None if safety is None else safety.risk / 100,
        "volatility": volatility,
        "breadth": breadth,
    }
    return {k: None if (v := f[k]) is None else round(float(v), 6) for k in NAMES}


def scenarios(price: float, volatility: float, horizon_min: int) -> dict[str, float]:
    """Price ranges that follow from the volatility alone: about two thirds of all outcomes lie between 'down' and 'up', if returns
    were normally distributed. Meme coins have fatter tails, so the extreme case can be worse than shown."""
    sd = volatility * sqrt(horizon_min / 60)
    return {"strong_up": price * exp(1.64 * sd), "up": price * exp(sd), "down": price * exp(-sd), "strong_down": price * exp(-1.64 * sd)}
