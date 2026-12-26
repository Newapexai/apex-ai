import asyncio
import hashlib
import hmac
import json
from datetime import timedelta

import pytest
from sqlalchemy import select, text, update

from reportintel import worker
from reportintel.clock import now
from reportintel.db import session
from reportintel.errors import AppError
from reportintel.licensing import payments, service
from reportintel.models import ActivationKey, Audit, Notification, Payment, Plan, PromoCode, Subscription


async def make(plan="PRO", days=30, **k):
    async with session() as s:
        return await service.generate(s, await s.get_one(Plan, plan), days, "test", **k)


async def use(c, code):
    async with session() as s:
        return await service.activate(s, c, code)


async def access(c):
    async with session() as s:
        return await service.access(s, c.id)


async def test_keys_are_random_and_only_hashes_are_stored():
    codes = {service.new_code("PRO") for _ in range(2000)}
    assert len(codes) == 2000 and all(len(service.normalise(c)) == 25 for c in codes)
    key, code = await make()
    async with session() as s:
        dump = str((await s.execute(text("SELECT row_to_json(k)::text FROM activation_keys k"))).scalars().all())
        dump += str((await s.execute(text("SELECT row_to_json(a)::text FROM audit_log a"))).scalars().all())
    assert code not in dump and service.normalise(code) not in dump and key.code_hash in dump


async def test_activation_is_tolerant_in_spelling_and_strict_in_everything_else(customer):
    a, b = await customer(1, None), await customer(2, None)
    _, code = await make()
    sloppy = code.lower().replace("-", " - ").replace("0", "o").replace("1", "l")
    r = await use(a, sloppy)
    assert r.subscription.plan_code == "PRO" and (await access(a)).has("auto_trading") and not (await access(b)).active
    with pytest.raises(AppError, match="not valid"):
        await use(b, code)
    with pytest.raises(AppError, match="already used"):
        await use(a, code)
    with pytest.raises(AppError, match="not valid"):
        await use(b, "RI-PRO-AAAAA-AAAAA-AAAAA-AAAAA-AAAAA")


async def test_one_key_for_two_accounts_at_the_same_moment(customer):
    people = [await customer(i, None) for i in range(1, 7)]
    _, code = await make()
    r = await asyncio.gather(*(use(c, code) for c in people), return_exceptions=True)
    assert sum(not isinstance(x, Exception) for x in r) == 1


async def test_guessing_is_limited(customer):
    c = await customer(1, None)
    for _ in range(8):
        with pytest.raises(AppError, match="not valid"):
            await use(c, service.new_code("PRO"))
    with pytest.raises(AppError, match="Too many"):
        await use(c, (await make())[1])


async def test_renewal_upgrade_and_revocation(customer):
    c = await customer(1, None)
    k1, code = await make("PRO", 30)
    await use(c, code)
    k2, code = await make("PRO", 30)
    r = await use(c, code)
    assert r.renewed and abs((r.subscription.expires_at - now()).total_seconds() / 86400 - 60) < 0.01 and r.subscription.renewals == 1
    async with session() as s:
        assert (await s.get(ActivationKey, k1.id)).status == "replaced" and (await s.get(ActivationKey, k2.id)).renews_key_id == k1.id
        await service.revoke(s, k2.id, "admin", "test")
    a = await access(c)
    assert a.active and abs((a.subscription.expires_at - now()).total_seconds() / 86400 - 30) < 0.01      # the first purchase stays
    r = await use(c, (await make("ELITE", 30))[1])
    assert not r.renewed and abs(r.carried_days - 30 * 2499 / 4999) < 0.05 and (await access(c)).has("backtest")
    async with session() as s:
        for k in (await s.execute(select(ActivationKey).where(ActivationKey.status != "revoked"))).scalars().all():
            await service.revoke(s, k.id, "admin", "test")
    assert (await access(c)).status == "revoked"


