"""Strategy definitions: validated data, not code. Conditions become boolean arrays."""

from typing import Annotated, Any, Literal

import numpy as np
from pydantic import BaseModel, Field, model_validator

from ..quant import indicators as ind

Bars = dict[str, np.ndarray]
P = tuple[str, int, int, int]  # name, default, min, max
PERIOD: P = ("period", 20, 2, 400)

# name: (label, parameters, outputs, function)
INDICATORS: dict[str, dict[str, Any]] = {
    "sma": {"label": "SMA", "params": [PERIOD], "outputs": ["value"], "fn": lambda b, p: {"value": ind.sma(b["close"], p["period"])}},
    "ema": {"label": "EMA", "params": [PERIOD], "outputs": ["value"], "fn": lambda b, p: {"value": ind.ema(b["close"], p["period"])}},
    "rsi": {"label": "RSI", "params": [("period", 14, 2, 100)], "outputs": ["value"], "fn": lambda b, p: {"value": ind.rsi(b["close"], p["period"])}},
    "macd": {"label": "MACD", "params": [("fast", 12, 2, 100), ("slow", 26, 3, 200), ("signal", 9, 2, 100)], "outputs": ["line", "signal", "histogram"],
             "fn": lambda b, p: dict(zip(("line", "signal", "histogram"), ind.macd(b["close"], p["fast"], p["slow"], p["signal"]), strict=True))},
    "bollinger": {"label": "Bollinger Bands", "params": [PERIOD, ("width", 2, 1, 5)], "outputs": ["lower", "middle", "upper"],
                  "fn": lambda b, p: dict(zip(("lower", "middle", "upper"), ind.bollinger(b["close"], p["period"], p["width"]), strict=True))},
    "atr": {"label": "ATR", "params": [("period", 14, 2, 100)], "outputs": ["value"],
            "fn": lambda b, p: {"value": ind.atr(b["high"], b["low"], b["close"], p["period"])}},
    "vwap": {"label": "Rolling VWAP", "params": [PERIOD], "outputs": ["value"],
             "fn": lambda b, p: {"value": ind.vwap(b["high"], b["low"], b["close"], b["volume"], period=p["period"])}},
    "volume": {"label": "Volume", "params": [], "outputs": ["value"], "fn": lambda b, p: {"value": b["volume"]}},
    "volume_sma": {"label": "Volume average", "params": [PERIOD], "outputs": ["value"], "fn": lambda b, p: {"value": ind.sma(b["volume"], p["period"])}},
    "channel": {"label": "Price channel (earlier bars)", "params": [PERIOD], "outputs": ["high", "low"],
                "fn": lambda b, p: dict(zip(("low", "high"), ind.donchian(b["high"], b["low"], p["period"]), strict=True))},
    "roc": {"label": "Rate of change %", "params": [("period", 10, 1, 400)], "outputs": ["value"],
            "fn": lambda b, p: {"value": ind.roc(b["close"], p["period"])}},
}


class Price(BaseModel):
    kind: Literal["price"]
    field: Literal["open", "high", "low", "close"] = "close"


class Value(BaseModel):
    kind: Literal["value"]
    value: float = Field(allow_inf_nan=False)


class Indicator(BaseModel):
    kind: Literal["indicator"]
    name: Literal["sma", "ema", "rsi", "macd", "bollinger", "atr", "vwap", "volume", "volume_sma", "channel", "roc"]
    params: dict[str, int] = {}
    output: str = ""
    multiplier: float = Field(1.0, ge=-100, le=100)

    @model_validator(mode="after")
    def _check(self):
        spec = INDICATORS[self.name]
        allowed = {p[0]: p for p in spec["params"]}
        if unknown := set(self.params) - set(allowed):
            raise ValueError(f"{spec['label']} has no setting '{sorted(unknown)[0]}'")
        full = {}
        for name, default, low, high in spec["params"]:
            value = self.params.get(name, default)
            if not low <= value <= high:
                raise ValueError(f"{spec['label']} {name} must be between {low} and {high}")
            full[name] = value
        if self.name == "macd" and full["fast"] >= full["slow"]:
            raise ValueError("MACD fast must be shorter than slow")
        self.params = full
        self.output = self.output or spec["outputs"][0]
        if self.output not in spec["outputs"]:
            raise ValueError(f"{spec['label']} has no output '{self.output}'")
        return self

    @property
    def warmup(self) -> int:
        # Exponential averages need several periods before the starting value stops mattering.
        longest = max(self.params.values(), default=0)
        return longest * (4 if self.name in ("ema", "rsi", "macd", "atr") else 1) + 2


Operand = Annotated[Price | Value | Indicator, Field(discriminator="kind")]


class Condition(BaseModel):
    left: Operand
    op: Literal["above", "below", "crosses_above", "crosses_below"]
    right: Operand


class Rules(BaseModel):
    match: Literal["all", "any"] = "all"
    conditions: list[Condition] = Field(max_length=8)


