"""Risk and return statistics. An undefined result is None, never a made-up zero."""

import math
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray

PERIODS_PER_YEAR = {
    "crypto": {"5m": 105120, "15m": 35040, "1h": 8760, "4h": 2190, "1d": 365, "1w": 52},
    # 6.5 trading hours, 252 trading days
    "stock": {"5m": 19656, "15m": 6552, "1h": 1764, "4h": 504, "1d": 252, "1w": 52},
}


def periods_per_year(kind: str, interval: str) -> int:
    return PERIODS_PER_YEAR["crypto" if kind in ("crypto", "dex") else "stock"][interval]


def returns(prices: ArrayLike) -> NDArray[np.float64]:
    p = np.asarray(prices, dtype=np.float64)
    return p[1:] / p[:-1] - 1 if p.size > 1 else np.array([])


def volatility(prices: ArrayLike, per_year: int, window: int | None = None) -> float | None:
    """Annualised standard deviation of log returns, in percent."""
    p = np.asarray(prices, dtype=np.float64)
    r = np.diff(np.log(p)) if p.size > 1 and np.all(p > 0) else np.array([])
    if window:
        r = r[-window:]
    return float(np.std(r, ddof=1) * math.sqrt(per_year) * 100) if r.size >= 5 else None


def drawdown_series(values: ArrayLike) -> NDArray[np.float64]:
    """Percent below the running peak, zero or negative."""
    v = np.asarray(values, dtype=np.float64)
    if v.size == 0:
        return v
    return (v / np.maximum.accumulate(v) - 1) * 100


def max_drawdown(values: ArrayLike) -> dict[str, Any] | None:
    v = np.asarray(values, dtype=np.float64)
    if v.size < 2:
        return None
    dd = drawdown_series(v)
    trough = int(np.argmin(dd))
    peak = int(np.argmax(v[:trough + 1]))
    after = np.flatnonzero(v[trough:] >= v[peak])
    return {"pct": float(dd[trough]), "peak": peak, "trough": trough,
            "recovered": int(trough + after[0]) if after.size and trough > peak else None, "current_pct": float(dd[-1])}


def sharpe(rets: ArrayLike, per_year: int, risk_free: float = 0.0) -> float | None:
    """Annualised Sharpe ratio. `risk_free` is an annual rate, for example 0.04."""
    r = np.asarray(rets, dtype=np.float64)
    if r.size < 20:
        return None
    sd = float(np.std(r, ddof=1))
    return float((np.mean(r) - risk_free / per_year) / sd * math.sqrt(per_year)) if sd > 1e-12 else None


def sortino(rets: ArrayLike, per_year: int, risk_free: float = 0.0) -> float | None:
    r = np.asarray(rets, dtype=np.float64)
    if r.size < 20:
        return None
    excess = r - risk_free / per_year
    down = math.sqrt(float(np.mean(np.minimum(excess, 0) ** 2)))
    return float(np.mean(excess) / down * math.sqrt(per_year)) if down > 1e-12 else None


def correlation(a: ArrayLike, b: ArrayLike) -> float | None:
    """Pearson correlation of returns, not of prices: two rising prices always look correlated."""
    x, y = returns(a), returns(b)
    if x.size != y.size or x.size < 20 or np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def risk_reward(entry: float, stop: float, target: float) -> dict[str, float] | None:
    """Reward per unit of risk, and the win rate at which the trade breaks even."""
    risk, reward = entry - stop, target - entry
    if risk == 0 or risk * reward <= 0:
        return None
    ratio = reward / risk
    return {"ratio": ratio, "risk_pct": abs(risk) / entry * 100, "reward_pct": abs(reward) / entry * 100,
            "breakeven_win_rate": 1 / (1 + ratio)}
