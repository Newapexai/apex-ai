"""Administration. Needs a listed Telegram account and a second factor. Nothing here can reach a customer's funds or keys."""

import uuid
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Body
from pydantic import BaseModel, Field
from sqlalchemy import String, case, cast, func, or_, select

from .. import audit, identity
from ..ai import ledger
from ..cache import redis
from ..clock import now
from ..config import settings
from ..core import subscription_view
from ..db import session
from ..errors import AppError, NotAllowed, NotFound
from ..licensing import payments, service
from ..licensing.plans import FEATURES
from ..market.service import valid_mint
from ..models import (
    ActivationKey,
    Audit,
    Customer,
    ErrorLog,
    Flag,
    ModelVersion,
    Notification,
    Order,
    Payment,
    Plan,
    Position,
    PromoCode,
    Subscription,
)
from ..providers.http import health
from . import views
from .deps import Admin, CoreDep, Me

router = APIRouter(prefix="/api/admin")


@router.post("/totp/setup")
async def totp_setup(me: Me) -> dict[str, str]:
    if me.customer.telegram_id not in settings().admin_ids:
        raise NotAllowed("Not available.")
    async with session() as s:
        return {"uri": identity.totp_setup(await s.get_one(Customer, me.id, with_for_update=True))}


@router.get("/totp")
async def totp_state(me: Me) -> dict[str, bool]:
    if me.customer.telegram_id not in settings().admin_ids:
        raise NotAllowed("Not available.")
    return {"set_up": bool(me.customer.totp_secret), "verified": me.web.admin_verified}


@router.post("/totp/verify")
async def totp_verify(me: Me, code: Annotated[str, Body(embed=True, pattern=r"^\d{6}$")]) -> dict[str, bool]:
    if me.customer.telegram_id not in settings().admin_ids:
        raise NotAllowed("Not available.")
    async with session() as s:
        await identity.totp_verify(s, me.customer, await s.merge(me.web), code)
    return {"ok": True}


@router.get("/overview")
async def overview(me: Admin, core: CoreDep) -> dict[str, Any]:
    t = now()
    async with session() as s:

        async def count(model: Any, *where: Any) -> int:
            return await s.scalar(select(func.count()).select_from(model).where(*where)) or 0

        live = (Subscription.status == "active", Subscription.expires_at > t)
        # Income per month: only subscriptions that were paid for, not promotional keys.
        mrr = (
            await s.execute(
                select(Plan.currency, func.sum(Payment.amount_cents * 30.0 / Payment.period_days))
                .join(ActivationKey, ActivationKey.id == Subscription.key_id)
                .join(Payment, Payment.id == ActivationKey.payment_id)
                .join(Plan, Plan.code == Subscription.plan_code)
                .select_from(Subscription)
                .where(*live, Payment.status == "paid")
                .group_by(Plan.currency)
            )
        ).all()
        out = {
            "customers": await count(Customer),
            "active_subscriptions": await count(Subscription, *live),
            "expired_subscriptions": await count(Subscription, Subscription.expires_at <= t),
            "active_keys": await count(ActivationKey, ActivationKey.status == "active"),
            "unused_keys": await count(ActivationKey, ActivationKey.status == "unused"),
            "mrr": [{"currency": c, "cents": round(float(x or 0))} for c, x in mrr],
            "by_plan": [
                {"plan": p, "count": n}
                for p, n in (await s.execute(select(Subscription.plan_code, func.count()).where(*live).group_by(Subscription.plan_code))).all()
            ],
            "trades": await count(Order, Order.status == "confirmed"),
            "trades_24h": await count(Order, Order.status == "confirmed", Order.created_at > t - timedelta(days=1)),
            "failed_24h": await count(Order, Order.status.in_(("failed", "expired")), Order.created_at > t - timedelta(days=1)),
            "open_orders": await count(Order, Order.status.in_(("created", "signed", "submitted"))),
            "open_positions": await count(Position, Position.status == "open"),
            "messages_waiting": await count(Notification, Notification.sent_at.is_(None), Notification.failed.is_(False)),
            "errors_24h": await count(ErrorLog, ErrorLog.ts > t - timedelta(days=1)),
            "ledger": await ledger.counts(s),
        }
        halt = await s.get(Flag, "trading_halt")
    started = await redis().get("started")
    jobs = {k: int(v) for k, v in (await redis().hgetall("jobs")).items()}
    return {
        **out,
        "halt": bool(halt and halt.value.get("on")),
        "uptime_s": int(t.timestamp()) - int(started) if started else None,
        "providers": await health(),
        "jobs": jobs,
        "scan": await redis().hgetall("scan"),
        "services": {
            "worker": bool(await redis().exists("beat:worker")),
            "bot": bool(await redis().exists("beat:bot")),
            "signer": await core.signer.healthy(),
        },
        "payments_configured": payments.configured(),
    }