class Strategy(BaseModel):
    name: str = Field("Custom strategy", min_length=1, max_length=80)
    entry: Rules
    exit: Rules = Rules(match="any", conditions=[])
    stop_loss_pct: float | None = Field(None, gt=0, lt=100)
    take_profit_pct: float | None = Field(None, gt=0, le=10000)
    trailing_stop_pct: float | None = Field(None, gt=0, lt=100)
    max_bars: int | None = Field(None, ge=1, le=5000)

    @model_validator(mode="after")
    def _complete(self):
        if not self.entry.conditions:
            raise ValueError("Add at least one entry condition")
        if not (self.exit.conditions or self.stop_loss_pct or self.take_profit_pct or self.trailing_stop_pct or self.max_bars):
            raise ValueError("Add a way to exit: a condition, stop, target or time limit")
        return self

    @property
    def warmup(self) -> int:
        operands = [x for r in (self.entry, self.exit) for c in r.conditions for x in (c.left, c.right)]
        return max((x.warmup for x in operands if isinstance(x, Indicator)), default=2)

    @property
    def needs_volume(self) -> bool:
        return any(isinstance(x, Indicator) and x.name in ("vwap", "volume", "volume_sma")
                   for r in (self.entry, self.exit) for c in r.conditions for x in (c.left, c.right))


def _values(operand: Any, bars: Bars, cache: dict[str, np.ndarray]) -> np.ndarray:
    if isinstance(operand, Value):
        return np.full(bars["close"].size, operand.value)
    if isinstance(operand, Price):
        return bars[operand.field]
    key = operand.model_dump_json(exclude={"multiplier"})
    if key not in cache:
        cache[key] = INDICATORS[operand.name]["fn"](bars, operand.params)[operand.output]
    return cache[key] * operand.multiplier


def signals(rules: Rules, bars: Bars) -> np.ndarray:
    """True where the rules hold at the close of a bar. Unknown (warm-up) counts as false."""
    n = bars["close"].size
    if not rules.conditions:
        return np.zeros(n, bool)
    cache: dict[str, np.ndarray] = {}
    out = []
    for c in rules.conditions:
        a, b = _values(c.left, bars, cache), _values(c.right, bars, cache)
        with np.errstate(invalid="ignore"):
            above, below = a > b, a < b
            known = np.isfinite(a) & np.isfinite(b)
        if c.op in ("above", "below"):
            out.append((above if c.op == "above" else below) & known)
            continue
        now_, before = (above, ~above) if c.op == "crosses_above" else (below, ~below)
        hit = np.zeros(n, bool)
        hit[1:] = now_[1:] & before[:-1] & known[1:] & known[:-1]
        out.append(hit)
    return np.logical_and.reduce(out) if rules.match == "all" else np.logical_or.reduce(out)


def _i(name: str, output: str = "", multiplier: float = 1.0, **params: int) -> dict[str, Any]:
    return {"kind": "indicator", "name": name, "params": params, "output": output, "multiplier": multiplier}


def _c(left: Any, op: str, right: Any) -> dict[str, Any]:
    def operand(x: Any) -> dict[str, Any]:
        return x if isinstance(x, dict) else {"kind": "price", "field": x} if isinstance(x, str) else {"kind": "value", "value": x}
    return {"left": operand(left), "op": op, "right": operand(right)}


PRESETS: list[dict[str, Any]] = [
    {"key": "ema_cross", "description": "Follow trends: buy when the 20-day average crosses above the 50-day average, sell when it crosses back.",
     "strategy": {"name": "EMA trend cross", "entry": {"match": "all", "conditions": [_c(_i("ema", period=20), "crosses_above", _i("ema", period=50))]},
                  "exit": {"match": "any", "conditions": [_c(_i("ema", period=20), "crosses_below", _i("ema", period=50))]}}},
    {"key": "rsi_dip", "description": "Buy dips in an uptrend: RSI below 35 while price is above its 200-day average.",
     "strategy": {"name": "RSI dip in uptrend", "entry": {"match": "all", "conditions": [
         _c(_i("rsi", period=14), "below", 35), _c("close", "above", _i("sma", period=200))]},
                  "exit": {"match": "any", "conditions": [_c(_i("rsi", period=14), "above", 60)]}, "stop_loss_pct": 8, "max_bars": 30}},
    {"key": "breakout", "description": "Buy a new 20-day high on strong volume, protect it with a trailing stop.",
     "strategy": {"name": "Channel breakout", "entry": {"match": "all", "conditions": [
         _c("close", "above", _i("channel", "high", period=20)), _c(_i("volume"), "above", _i("volume_sma", multiplier=1.5, period=20))]},
                  "exit": {"match": "any", "conditions": [_c("close", "below", _i("channel", "low", period=10))]}, "trailing_stop_pct": 12}},
    {"key": "bollinger", "description": "Mean reversion: buy a close below the lower band, sell at the middle band.",
     "strategy": {"name": "Bollinger reversion", "entry": {"match": "all", "conditions": [_c("close", "crosses_below", _i("bollinger", "lower", period=20))]},
                  "exit": {"match": "any", "conditions": [_c("close", "above", _i("bollinger", "middle", period=20))]}, "stop_loss_pct": 10}},
    {"key": "macd", "description": "Momentum: buy when MACD crosses above its signal line, sell on the opposite cross.",
     "strategy": {"name": "MACD momentum", "entry": {"match": "all", "conditions": [_c(_i("macd", "line"), "crosses_above", _i("macd", "signal"))]},
                  "exit": {"match": "any", "conditions": [_c(_i("macd", "line"), "crosses_below", _i("macd", "signal"))]}}},
]


def catalogue() -> dict[str, Any]:
    return {"indicators": [{"name": k, "label": v["label"], "outputs": v["outputs"],
                            "params": [dict(zip(("name", "default", "min", "max"), p, strict=True)) for p in v["params"]]}
                           for k, v in INDICATORS.items()], "presets": PRESETS}
