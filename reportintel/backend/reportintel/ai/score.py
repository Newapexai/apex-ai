"""The AI score from 0 to 100: a weighted sum of parts that are all shown to the customer. Parts without data are left out, the
remaining weights are scaled up, and the confidence falls."""

from dataclasses import dataclass
from math import exp

from ..market.safety import Safety
from ..providers.models import TokenMarket

WEIGHTS = {"momentum": 0.20, "volume": 0.20, "buyers": 0.15, "liquidity": 0.15, "holders": 0.10, "sentiment": 0.05, "history": 0.05, "safety": 0.10}
LABELS = {
    "momentum": "Momentum",
    "volume": "Volume",
    "buyers": "Buyers",
    "liquidity": "Liquidity",
    "holders": "Holder growth",
    "sentiment": "Market sentiment",
    "history": "Track record of similar scores",
    "safety": "Security",
}


@dataclass(frozen=True)
class Score:
    value: float
    parts: dict[str, float | None]
    confidence: float  # 0 to 1: how much of the input was there and how old the token is
    capped_by: str | None


def _s(x: float, middle: float, width: float) -> float:
    return 100 / (1 + exp(-(x - middle) / width))


def _mean(xs: list[float | None]) -> float | None:
    have = [x for x in xs if x is not None]
    return sum(have) / len(have) if have else None


def score(m: TokenMarket, f: dict[str, float | None], safety: Safety | None, hit_rate: float | None) -> Score:
    def part(name: str, middle: float, width: float) -> float | None:
        v = f.get(name)
        return None if v is None else _s(v, middle, width)

    momentum = _mean([part("mom_5m", 0.0, 0.05), part("mom_1h", 0.05, 0.12), part("mom_6h", 0.1, 0.35)])
    if momentum is not None and (f.get("mom_1h") or 0) > 1.1:
        momentum *= 0.6  # tripled within an hour: late, not strong
    parts = {
        "momentum": momentum,
        "volume": _mean([part("accel_5m", 0.1, 0.5), part("accel_1h", 0.2, 0.5), part("turnover", 0.7, 0.4)]),
        "buyers": _mean([part("buy_share", 0.52, 0.06), part("buy_share_5m", 0.52, 0.09), part("organic", 0.25, 0.12)]),
        "liquidity": _mean([part("liquidity", 10.8, 0.8), part("liq_ratio", 0.08, 0.05)]),
        "holders": _mean([part("holder_growth", 0.02, 0.04), part("holders", 6.5, 0.9)]),
        "sentiment": part("breadth", 0.5, 0.12),
        "history": None if hit_rate is None else _s(hit_rate, 0.33, 0.08),
        "safety": None if safety is None else 100.0 - safety.risk,
    }
    have = {k: v for k, v in parts.items() if v is not None}
    covered = sum(WEIGHTS[k] for k in have)
    value = sum(WEIGHTS[k] * v for k, v in have.items()) / covered if covered else 0.0
    cap, why = 100.0, None
    for limit, reason, hit in (
        (30.0, "a critical security finding", bool(safety and safety.blockers)),
        (45.0, "extreme risk", bool(safety and safety.risk >= 75)),
        (65.0, "missing security report", safety is None),
        (70.0, "too little data", covered < 0.6),
    ):
        if hit and limit < cap:
            cap, why = limit, reason
    age = m.age_minutes
    confidence = covered * (0.6 if age is None else min(1.0, 0.5 + age / 2880)) * (1 - 0.05 * (safety.unknown if safety else 6))
    return Score(
        round(min(value, cap), 1),
        {k: None if v is None else round(v, 1) for k, v in parts.items()},
        round(max(0.05, confidence), 2),
        why if value > cap else None,
    )