@router.get("/customers")
async def customers(me: Admin, q: str = "", page: int = 0) -> list[dict[str, Any]]:
    async with session() as s:
        query = select(Customer).order_by(Customer.created_at.desc()).offset(max(page, 0) * 50).limit(50)
        if q:
            like = "%" + q.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"
            query = query.where(
                or_(
                    Customer.username.ilike(like),
                    Customer.display_name.ilike(like),
                    cast(Customer.telegram_id, String).like(like),
                    cast(Customer.id, String).like(like),
                )
            )
        return [
            {
                "id": c.id,
                "telegram_id": c.telegram_id,
                "username": c.username,
                "name": c.display_name,
                "suspended": c.suspended,
                "created_at": c.created_at,
                "subscription": await subscription_view(s, c.id),
            }
            for c in (await s.execute(query)).scalars().all()
        ]


@router.post("/customers/{customer_id}/suspend")
async def suspend(me: Admin, customer_id: uuid.UUID, on: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
    async with session() as s:
        c = await s.get(Customer, customer_id)
        if c is None or c.telegram_id in settings().admin_ids:
            raise NotFound("This customer does not exist or is an administrator.")
        c.suspended = on
        if on:
            await identity.logout_everywhere(s, c.id)
        audit.record(s, f"admin:{me.id}", "customer.suspended" if on else "customer.restored", customer_id)
    return {"suspended": on}


class NewKeys(BaseModel):
    plan: str
    days: int = Field(30, ge=1, le=3660)
    count: int = Field(1, ge=1, le=200)
    note: str | None = Field(None, max_length=200)
    promo: bool = False
    redeem_by: datetime | None = None


@router.post("/keys")
async def new_keys(me: Admin, b: NewKeys) -> dict[str, Any]:
    """The only moment at which the keys are readable."""
    async with session() as s:
        plan = await s.get(Plan, b.plan)
        if plan is None:
            raise NotFound("This plan does not exist.")
        codes = [
            (
                await service.generate(
                    s, plan, b.days, f"admin:{me.id}", source="promo" if b.promo else "manual", note=b.note, redeem_by=b.redeem_by, created_by=me.id
                )
            )[1]
            for _ in range(b.count)
        ]
    return {"codes": codes}


@router.get("/keys")
async def keys(me: Admin, status: str = "", hint: str = "", page: int = 0) -> list[dict[str, Any]]:
    async with session() as s:
        q = select(ActivationKey).order_by(ActivationKey.created_at.desc()).offset(max(page, 0) * 100).limit(100)
        q = q.where(ActivationKey.status == status) if status else q
        q = q.where(ActivationKey.hint == hint.strip().upper()[-5:]) if hint else q
        return [views.key(k) for k in (await s.execute(q)).scalars()]


@router.post("/keys/{key_id}/revoke")
async def revoke(me: Admin, key_id: uuid.UUID, reason: Annotated[str, Body(embed=True, min_length=3, max_length=200)]) -> dict[str, Any]:
    async with session() as s:
        return views.key(await service.revoke(s, key_id, f"admin:{me.id}", reason))


@router.get("/plans")
async def plans(me: Admin) -> dict[str, Any]:
    async with session() as s:
        rows = (await s.execute(select(Plan).order_by(Plan.rank))).scalars().all()
    return {
        "features": FEATURES,
        "plans": [
            {c: getattr(p, c) for c in ("code", "name", "price_cents", "currency", "period_days", "features", "limits", "active", "rank")}
            for p in rows
        ],
    }


class PlanEdit(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    price_cents: int = Field(ge=50, le=1_000_000)
    period_days: int = Field(ge=1, le=366)
    features: list[str]
    limits: dict[str, Annotated[int, Field(ge=0, le=100_000)]]
    active: bool


@router.put("/plans/{code}")
async def edit_plan(me: Admin, code: str, b: PlanEdit) -> dict[str, bool]:
    if unknown := set(b.features) - set(FEATURES):
        raise AppError(f"Unknown features: {', '.join(sorted(unknown))}")
    async with session() as s:
        p = await s.get(Plan, code, with_for_update=True)
        if p is None:
            raise NotFound("This plan does not exist.")
        before = {"price_cents": p.price_cents, "features": p.features, "limits": p.limits, "active": p.active}
        for k, v in b.model_dump().items():
            setattr(p, k, v)
        audit.record(s, f"admin:{me.id}", "plan.changed", None, plan=code, before=before, after=b.model_dump())
    return {"ok": True}


class Promo(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{3,32}$")
    percent_off: int = Field(ge=1, le=90)
    plan_code: str | None = None
    max_uses: int = Field(ge=1, le=100_000)
    expires_at: datetime | None = None


@router.get("/promos")
async def promos(me: Admin) -> list[dict[str, Any]]:
    async with session() as s:
        rows = (await s.execute(select(PromoCode).order_by(PromoCode.created_at.desc()))).scalars().all()
    return [{c: getattr(p, c) for c in ("code", "percent_off", "plan_code", "max_uses", "uses", "expires_at", "active")} for p in rows]


@router.post("/promos")
async def new_promo(me: Admin, b: Promo) -> dict[str, bool]:
    async with session() as s:
        if await s.get(PromoCode, b.code.upper()):
            raise AppError("This code already exists.")
        if b.plan_code and await s.get(Plan, b.plan_code) is None:
            raise NotFound("This plan does not exist.")
        s.add(PromoCode(**{**b.model_dump(), "code": b.code.upper()}))
        audit.record(s, f"admin:{me.id}", "promo.created", None, code=b.code.upper(), percent=b.percent_off)
    return {"ok": True}


@router.delete("/promos/{code}")
async def end_promo(me: Admin, code: str) -> dict[str, bool]:
    async with session() as s:
        p = await s.get(PromoCode, code)
        if p is None:
            raise NotFound("This code does not exist.")
        p.active = False
        audit.record(s, f"admin:{me.id}", "promo.ended", None, code=code)
    return {"ok": True}


@router.get("/payments")
async def all_payments(me: Admin, page: int = 0) -> list[dict[str, Any]]:
    async with session() as s:
        order = case((Payment.status == "pending", 1), else_=0)
        return [
            views.payment(p)
            for p in (await s.execute(select(Payment).order_by(order, Payment.created_at.desc()).offset(max(page, 0) * 100).limit(100))).scalars()
        ]


@router.get("/logs")
async def logs(me: Admin) -> dict[str, Any]:
    async with session() as s:
        errors = (await s.execute(select(ErrorLog).order_by(ErrorLog.id.desc()).limit(100))).scalars().all()
        actions = (await s.execute(select(Audit).order_by(Audit.id.desc()).limit(200))).scalars().all()
        models = (await s.execute(select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(20))).scalars().all()
    return {
        "errors": [{"ts": e.ts, "component": e.component, "message": e.message} for e in errors],
        "audit": [{"ts": a.ts, "actor": a.actor, "action": a.action, "customer_id": a.customer_id, "detail": a.detail} for a in actions],
        "models": [{"name": m.name, "active": m.active, "created_at": m.created_at, "metrics": m.metrics} for m in models],
    }


@router.post("/halt")
async def halt(me: Admin, core: CoreDep, on: Annotated[bool, Body(embed=True)]) -> dict[str, Any]:
    """Stops all trading for everybody, in the platform and in the signer. Withdrawals keep working."""
    async with session() as s:
        await s.merge(Flag(key="trading_halt", value={"on": on}))
        audit.record(s, f"admin:{me.id}", "platform.halt" if on else "platform.resume")
    try:
        await core.signer.call("/halt", value="on" if on else "off")
        reached = True
    except AppError:
        reached = False  # the platform is stopped anyway; the dashboard shows that the signer was not reached
    return {"halt": on, "signer": reached}


@router.get("/flagged")
async def flagged(me: Admin) -> list[str]:
    async with session() as s:
        f = await s.get(Flag, "flagged_wallets")
    return f.value.get("addresses", []) if f else []


@router.put("/flagged")
async def set_flagged(me: Admin, addresses: Annotated[list[str], Body(embed=True, max_length=5000)]) -> dict[str, int]:
    bad = [a for a in addresses if not valid_mint(a)]
    if bad:
        raise AppError(f"This is not an address: {bad[0][:50]}")
    async with session() as s:
        await s.merge(Flag(key="flagged_wallets", value={"addresses": sorted(set(addresses))}))
        audit.record(s, f"admin:{me.id}", "flagged.changed", None, count=len(set(addresses)))
    return {"count": len(set(addresses))}
