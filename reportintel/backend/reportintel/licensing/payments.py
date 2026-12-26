"""Stripe Checkout. A subscription starts only after three things agree: the webhook signature, the session as Stripe itself
returns it when asked, and the amount stored with our own payment record."""

import hashlib
import hmac
import json
import uuid
from typing import Any

import httpx
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit
from ..cache import rate_limit
from ..clock import now
from ..config import settings
from ..errors import AppError, NotAllowed, Unavailable
from ..models import ActivationKey, Customer, Payment, Plan, PromoCode, WebhookEvent
from . import service

TOLERANCE_S = 300


def http() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=settings().stripe_url, timeout=20, auth=(settings().stripe_secret_key, ""))


def configured() -> bool:
    return bool(settings().stripe_secret_key and settings().stripe_webhook_secret)


async def _stripe(method: str, path: str, data: dict[str, Any] | None = None, key: str | None = None) -> dict[str, Any]:
    try:
        async with http() as c:
            r = await c.request(method, path, data=data, headers={"Idempotency-Key": key} if key else {})
    except httpx.HTTPError as e:
        raise Unavailable("The payment provider does not answer. Nothing was charged.") from e
    if r.status_code >= 400:
        raise Unavailable("The payment provider refused the request. Nothing was charged.")
    return r.json()


async def quote(s: AsyncSession, plan: Plan, promo: str | None) -> tuple[int, PromoCode | None]:
    if not promo:
        return plan.price_cents, None
    code = (await s.execute(select(PromoCode).where(PromoCode.code == promo.strip().upper()).with_for_update())).scalar_one_or_none()
    if (
        code is None
        or not code.active
        or code.uses >= code.max_uses
        or (code.expires_at and code.expires_at < now())
        or (code.plan_code and code.plan_code != plan.code)
    ):
        raise AppError("This promotional code is not valid for the plan.")
    return plan.price_cents * (100 - code.percent_off) // 100, code


async def checkout(s: AsyncSession, customer: Customer, plan_code: str, promo: str | None = None) -> str:
    """Creates the payment and returns the address of Stripe's own payment page. Card data never reaches this system."""
    if not configured():
        raise Unavailable("Online payment is not set up yet. Please ask support for an activation key.")
    await rate_limit(f"checkout:{customer.id}", 10, 3600)
    if await service.is_suspended(s, customer.id):
        raise NotAllowed(service.SUSPENDED)  # nobody pays for something that will not be delivered
    plan = await s.get(Plan, plan_code)
    if plan is None or not plan.active:
        raise AppError("This plan is not available.")
    cents, code = await quote(s, plan, promo)
    if cents < 50:
        raise AppError("This amount is too small for a card payment. Please ask support for a key.")
    pay = Payment(
        id=uuid.uuid4(),
        customer_id=customer.id,
        provider="stripe",
        plan_code=plan.code,
        period_days=plan.period_days,
        amount_cents=cents,
        currency=plan.currency,
        promo_code=code.code if code else None,
    )
    base = settings().public_url
    data = await _stripe(
        "POST",
        "/v1/checkout/sessions",
        {
            "mode": "payment",
            "client_reference_id": str(pay.id),
            "metadata[payment_id]": str(pay.id),
            "line_items[0][quantity]": 1,
            "line_items[0][price_data][currency]": plan.currency.lower(),
            "line_items[0][price_data][unit_amount]": cents,
            "line_items[0][price_data][product_data][name]": f"ReportIntel {plan.name}, {plan.period_days} days",
            "success_url": f"{base}/subscription?paid=1",
            "cancel_url": f"{base}/subscription",
        },
        key=str(pay.id),
    )
    pay.provider_ref = data["id"]
    s.add(pay)
    audit.record(s, "customer", "payment.started", customer.id, payment=str(pay.id), plan=plan.code, cents=cents)
    return data["url"]


