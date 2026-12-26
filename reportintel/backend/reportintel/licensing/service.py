"""Activation keys and subscriptions.

A key is 25 characters of Crockford base32 (125 random bits). The database holds only its HMAC, so a copy of the database
reveals no usable key. A key belongs to the first account that activates it, for ever.
"""

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit
from ..cache import rate_limit
from ..clock import now
from ..config import settings
from ..crypt import keyed_hash
from ..errors import AppError, NotAllowed
from ..models import ActivationKey, Customer, Plan, Subscription

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_READ_AS = str.maketrans({"O": "0", "I": "1", "L": "1"})


def new_code(plan: str) -> str:
    body = "".join(secrets.choice(ALPHABET) for _ in range(25))
    return "RI-" + plan + "-" + "-".join(body[i : i + 5] for i in range(0, 25, 5))


def normalise(code: str) -> str:
    """Only the 25 random characters identify a key. Prefix, case, dashes and spaces do not matter."""
    parts = code.strip().upper().replace(" ", "").split("-")
    return "".join(parts)[-25:].translate(_READ_AS)


def code_hash(code: str) -> str:
    return keyed_hash(settings().key_pepper, normalise(code))


async def generate(
    s: AsyncSession,
    plan: Plan,
    days: int,
    actor: str,
    *,
    source: str = "manual",
    note: str | None = None,
    redeem_by: datetime | None = None,
    created_by: uuid.UUID | None = None,
    payment_id: uuid.UUID | None = None,
) -> tuple[ActivationKey, str]:
    """Returns the key and its text. The text exists only in this return value."""
    if not 1 <= days <= 3660:
        raise AppError("The duration must be between 1 and 3660 days.")
    code = new_code(plan.code)
    key = ActivationKey(
        code_hash=code_hash(code),
        hint=code[-5:],
        plan_code=plan.code,
        duration_days=days,
        source=source,
        note=note,
        redeem_by=redeem_by,
        created_by=created_by,
        payment_id=payment_id,
    )
    s.add(key)
    await s.flush()
    audit.record(s, actor, "key.generated", key_id=str(key.id), plan=plan.code, days=days, source=source)
    return key, code


@dataclass
class Activation:
    subscription: Subscription
    renewed: bool
    carried_days: float


async def activate(s: AsyncSession, customer: Customer, code: str) -> Activation:
    await rate_limit(f"activate:{customer.id}", 8, 3600, "Too many attempts. Try again in an hour.")
    if await is_suspended(s, customer.id):
        raise NotAllowed(SUSPENDED)
    key = (await s.execute(select(ActivationKey).where(ActivationKey.code_hash == code_hash(code)).with_for_update())).scalar_one_or_none()
    # One answer for unknown and foreign keys, so that nothing is revealed about them.
    if key is None or (key.customer_id is not None and key.customer_id != customer.id):
        audit.record(s, "customer", "key.refused", customer.id)
        raise AppError("This activation key is not valid.")
    if key.customer_id == customer.id:
        raise AppError("You have already used this key.")
    if key.status == "revoked":
        raise AppError("This key was revoked. Please contact support.")
    if key.redeem_by and key.redeem_by < now():
        raise AppError("The time to redeem this key has passed.")
    return await apply_key(s, customer.id, key)


async def apply_key(s: AsyncSession, customer_id: uuid.UUID, key: ActivationKey) -> Activation:
    """Binds an unused key. Time left over is kept: day for day in the same plan, by price when the plan changes."""
    if key.status != "unused":
        raise AppError("This key has already been used.")
    await s.execute(select(Customer.id).where(Customer.id == customer_id).with_for_update())
    plan = await s.get_one(Plan, key.plan_code)
    sub = await s.get(Subscription, customer_id, with_for_update=True)
    t, carried, renewed = now(), timedelta(0), False
    if sub is not None and sub.status == "active" and sub.expires_at > t:
        left = sub.expires_at - t
        if sub.plan_code == plan.code:
            carried, renewed = left, True
        else:
            old = await s.get_one(Plan, sub.plan_code)
            rate = (old.price_cents / old.period_days) / (plan.price_cents / plan.period_days) if plan.price_cents else 0
            carried = left * rate
    expires = t + carried + timedelta(days=key.duration_days)
    if sub is None:
        sub = Subscription(customer_id=customer_id, plan_code=plan.code, key_id=key.id, started_at=t, expires_at=expires, renewals=0)
        s.add(sub)
    else:
        key.renews_key_id = sub.key_id
        await s.execute(update(ActivationKey).where(ActivationKey.id == sub.key_id, ActivationKey.status == "active").values(status="replaced"))
        if renewed:
            sub.renewals += 1
        else:
            sub.started_at = t
        sub.plan_code, sub.key_id, sub.expires_at, sub.status = plan.code, key.id, expires, "active"
    key.status, key.customer_id, key.activated_at, key.expires_at = "active", customer_id, t, expires
    await s.flush()
    audit.record(
        s, "customer", "subscription.activated", customer_id, plan=plan.code, key_id=str(key.id), expires=expires.isoformat(), renewed=renewed
    )
    return Activation(sub, renewed, round(carried.total_seconds() / 86400, 2))


