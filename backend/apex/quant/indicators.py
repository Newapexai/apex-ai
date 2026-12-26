"""Technical indicators.

Every function takes 1-D arrays, returns an array of the same length with NaN while it warms up, and is
causal: the value at index t uses inputs up to and including t, never later ones.
"""

import numpy as np
from numpy.typing import ArrayLike, NDArray

Array = NDArray[np.float64]


def _arr(x: ArrayLike) -> Array:
    return np.asarray(x, dtype=np.float64)


def _check(period: int) -> None:
    if period < 1:
        raise ValueError("period must be at least 1")


def _windows(x: Array, n: int) -> Array:
    return np.lib.stride_tricks.sliding_window_view(x, n)


def _rolling(x: ArrayLike, n: int, func) -> Array:
    x = _arr(x)
    _check(n)
    out = np.full(x.size, np.nan)
    if x.size >= n:
        out[n - 1:] = func(_windows(x, n), axis=1)
    return out


def sma(x: ArrayLike, period: int) -> Array:
    return _rolling(x, period, np.mean)


def rolling_std(x: ArrayLike, period: int) -> Array:
    """Population standard deviation, the convention used for Bollinger Bands."""
    return _rolling(x, period, np.std)


def rolling_max(x: ArrayLike, period: int) -> Array:
    return _rolling(x, period, np.max)


def rolling_min(x: ArrayLike, period: int) -> Array:
    return _rolling(x, period, np.min)


def _smooth(x: Array, period: int, alpha: float) -> Array:
    """Exponential smoothing seeded with the simple mean of the first full window."""
    _check(period)
    out = np.full(x.size, np.nan)
    valid = np.flatnonzero(~np.isnan(x))
    if valid.size == 0:
        return out
    first = valid[0]
    seed = first + period - 1
    if seed >= x.size:
        return out
    value = float(np.mean(x[first:seed + 1]))
    out[seed] = value
    for i in range(seed + 1, x.size):
        value += alpha * (x[i] - value)
        out[i] = value
    return out


def ema(x: ArrayLike, period: int) -> Array:
    return _smooth(_arr(x), period, 2 / (period + 1))


def wilder(x: ArrayLike, period: int) -> Array:
    return _smooth(_arr(x), period, 1 / period)


def rsi(close: ArrayLike, period: int = 14) -> Array:
    """Wilder's RSI. A series with no movement at all is 50; only gains is 100."""
    c = _arr(close)
    delta = np.full(c.size, np.nan)
    if c.size > 1:
        delta[1:] = np.diff(c)
    up = wilder(np.where(np.isnan(delta), np.nan, np.maximum(delta, 0)), period)
    down = wilder(np.where(np.isnan(delta), np.nan, np.maximum(-delta, 0)), period)
    total = up + down
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(total > 0, 100 * up / total, 50.0)
    out[np.isnan(total)] = np.nan
    return out


def macd(close: ArrayLike, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[Array, Array, Array]:
    """MACD line, signal line, histogram."""
    if fast >= slow:
        raise ValueError("fast must be shorter than slow")
    line = ema(close, fast) - ema(close, slow)
    sig = ema(line, signal)
    return line, sig, line - sig


def bollinger(close: ArrayLike, period: int = 20, width: float = 2.0) -> tuple[Array, Array, Array]:
    """Lower, middle, upper band."""
    mid, dev = sma(close, period), rolling_std(close, period)
    return mid - width * dev, mid, mid + width * dev


def true_range(high: ArrayLike, low: ArrayLike, close: ArrayLike) -> Array:
    h, lo, c = _arr(high), _arr(low), _arr(close)
    out = h - lo
    if c.size > 1:
        prev = c[:-1]
        out[1:] = np.maximum(out[1:], np.maximum(np.abs(h[1:] - prev), np.abs(lo[1:] - prev)))
    return out


def atr(high: ArrayLike, low: ArrayLike, close: ArrayLike, period: int = 14) -> Array:
    return wilder(true_range(high, low, close), period)


def vwap(high: ArrayLike, low: ArrayLike, close: ArrayLike, volume: ArrayLike, period: int | None = None,
         session: ArrayLike | None = None) -> Array:
    """Volume-weighted average price: rolling over `period` bars, restarting when `session` changes, or cumulative."""
    typical = (_arr(high) + _arr(low) + _arr(close)) / 3
    v = np.nan_to_num(_arr(volume))
    pv, vv = np.cumsum(typical * v), np.cumsum(v)
    base_pv, base_v = np.zeros(v.size), np.zeros(v.size)
    if period is not None:
        _check(period)
        base_pv[period:], base_v[period:] = pv[:-period], vv[:-period]
    elif session is not None:
        s = np.asarray(session)
        starts = np.flatnonzero(np.r_[False, s[1:] != s[:-1]])
        for i in starts:
            base_pv[i:], base_v[i:] = pv[i - 1], vv[i - 1]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(vv - base_v > 0, (pv - base_pv) / (vv - base_v), np.nan)
    if period is not None:
        out[:period - 1] = np.nan
    return out


def obv(close: ArrayLike, volume: ArrayLike) -> Array:
    c, v = _arr(close), np.nan_to_num(_arr(volume))
    if c.size == 0:
        return c
    return np.cumsum(np.r_[0.0, np.sign(np.diff(c))] * v)


def donchian(high: ArrayLike, low: ArrayLike, period: int = 20) -> tuple[Array, Array]:
    """Lowest low and highest high of the *previous* `period` bars, so the current bar can break them."""
    lo, hi = rolling_min(low, period), rolling_max(high, period)
    return np.r_[np.nan, lo[:-1]][:lo.size], np.r_[np.nan, hi[:-1]][:hi.size]


def roc(close: ArrayLike, period: int) -> Array:
    """Percentage change over `period` bars."""
    _check(period)
    c = _arr(close)
    out = np.full(c.size, np.nan)
    if c.size > period:
        out[period:] = (c[period:] / c[:-period] - 1) * 100
    return out