def verify_signature(payload: bytes, header: str) -> dict[str, Any]:
    stamps, sigs = [], []
    for part in header.split(","):
        k, _, v = part.strip().partition("=")
        (stamps if k == "t" else sigs if k == "v1" else []).append(v)
    if not settings().stripe_webhook_secret or len(stamps) != 1 or not stamps[0].isdigit():
        raise AppError("Bad signature.")
    want = hmac.new(settings().stripe_webhook_secret.encode(), stamps[0].encode() + b"." + payload, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(want, x) for x in sigs) or abs(now().timestamp() - int(stamps[0])) > TOLERANCE_S:
        raise AppError("Bad signature.")
    return json.loads(payload)


async def handle_webhook(s: AsyncSession, payload: bytes, header: str) -> tuple[str, uuid.UUID | None]:
    """Returns the result and the customer to notify. Every event is processed once, however often it is delivered."""
    event = verify_signature(payload, header)
    row = await s.execute(
        insert(WebhookEvent)
        .values(id=f"stripe:{event['id']}", kind=event["type"], received_at=now())
        .on_conflict_do_nothing()
        .returning(WebhookEvent.id)
    )
    if row.scalar_one_or_none() is None:
        return "duplicate", None
    obj = event["data"]["object"]
    if event["type"] in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        result, customer = await _fulfil(s, obj["id"])
    elif event["type"] in ("checkout.session.expired", "checkout.session.async_payment_failed"):
        await s.execute(update(Payment).where(Payment.provider_ref == obj["id"], Payment.status == "pending").values(status="failed"))
        result, customer = "failed", None
    elif event["type"] in ("charge.refunded", "charge.dispute.created"):
        result, customer = await _refund(s, obj)
    else:
        result, customer = "ignored", None
    await s.execute(update(WebhookEvent).where(WebhookEvent.id == f"stripe:{event['id']}").values(result=result))
    return result, customer


async def _fulfil(s: AsyncSession, session_id: str) -> tuple[str, uuid.UUID | None]:
    pay = (await s.execute(select(Payment).where(Payment.provider_ref == session_id).with_for_update())).scalar_one_or_none()
    if pay is None:
        return "unknown payment", None
    if pay.status != "pending":
        return "already processed", None
    # The event only says "look again". The truth is what Stripe answers to our own authenticated request.
    real = await _stripe("GET", f"/v1/checkout/sessions/{session_id}")
    if real.get("payment_status") != "paid":
        return "not paid", None
    if (
        real.get("amount_total") != pay.amount_cents
        or str(real.get("currency", "")).upper() != pay.currency
        or real.get("client_reference_id") != str(pay.id)
    ):
        audit.record(s, "system", "payment.mismatch", pay.customer_id, payment=str(pay.id))
        return "amount mismatch", None
    pay.status, pay.verified_at, pay.provider_payment = "paid", now(), real.get("payment_intent")
    if pay.promo_code:
        await s.execute(update(PromoCode).where(PromoCode.code == pay.promo_code).values(uses=PromoCode.uses + 1))
    plan = await s.get_one(Plan, pay.plan_code)
    key, _ = await service.generate(s, plan, pay.period_days, "system", source="payment", payment_id=pay.id)
    await service.apply_key(s, pay.customer_id, key)
    audit.record(s, "system", "payment.verified", pay.customer_id, payment=str(pay.id), cents=pay.amount_cents)
    return "activated", pay.customer_id


async def _refund(s: AsyncSession, charge: dict[str, Any]) -> tuple[str, uuid.UUID | None]:
    if charge.get("object") == "charge" and charge.get("amount_refunded", 0) < charge.get("amount", 0):
        return "partial refund, access kept", None
    intent = charge.get("payment_intent")
    pay = (await s.execute(select(Payment).where(Payment.provider_payment == intent).with_for_update())).scalar_one_or_none() if intent else None
    if pay is None or pay.status != "paid":
        return "unknown payment", None
    pay.status = "refunded"
    key = (await s.execute(select(ActivationKey).where(ActivationKey.payment_id == pay.id))).scalar_one_or_none()
    if key and key.status != "revoked":
        await service.revoke(s, key.id, "system", "payment refunded or disputed")
    return "refunded", pay.customer_id
