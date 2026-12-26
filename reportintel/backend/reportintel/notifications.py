"""Messages for Telegram. They are stored first and sent by the worker, so none is lost and none is sent twice."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from .clock import now
from .db import session
from .models import Customer, Notification

KINDS = {
    "opportunity": "AI opportunities",
    "trade": "Completed trades",
    "failed": "Failed trades",
    "exit": "Exit signals",
    "position": "Position changes",
    "alert": "My alert rules",
    "security": "Security warnings",
    "subscription": "Subscription",
}
ALWAYS = {"trade", "failed", "security", "subscription"}  # about money and access, cannot be switched off
PER_HOUR = {"opportunity": 6, "position": 10}


async def queue(customer_id: uuid.UUID, kind: str, dedupe: str, text: str, buttons: list[Any] | None = None) -> bool:
    async with session() as s:
        c = await s.get(Customer, customer_id)
        if c is None or (kind not in ALWAYS and (c.suspended or not (c.prefs.get("notify") or {}).get(kind, True))):
            return False
        if kind in PER_HOUR:
            recent = await s.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.customer_id == customer_id, Notification.kind == kind, Notification.created_at > now() - timedelta(hours=1))
            )
            if (recent or 0) >= PER_HOUR[kind]:
                return False
        done = await s.execute(
            insert(Notification)
            .values(
                id=uuid.uuid4(),
                customer_id=customer_id,
                kind=kind,
                dedupe=dedupe[:140],
                text=text[:4000],
                buttons=buttons or [],
                created_at=now(),
                attempts=0,
                failed=False,
            )
            .on_conflict_do_nothing()
            .returning(Notification.id)
        )
        return done.scalar_one_or_none() is not None


async def pending(limit: int = 60) -> list[tuple[Notification, int]]:
    async with session() as s:
        rows = await s.execute(
            select(Notification, Customer.telegram_id)
            .join(Customer, Customer.id == Notification.customer_id)
            .where(Notification.sent_at.is_(None), Notification.failed.is_(False))
            .order_by(Notification.created_at)
            .limit(limit)
        )
        return [(n, t) for n, t in rows.all()]


async def mark(notification_id: uuid.UUID, ok: bool, final: bool = False) -> None:
    async with session() as s:
        values: dict[str, Any] = {"sent_at": now()} if ok else {"attempts": Notification.attempts + 1}
        await s.execute(update(Notification).where(Notification.id == notification_id).values(**values))
        if not ok:
            await s.execute(update(Notification).where(Notification.id == notification_id, (Notification.attempts >= 5) | final).values(failed=True))
