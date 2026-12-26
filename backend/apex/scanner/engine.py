"""Scanner scoring. Pure functions: candles in, explained score out.

Each factor reports a strength from 0 to 1. Points are weight x strength, scaled so that all weights add up
to 100, and the score is the sum of the points. Factors without data score nothing and are listed as
unavailable, so a reader can always recompute the score. It measures how unusual an asset is right now; it is
not a forecast.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from ..models import Candle
from ..quant import indicators as ind

DEFAULTS: dict[str, dict[str, float]] = {
    "momentum": {"weight": 18, "threshold": 1.5},
    "volume": {"weight": 20, "threshold": 1.8},
    "breakout": {"weight": 18, "threshold": 20},
    "trend": {"weight": 14, "threshold": 5},
    "volatility": {"weight": 10, "threshold": 1.4},
    "divergence": {"weight": 8, "threshold": 10},
    "liquidity": {"weight": 6, "threshold": 40},
    "market": {"weight": 6, "threshold": 70},
}
LABELS = {"momentum": "Momentum change", "volume": "Unusual volume", "breakout": "Potential breakout", "trend": "Trend change",
          "volatility": "Rising volatility", "divergence": "Price/volume divergence", "liquidity": "Liquidity deterioration",
          "market": "Market-wide move"}
THRESHOLD_HELP = {
    "momentum": "z-score of the 5-day move", "volume": "multiple of the 20-day average", "breakout": "days in the price channel",
    "trend": "bars since the 20/50 EMA cross", "volatility": "multiple of the usual daily range", "divergence": "bars compared",
    "liquidity": "% fall in 5-day volume", "market": "% of assets moving the same way"}
MIN_BARS = 60


@dataclass
class Factor:
    key: str
    label: str
    available: bool
    strength: float = 0.0
    direction: str = "neutral"  # up, down or neutral
    value: float | None = None
    unit: str = ""
    threshold: float | None = None
    text: str = ""
    weight: float = 0.0
    points: float = 0.0


def _ramp(value: float, start: float, full: float) -> float:
    """0 at `start`, 1 at `full`."""
    return float(np.clip((value - start) / (full - start), 0, 1))


def _f(key: str, available: bool, **kw: Any) -> Factor:
    return Factor(key=key, label=LABELS[key], available=available, **kw)


def _side(value: float) -> str:
    return "up" if value > 0 else "down" if value < 0 else "neutral"


def momentum(c: np.ndarray, limit: float) -> Factor:
    five = ind.roc(c, 5)
    past = five[-126:-1]
    past = past[np.isfinite(past)]
    if past.size < 30 or np.std(past) == 0:
        return _f("momentum", False, text="Not enough history")
    z = float((five[-1] - np.mean(past)) / np.std(past))
    rsi = ind.rsi(c)[-1]
    fired = _ramp(abs(z), limit, limit * 2)
    text = (f"5-day move of {five[-1]:+.1f}% is {abs(z):.1f} standard deviations from its usual size; RSI is {rsi:.0f}")
    return _f("momentum", True, strength=fired, direction=_side(z) if fired else "neutral", value=z, unit="σ", threshold=limit, text=text)


def volume(c: np.ndarray, v: np.ndarray | None, limit: float) -> Factor:
    if v is None:
        return _f("volume", False, text="This source has no volume data")
    usual = float(np.mean(v[-21:-1]))
    if usual <= 0:
        return _f("volume", False, text="No usual volume to compare with")
    ratio = float(v[-1] / usual)
    move = float((c[-1] / c[-2] - 1) * 100)
    fired = _ramp(ratio, limit, limit * 2.5)
    return _f("volume", True, strength=fired, direction=_side(move) if fired else "neutral", value=ratio, unit="x", threshold=limit,
              text=f"Volume is {ratio:.1f} times its 20-day average on a {move:+.1f}% day")


def breakout(h: np.ndarray, lo: np.ndarray, c: np.ndarray, days: float) -> Factor:
    n = int(days)
    low, high = ind.donchian(h, lo, n)
    a = ind.atr(h, lo, c)[-1]
    if not np.isfinite(high[-1]) or not np.isfinite(a) or a <= 0:
        return _f("breakout", False, text="Not enough history")
    above, below = (c[-1] - high[-1]) / a, (low[-1] - c[-1]) / a
    if above > 0 or below > 0:
        size, side = (above, "up") if above > below else (below, "down")
        word = "above" if side == "up" else "below"
        level = high[-1] if side == "up" else low[-1]
        return _f("breakout", True, strength=0.6 + 0.4 * _ramp(size, 0, 1), direction=side, value=float(size), unit="ATR", threshold=0,
                  text=f"Closed {word} its {n}-day range ({level:.6g}) by {size:.1f} ATR")
    near = max(above, below)
    side = "up" if above > below else "down"
    fired = 0.4 * _ramp(near, -0.5, 0)
    edge = "high" if side == "up" else "low"
    return _f("breakout", True, strength=fired, direction=side if fired else "neutral", value=float(near), unit="ATR", threshold=0,
              text=f"{abs(near):.1f} ATR away from its {n}-day {edge}")


def trend(h: np.ndarray, lo: np.ndarray, c: np.ndarray, window: float) -> Factor:
    gap = ind.ema(c, 20) - ind.ema(c, 50)
    a = ind.atr(h, lo, c)[-1]
    hist = ind.macd(c)[2]
    if not np.isfinite(gap[-2]) or not np.isfinite(hist[-2]):
        return _f("trend", False, text="Not enough history")
    n = int(window)
    recent = np.sign(gap[-n - 1:])
    crossed = np.flatnonzero(np.diff(recent) != 0)
    if crossed.size and np.isfinite(gap[-n - 1:]).all():
        ago = int(recent.size - 2 - crossed[-1])
        side = _side(gap[-1])
        when = "on the last bar" if ago == 0 else "one bar ago" if ago == 1 else f"{ago} bars ago"
        # In a sideways market the averages touch all the time. Count the cross only if a real trend came before it.
        before = np.abs(gap[-60:-n - 1])
        real = _ramp(float(np.nanmax(before) / a), 0.4, 1.2) if a > 0 and np.isfinite(before).any() else 0.0
        return _f("trend", True, strength=(1 - 0.5 * ago / max(n, 1)) * real, direction=side if real else "neutral", value=float(ago), unit="bars", threshold=window,
                  text=f"20-day EMA crossed {'above' if side == 'up' else 'below'} the 50-day EMA {when}"
                  + ("" if real > 0.3 else ", but there was no clear trend before it"))
    if np.sign(hist[-1]) != np.sign(hist[-2]):
        side = _side(hist[-1])
        return _f("trend", True, strength=0.45, direction=side, value=0.0, unit="bars", threshold=window,
                  text=f"MACD histogram turned {'positive' if side == 'up' else 'negative'} on the last bar")
    return _f("trend", True, value=None, threshold=window, text=f"No EMA cross in the last {n} bars")


def volatility(h: np.ndarray, lo: np.ndarray, c: np.ndarray, limit: float) -> Factor:
    tr = ind.true_range(h, lo, c) / c
    usual = float(np.mean(tr[-65:-5]))
    if usual <= 0:
        return _f("volatility", False, text="No usual range to compare with")
    ratio = float(np.mean(tr[-5:]) / usual)
    return _f("volatility", True, strength=_ramp(ratio, limit, limit * 1.8), value=ratio, unit="x", threshold=limit,
              text=f"Daily range over 5 days is {ratio:.1f} times the 60-day norm")


def divergence(c: np.ndarray, v: np.ndarray | None, window: float) -> Factor:
    if v is None:
        return _f("divergence", False, text="This source has no volume data")
    n = int(window)
    change = float((c[-1] / c[-1 - n] - 1) * 100)
    flow = np.diff(ind.obv(c, v))[-n:]
    total = float(np.sum(v[-n:]))
    if total <= 0:
        return _f("divergence", False, text="No volume in the window")
    net = float(np.sum(flow) / total)
    usual = float(np.std(ind.roc(c, n)[-90:]))
    opposite = change * net < 0 and abs(change) > 0.5 * usual
    fired = _ramp(abs(net), 0.1, 0.5) if opposite else 0.0
    side = "neutral" if not fired else "down" if change > 0 else "up"
    text = (f"Price {change:+.1f}% in {n} bars while net volume flow is {net * 100:+.0f}%"
            + (", which disagrees with the move" if fired else ""))
    return _f("divergence", True, strength=fired, direction=side, value=net * 100, unit="%", threshold=10, text=text)


def liquidity(v: np.ndarray | None, limit: float) -> Factor:
    if v is None:
        return _f("liquidity", False, text="This source has no volume data")
    usual = float(np.mean(v[-35:-5]))
    if usual <= 0:
        return _f("liquidity", False, text="No usual volume to compare with")
    fall = float((1 - np.mean(v[-5:]) / usual) * 100)
    return _f("liquidity", True, strength=_ramp(fall, limit, 80), value=fall, unit="%", threshold=limit,
              text=f"5-day volume is {abs(fall):.0f}% {'below' if fall > 0 else 'above'} the month before; exits may get harder"
              if fall > limit else f"5-day volume is {abs(fall):.0f}% {'below' if fall > 0 else 'above'} the month before")


def market(change: float, breadth: float | None, limit: float) -> Factor:
    """`breadth` is the share of assets of the same kind that rose, in percent."""
    if breadth is None:
        return _f("market", False, text="Too few assets to measure the whole market")
    share = max(breadth, 100 - breadth)
    side = "up" if breadth >= 50 else "down"
    same = _side(change) == side
    fired = _ramp(share, limit, 95) if same else 0.0
    return _f("market", True, strength=fired, direction=side if fired else "neutral", value=share, unit="%", threshold=limit,
              text=f"{share:.0f}% of the scanned market moved {side} with it" if same else f"{share:.0f}% of the market moved the other way")


def score(candles: list[Candle], breadth: float | None = None, config: dict[str, dict[str, float]] | None = None) -> dict[str, Any] | None:
    """Score one asset, or None when there is too little history. Uses closed candles only."""
    bars = [b for b in candles if b.closed]
    if len(bars) < MIN_BARS:
        return None
    cfg = {k: {**v, **(config or {}).get(k, {})} for k, v in DEFAULTS.items()}
    h, lo, c = (np.array([getattr(b, k) for b in bars], float) for k in ("high", "low", "close"))
    raw = [b.volume for b in bars]
    v = None if any(x is None for x in raw[-90:]) or not any(raw[-20:]) else np.array([x or 0 for x in raw], float)
    t = {k: x["threshold"] for k, x in cfg.items()}
    change = float((c[-1] / c[-2] - 1) * 100)
    factors = [momentum(c, t["momentum"]), volume(c, v, t["volume"]), breakout(h, lo, c, t["breakout"]), trend(h, lo, c, t["trend"]),
               volatility(h, lo, c, t["volatility"]), divergence(c, v, t["divergence"]), liquidity(v, t["liquidity"]),
               market(change, breadth, t["market"])]
    total = sum(max(0.0, x["weight"]) for x in cfg.values())
    for f in factors:
        f.weight = round(max(0.0, cfg[f.key]["weight"]) / total * 100, 2) if total else 0.0
        f.points = round(f.weight * f.strength, 1)
        f.strength = round(f.strength, 4)
    push = sum(f.points * (1 if f.direction == "up" else -1 if f.direction == "down" else 0) for f in factors)
    points = round(sum(f.points for f in factors), 1)
    side = "up" if push > max(3.0, points * 0.2) else "down" if push < -max(3.0, points * 0.2) else "mixed"
    return {"score": points, "max_score": round(sum(f.weight for f in factors if f.available), 1), "direction": side,
            "price": float(c[-1]), "change_1d": change, "bar_ts": bars[-1].ts,
            "factors": [asdict(f) for f in sorted(factors, key=lambda f: -f.points)]}
