"""Database rows as JSON for the dashboard. Only what is listed here leaves the server."""

from typing import Any

from ..models import ActivationKey, AlertRule, Order, Payment, Position, Prediction, Token
from ..providers.rpc import LAMPORTS
from ..trading.positions import gain

HIDDEN = {"p_up", "p_down", "scenarios"}


def token(t: Token, advanced: bool = True) -> dict[str, Any]:
    a = t.analysis
    if a and not advanced:
        a = {k: v for k, v in a.items() if k not in HIDDEN}
    sec = t.security
    if sec and not advanced:
        sec = {**sec, "checks": [c for c in sec["checks"] if c["status"] in ("danger", "warn")][:3], "limited": True}
    return {
        "mint": t.mint,
        "symbol": t.symbol,
        "name": t.name,
        "image": t.image,
        "launchpad": t.launchpad,
        "sources": t.sources,
        "market": t.market,
        "score": t.score,
        "analysis": a,
        "security": sec,
        "analysis_at": t.analysis_at,
        "last_seen": t.last_seen,
        "pool_created_at": t.pool_created_at,
    }


def row(t: Token) -> dict[str, Any]:
    m = t.market
    return {
        "mint": t.mint,
        "symbol": t.symbol,
        "name": t.name,
        "image": t.image,
        "launchpad": t.launchpad,
        "score": t.score,
        "risk": (t.security or {}).get("risk"),
        "level": (t.security or {}).get("level"),
        "last_seen": t.last_seen,
        "pool_created_at": t.pool_created_at,
        **{
            k: m.get(k)
            for k in (
                "price",
                "market_cap",
                "liquidity",
                "volume_1h",
                "volume_24h",
                "change_5m",
                "change_1h",
                "change_24h",
                "holders",
                "promoted",
                "dex",
            )
        },
    }


def order(o: Order | None) -> dict[str, Any] | None:
    if o is None:
        return None
    return {
        "id": o.id,
        "side": o.side,
        "mint": o.mint,
        "symbol": o.symbol,
        "origin": o.origin,
        "reason": o.reason,
        "status": o.status,
        "error": o.error,
        "signature": o.signature,
        "sol": None if o.filled_lamports is None else o.filled_lamports / LAMPORTS,
        "fee_sol": None if o.fee_lamports is None else o.fee_lamports / LAMPORTS,
        "tokens_raw": None if o.filled_tokens is None else str(o.filled_tokens),
        "impact_pct": o.price_impact_pct,
        "slot": o.slot,
        "created_at": o.created_at,
        "confirmed_at": o.confirmed_at,
    }


def position(p: Position, own_wallet: bool) -> dict[str, Any]:
    left = float(p.tokens / p.bought_tokens) if p.bought_tokens else 0.0
    return {
        "id": p.id,
        "mint": p.mint,
        "symbol": p.symbol,
        "status": p.status,
        "tokens": float(p.tokens) / 10**p.decimals,
        "tokens_raw": str(p.tokens),
        "left": left,
        "cost_sol": p.cost_lamports / LAMPORTS,
        "proceeds_sol": p.proceeds_lamports / LAMPORTS,
        "value_sol": None if p.value_lamports is None else p.value_lamports / LAMPORTS,
        "value_at": p.value_at,
        "gain_pct": gain(p, p.value_lamports) if p.value_lamports is not None and p.status == "open" else None,
        "result_sol": (p.proceeds_lamports - p.cost_lamports) / LAMPORTS if p.status == "closed" else None,
        "peak_gain_pct": p.peak_gain_pct,
        "exits": p.exits,
        "done_steps": p.done_steps,
        "opened_at": p.opened_at,
        "closed_at": p.closed_at,
        "close_reason": p.close_reason,
        "in_own_wallet": own_wallet,
    }


def prediction(p: Prediction, result: str | None, change: float | None, price: float | None) -> dict[str, Any]:
    return {
        "id": p.id,
        "mint": p.mint,
        "symbol": p.symbol,
        "created_at": p.created_at,
        "due_at": p.due_at,
        "price": p.price,
        "score": p.score,
        "p_up": p.p_up,
        "p_down": p.p_down,
        "confidence": p.confidence,
        "model": p.model,
        "hash": p.hash,
        "result": result,
        "change": change,
        "price_then": price,
    }


def rule(r: AlertRule) -> dict[str, Any]:
    return {k: getattr(r, k) for k in ("id", "mint", "symbol", "metric", "above", "value", "active", "fired_at", "created_at")}


def key(k: ActivationKey) -> dict[str, Any]:
    return {
        c: getattr(k, c)
        for c in (
            "id",
            "hint",
            "plan_code",
            "duration_days",
            "status",
            "source",
            "note",
            "created_at",
            "redeem_by",
            "customer_id",
            "activated_at",
            "expires_at",
            "revoked_at",
            "revoke_reason",
        )
    }


def payment(p: Payment) -> dict[str, Any]:
    return {
        c: getattr(p, c)
        for c in ("id", "customer_id", "provider", "plan_code", "amount_cents", "currency", "promo_code", "status", "created_at", "verified_at")
    }