async def revoke(s: AsyncSession, key_id: uuid.UUID, actor: str, reason: str) -> ActivationKey:
    key = await s.get(ActivationKey, key_id, with_for_update=True)
    if key is None or key.status == "revoked":
        raise AppError("There is no such active key.")
    counted = key.status in ("active", "replaced")
    key.status, key.revoked_at, key.revoke_reason = "revoked", now(), reason[:200]
    if counted and key.customer_id:
        # Only the time this key brought is taken back. Time bought with other keys stays.
        sub = await s.get(Subscription, key.customer_id, with_for_update=True)
        if sub and sub.status == "active":
            sub.expires_at -= timedelta(days=key.duration_days)
            if sub.expires_at <= now():
                sub.expires_at, sub.status = now(), "revoked"
    audit.record(s, actor, "key.revoked", key.customer_id, key_id=str(key.id), reason=reason)
    return key


SUSPENDED = "Your account is suspended. You can still sell and withdraw. Please contact support."


async def is_suspended(s: AsyncSession, customer_id: uuid.UUID) -> bool:
    return bool(await s.scalar(select(Customer.suspended).where(Customer.id == customer_id)))


@dataclass
class Access:
    """What a customer may use now. Time is checked on every call; no job has to run first."""

    plan: Plan | None
    subscription: Subscription | None
    status: str  # none, active, expired, revoked, suspended

    @property
    def active(self) -> bool:
        return self.status == "active"

    def has(self, feature: str) -> bool:
        return self.active and self.plan is not None and feature in self.plan.features

    def limit(self, name: str) -> int:
        return int(self.plan.limits.get(name, 0)) if self.active and self.plan else 0

    def need(self, feature: str) -> None:
        if self.status == "suspended":
            raise NotAllowed(SUSPENDED)
        if not self.active:
            raise NotAllowed("This needs an active subscription. Use /activate with your key, or /subscription to buy one.")
        if not self.has(feature):
            raise NotAllowed("Your plan does not include this feature. See /subscription for the other plans.")


async def access(s: AsyncSession, customer_id: uuid.UUID) -> Access:
    """A suspension works like an ended subscription. It never touches a customer's money: exits, sales and withdrawals do not ask here."""
    suspended = await is_suspended(s, customer_id)
    row = (
        await s.execute(select(Subscription, Plan).join(Plan, Plan.code == Subscription.plan_code).where(Subscription.customer_id == customer_id))
    ).first()
    if row is None:
        return Access(None, None, "suspended" if suspended else "none")
    sub, plan = row
    if suspended:
        return Access(plan, sub, "suspended")
    status = "expired" if sub.status == "active" and sub.expires_at <= now() else sub.status
    return Access(plan, sub, status)


async def expire_due(s: AsyncSession) -> list[uuid.UUID]:
    """Keeps the stored status in line with the clock and returns who has just expired."""
    ids = list(
        (
            await s.execute(
                update(Subscription)
                .where(Subscription.status == "active", Subscription.expires_at <= now())
                .values(status="expired")
                .returning(Subscription.customer_id)
            )
        ).scalars()
    )
    if ids:
        await s.execute(update(ActivationKey).where(ActivationKey.status == "active", ActivationKey.expires_at <= now()).values(status="expired"))
        for i in ids:
            audit.record(s, "system", "subscription.expired", i)
    return ids