async def test_revoked_or_late_keys_do_not_work(customer):
    c = await customer(1, None)
    k, code = await make()
    async with session() as s:
        await service.revoke(s, k.id, "admin", "sold twice")
    with pytest.raises(AppError, match="revoked"):
        await use(c, code)
    with pytest.raises(AppError, match="has passed"):
        await use(c, (await make(redeem_by=now() - timedelta(days=1)))[1])


async def test_expiry_works_without_a_job_and_the_job_tells_once(customer):
    c = await customer(1, "PRO")
    async with session() as s:
        await s.execute(update(Subscription).values(expires_at=now() - timedelta(seconds=1)))
    a = await access(c)
    assert a.status == "expired" and not a.has("scanner") and a.limit("scan_rows") == 0
    for _ in range(3):
        await worker.subscriptions()
    async with session() as s:
        assert [n.kind for n in (await s.execute(select(Notification))).scalars()] == ["subscription"]
        assert (await s.get(Subscription, c.id)).status == "expired"


def signed(event, secret="whsec_test", age=0):
    body, ts = json.dumps(event).encode(), int(now().timestamp()) - age
    return body, f"t={ts},v1={hmac.new(secret.encode(), f'{ts}.'.encode() + body, hashlib.sha256).hexdigest()}"


async def hook(event, **k):
    async with session() as s:
        return await payments.handle_webhook(s, *signed(event, **k))


@pytest.fixture
def stripe(world):
    return world.stripe


def completed(sid, n=1):
    return {"id": f"evt_{n}", "type": "checkout.session.completed", "data": {"object": {"id": sid, "payment_status": "paid"}}}


async def test_payment_activates_only_after_real_confirmation(customer, stripe):
    c = await customer(1, None)
    async with session() as s:
        s.add(PromoCode(code="WELCOME", percent_off=20, max_uses=1))
    async with session() as s:
        url = await payments.checkout(s, c, "PRO", "welcome")
    sid = url.rsplit("/", 1)[1]
    assert stripe[sid]["amount_total"] == 1999
    assert (await hook(completed(sid)))[0] == "not paid" and not (await access(c)).active              # the event claims it, Stripe denies it
    stripe[sid] |= {"payment_status": "paid", "amount_total": 1}
    assert (await hook(completed(sid, 2)))[0] == "amount mismatch" and not (await access(c)).active
    stripe[sid]["amount_total"] = 1999
    assert await hook(completed(sid, 3)) == ("activated", c.id)
    assert (await hook(completed(sid, 3)))[0] == "duplicate" and (await hook(completed(sid, 4)))[0] == "already processed"
    a = await access(c)
    assert a.has("auto_trading") and a.subscription.renewals == 0
    async with session() as s:
        with pytest.raises(AppError, match="not valid for the plan"):
            await payments.quote(s, await s.get_one(Plan, "PRO"), "WELCOME")                            # used up
    refund = {"id": "evt_9", "type": "charge.refunded", "data": {"object": {"object": "charge", "payment_intent": f"pi_{sid}", "amount": 1999, "amount_refunded": 1999}}}
    assert (await hook(refund))[0] == "refunded" and (await access(c)).status == "revoked"
    async with session() as s:
        assert (await s.execute(select(Payment.status))).scalar_one() == "refunded"


async def test_forged_and_old_webhooks_are_refused():
    e = completed("cs_test_1")
    for k in ({"secret": "whsec_other"}, {"age": 900}):
        with pytest.raises(AppError, match="Bad signature"):
            await hook(e, **k)
    async with session() as s:
        for header in ("", "t=1", "v1=abc", "t=x,v1=abc"):
            with pytest.raises(AppError, match="Bad signature"):
                await payments.handle_webhook(s, b"{}", header)


async def test_the_audit_log_cannot_be_changed(customer):
    await customer(1, "PRO")
    from sqlalchemy.exc import DBAPIError
    for q in ("UPDATE audit_log SET actor='x'", "DELETE FROM audit_log", "TRUNCATE audit_log"):
        with pytest.raises(DBAPIError, match="append-only"):
            async with session() as s:
                await s.execute(text(q))
    async with session() as s:
        assert (await s.execute(select(Audit))).scalars().first()
