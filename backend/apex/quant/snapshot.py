"""All measurements of one asset in a single call, used by the asset page, analyst and lab."""

import math
from typing import Any

import numpy as np

from ..models import Candle
from . import indicators as ind
from . import levels, risk


def _last(values: np.ndarray) -> float | None:
    return float(values[-1]) if values.size and math.isfinite(values[-1]) else None


def snapshot(candles: list[Candle], kind: str, interval: str) -> dict[str, Any]:
    """Uses closed candles only, so results do not change while a candle is forming."""
    bars = [c for c in candles if c.closed]
    if len(bars) < 2:
        return {"bars": len(bars)}
    h, lo, c = (np.array([getattr(b, k) for b in bars], float) for k in ("high", "low", "close"))
    v = np.array([b.volume if b.volume is not None else np.nan for b in bars], float)
    has_volume = bool(np.isfinite(v).sum() > len(bars) * 0.8 and np.nansum(v) > 0)
    v0 = np.nan_to_num(v)
    per_year = risk.periods_per_year(kind, interval)
    line, signal, hist = ind.macd(c)
    lower, middle, upper = ind.bollinger(c)
    atr = _last(ind.atr(h, lo, c))
    dd = risk.max_drawdown(c)
    price = float(c[-1])
    band = (upper[-1] - lower[-1]) if math.isfinite(upper[-1]) else None
    volume_avg = _last(ind.sma(v0, 20)) if has_volume else None

    def change(n: int) -> float | None:
        return float((c[-1] / c[-1 - n] - 1) * 100) if c.size > n else None

    return {
        "bars": len(bars), "interval": interval, "price": price, "bar_ts": bars[-1].ts,
        "sma20": _last(ind.sma(c, 20)), "sma50": _last(ind.sma(c, 50)), "sma200": _last(ind.sma(c, 200)),
        "ema20": _last(ind.ema(c, 20)), "ema50": _last(ind.ema(c, 50)),
        "rsi14": _last(ind.rsi(c)), "macd": _last(line), "macd_signal": _last(signal), "macd_hist": _last(hist),
        "bb_lower": _last(lower), "bb_middle": _last(middle), "bb_upper": _last(upper),
        "bb_position": float((price - lower[-1]) / band) if band else None,
        "atr14": atr, "atr_pct": atr / price * 100 if atr else None,
        "vwap20": _last(ind.vwap(h, lo, c, v0, period=20)) if has_volume else None,
        "volume": float(v0[-1]) if has_volume else None, "volume_avg20": volume_avg,
        "volume_ratio": float(v0[-1] / volume_avg) if volume_avg else None,
        "volatility": risk.volatility(c, per_year, window=30),
        "sharpe": risk.sharpe(risk.returns(c[-per_year - 1:]), per_year),
        "sortino": risk.sortino(risk.returns(c[-per_year - 1:]), per_year),
        "max_drawdown": dd["pct"] if dd else None, "drawdown": dd["current_pct"] if dd else None,
        "high": float(h[-per_year:].max()), "low": float(lo[-per_year:].min()),
        "change_1": change(1), "change_7": change(7), "change_30": change(30), "change_90": change(90),
        "change_365": change(365 if per_year >= 365 else 252),
        "levels": levels.support_resistance(h[-250:], lo[-250:], c[-250:]), "regime": levels.regime(h, lo, c),
    }
