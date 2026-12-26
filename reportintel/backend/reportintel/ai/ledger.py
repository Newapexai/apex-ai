"""Permanent record of predictions. Rows cannot be changed (database trigger) and each contains the hash of the one before."""

import json
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..clock import now
from ..crypt import sha256
from ..models import ModelVersion, Outcome, Prediction, Token
from .model import HORIZON_MIN, MIN_ROWS, Probabilities, outcome, walk_forward

GRACE_MIN = 20  # a price that is later than this does not count as the price at the horizon


def _digest(p: Prediction) -> str:
    return sha256(
        json.dumps(
            [
                p.prev_hash,
                p.mint,
                p.created_at.isoformat(),
                p.horizon_min,
                p.price,
                p.score,
                p.p_up,
                p.p_down,
                p.volatility,
                p.confidence,
                p.model,
                p.features,
            ],
            sort_keys=True,
        )
    )


async def add(
    s: AsyncSession,
    mint: str,
    symbol: str,
    price: float,
    liquidity: float | None,
    score: float,
    prob: Probabilities,
    volatility: float,
    confidence: float,
    features: dict[str, Any],
) -> Prediction | None:
    """At most one open prediction per token, so that results do not overlap and count twice."""
    await s.execute(text("SELECT pg_advisory_xact_lock(7201)"))
    t = now()
    if await s.scalar(select(Prediction.id).where(Prediction.mint == mint, Prediction.due_at > t).limit(1)):
        return None
    prev = await s.scalar(select(Prediction.hash).order_by(Prediction.id.desc()).limit(1)) or "0" * 64
    p = Prediction(
        mint=mint,
        symbol=symbol,
        created_at=t,
        horizon_min=HORIZON_MIN,
        due_at=t + timedelta(minutes=HORIZON_MIN),
        price=price,
        liquidity=liquidity,
        score=score,
        p_up=prob.up,
        p_down=prob.down,
        volatility=volatility,
        confidence=confidence,
        model=prob.model,
        features=features,
        prev_hash=prev,
        hash="",
    )
    p.hash = _digest(p)
    s.add(p)
    await s.flush()
    return p


async def due(s: AsyncSession, limit: int = 200) -> list[Prediction]:
    return list(
        (
            await s.execute(
                select(Prediction)
                .outerjoin(Outcome)
                .where(Prediction.due_at <= now(), Outcome.prediction_id.is_(None))
                .order_by(Prediction.due_at)
                .limit(limit)
            )
        ).scalars()
    )


async def resolve(s: AsyncSession, p: Prediction, price: float | None, liquidity: float | None, answered: bool) -> str | None:
    """answered: the providers worked. Without an answer we wait, and after the grace time the result is 'unknown', never a guess."""
    late = now() > p.due_at + timedelta(minutes=GRACE_MIN)
    if late:
        result, price, change = "unknown", None, None
    elif not answered:
        return None
    elif price is None or (liquidity is not None and liquidity < 500):
        result, change = "gone", None
    else:
        change = price / p.price - 1
        result = outcome(change)
    s.add(Outcome(prediction_id=p.id, price=price, change=change, result=result))
    return result


async def verify_chain(s: AsyncSession) -> int | None:
    """Returns the id of the first row that does not fit, or None."""
    prev = "0" * 64
    async for p in await s.stream_scalars(select(Prediction).order_by(Prediction.id).execution_options(yield_per=500)):
        if p.prev_hash != prev or _digest(p) != p.hash:
            return p.id
        prev = p.hash
    return None


@dataclass
class Track:
    resolved: int
    buckets: list[dict[str, Any]]
    up_share: float | None
    brier_up: float | None


async def track_record(s: AsyncSession, days: int = 30) -> Track:
    rows = (
        await s.execute(
            select(Prediction.score, Prediction.p_up, Outcome.result, Outcome.change)
            .join(Outcome)
            .where(Outcome.result != "unknown", Prediction.created_at > now() - timedelta(days=days))
        )
    ).all()
    buckets = []
    for lo in (0, 50, 60, 70, 80, 90):
        hi = {0: 50, 90: 101}.get(lo, lo + 10)
        b = [r for r in rows if lo <= r.score < hi]
        changes = sorted(r.change if r.change is not None else -1.0 for r in b)
        buckets.append(
            {
                "from": lo,
                "to": min(hi, 100),
                "count": len(b),
                "up": sum(r.result == "up" for r in b),
                "down": sum(r.result in ("down", "gone") for r in b),
                "median_change": changes[len(changes) // 2] if b else None,
            }
        )
    n = len(rows)
    return Track(
        n, buckets, sum(r.result == "up" for r in rows) / n if n else None, sum((r.p_up - (r.result == "up")) ** 2 for r in rows) / n if n else None
    )


def hit_rate(track: Track, score: float) -> float | None:
    """Share of 'up' in the same score range, only when there are enough cases to mean something."""
    b = next(b for b in track.buckets if b["from"] <= score <= b["to"])
    return b["up"] / b["count"] if b["count"] >= 50 else None


async def active_model(s: AsyncSession) -> ModelVersion | None:
    return (await s.execute(select(ModelVersion).where(ModelVersion.active).order_by(ModelVersion.created_at.desc()).limit(1))).scalar_one_or_none()


async def train(s: AsyncSession) -> dict[str, Any]:
    rows = (
        await s.execute(
            select(Prediction, Outcome.result).join(Outcome).where(Outcome.result != "unknown").order_by(Prediction.created_at.desc()).limit(50_000)
        )
    ).all()
    data = [{"ts": p.created_at.timestamp(), "features": p.features, "result": r, "p_up": p.p_up, "p_down": p.p_down} for p, r in reversed(rows)]
    params, report = walk_forward(data)
    if len(data) >= MIN_ROWS:
        for m in (await s.execute(select(ModelVersion).where(ModelVersion.active))).scalars() if params else []:
            m.active = False
        s.add(ModelVersion(name=f"logistic-{now():%Y%m%d%H%M%S}", active=params is not None, params=params or {}, metrics=report))
    return report


async def counts(s: AsyncSession) -> dict[str, int]:
    return {
        "tokens": await s.scalar(select(func.count()).select_from(Token)) or 0,
        "predictions": await s.scalar(select(func.count()).select_from(Prediction)) or 0,
        "resolved": await s.scalar(select(func.count()).select_from(Outcome)) or 0,
    }
