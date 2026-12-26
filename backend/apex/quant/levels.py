"""Support and resistance estimates, and market regime."""

from typing import Any

import numpy as np
from numpy.typing import ArrayLike

from .indicators import atr, ema


def swing_points(high: ArrayLike, low: ArrayLike, span: int = 3) -> tuple[list[int], list[int]]:
    """Bars that are the extreme of the `span` bars on both sides. The last `span` bars cannot be confirmed yet."""
    h, lo = np.asarray(high, float), np.asarray(low, float)
    highs, lows = [], []
    for i in range(span, h.size - span):
        if h[i] == h[i - span:i + span + 1].max() and h[i] > h[i - 1]:
            highs.append(i)
        if lo[i] == lo[i - span:i + span + 1].min() and lo[i] < lo[i - 1]:
            lows.append(i)
    return highs, lows


def support_resistance(high: ArrayLike, low: ArrayLike, close: ArrayLike, limit: int = 3) -> dict[str, Any]:
    """Group swing points that lie within half an ATR of each other; more touches make a stronger level."""
    h, lo, c = (np.asarray(x, float) for x in (high, low, close))
    if c.size < 20:
        return {"support": [], "resistance": []}
    tolerance = float(np.nan_to_num(atr(h, lo, c)[-1], nan=c[-1] * 0.01)) * 0.5 or c[-1] * 0.005
    highs, lows = swing_points(h, lo)
    points = sorted([(h[i], i) for i in highs] + [(lo[i], i) for i in lows])
    groups: list[list[tuple[float, int]]] = []
    for point in points:
        if groups and point[0] - np.mean([p for p, _ in groups[-1]]) <= tolerance:
            groups[-1].append(point)
        else:
            groups.append([point])
    price = c[-1]
    levels = [{"price": float(np.mean([p for p, _ in g])), "touches": len(g), "last_touch": int(max(i for _, i in g)),
               "distance_pct": float((np.mean([p for p, _ in g]) / price - 1) * 100)} for g in groups]
    strong = [x for x in levels if x["touches"] >= 2] or levels
    below = sorted((x for x in strong if x["price"] < price), key=lambda x: -x["price"])[:limit]
    above = sorted((x for x in strong if x["price"] > price), key=lambda x: x["price"])[:limit]
    return {"support": below, "resistance": above}


def regime(high: ArrayLike, low: ArrayLike, close: ArrayLike) -> dict[str, str]:
    """Label the current market: trend from the 20/50 EMA gap in ATRs, volatility against its own year."""
    h, lo, c = (np.asarray(x, float) for x in (high, low, close))
    if c.size < 60:
        return {"trend": "unknown", "volatility": "unknown", "label": "unknown"}
    a = atr(h, lo, c)
    gap = (ema(c, 20)[-1] - ema(c, 50)[-1]) / a[-1] if a[-1] > 0 else 0.0
    trend = "up" if gap > 0.5 else "down" if gap < -0.5 else "sideways"
    ratio = (a / c)[~np.isnan(a)][-250:]
    rank = float(np.mean(ratio <= ratio[-1]))
    vol = "high" if rank > 0.75 else "low" if rank < 0.25 else "normal"
    return {"trend": trend, "volatility": vol, "label": f"{trend} trend, {vol} volatility"}
