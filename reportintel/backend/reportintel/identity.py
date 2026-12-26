"""One customer is one Telegram account. The web dashboard is opened with a one-time link from the bot."""

import json
import secrets
import uuid
from datetime import timedelta

import pyotp
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import audit
from .cache import rate_limit, redis
from .clock import now
from .config import settings
from .crypt import seal, sha256, unseal
from .errors import AppError, NotAllowed
from .models import Customer, WebSession

LOGIN_TTL = 300
SESSION_DAYS = 7
ADMIN_HOURS = 12
RISK_VERSION = 1


async def from_telegram(s: AsyncSession, telegram_id: int, username: str | None, name: str | None) -> Customer:
    # Serialises two first messages arriving at the same moment.
    c = (await s.execute(select(Customer).where(Customer.telegram_id == telegram_id))).scalar_one_or_none()
    if c is None:
        from sqlalchemy.dialects.postgresql import insert

        await s.execute(
            insert(Customer)
            .values(id=uuid.uuid4(), telegram_id=telegram_id, username=username, display_name=name, prefs={}, created_at=now())
            .on_conflict_do_nothing(index_elements=["telegram_id"])
        )
        c = (await s.execute(select(Customer).where(Customer.telegram_id == telegram_id))).scalar_one()
        audit.record(s, "telegram", "customer.registered", c.id)
    c.username, c.display_name = (username or "")[:64] or None, (name or "")[:128] or None
    c.is_admin = telegram_id in settings().admin_ids
    if c.suspended:
        raise NotAllowed("This account is suspended. Please contact support.")
    return c


def accept_risk(s: AsyncSession, c: Customer) -> None:
    c.risk_accepted_at, c.risk_version = now(), RISK_VERSION
    audit.record(s, "customer", "risk.accepted", c.id, version=RISK_VERSION)


def risk_ok(c: Customer) -> bool:
    return c.risk_version == RISK_VERSION


async def login_link(c: Customer, path: str = "/") -> str:
    token = secrets.token_urlsafe(32)
    await redis().set(f"login:{sha256(token)}", json.dumps({"id": str(c.id), "path": path}), ex=LOGIN_TTL)
    # In the fragment, so the token reaches neither server logs nor the Referer header.
    return f"{settings().public_url}/login#{token}"


async def redeem_login(s: AsyncSession, token: str, ip: str, agent: str | None) -> tuple[str, Customer, str]:
    await rate_limit(f"login:{ip}", 20, 300)
    raw = await redis().getdel(f"login:{sha256(token)}")
    if not raw:
        raise AppError("This link has expired or was already used. Send /dashboard to the bot for a new one.", 401)
    data = json.loads(raw)
    c = await s.get(Customer, uuid.UUID(data["id"]))
    if c is None or c.suspended:
        raise NotAllowed("This account is not available.")
    secret = secrets.token_urlsafe(32)
    s.add(
        WebSession(
            customer_id=c.id,
            token_hash=sha256(secret),
            user_agent=(agent or "")[:200],
            expires_at=now() + (timedelta(hours=ADMIN_HOURS) if c.is_admin else timedelta(days=SESSION_DAYS)),
        )
    )
    audit.record(s, "customer", "login", c.id)
    return secret, c, data["path"]


async def by_session(s: AsyncSession, secret: str | None) -> tuple[Customer, WebSession] | None:
    if not secret:
        return None
    row = (
        await s.execute(
            select(Customer, WebSession)
            .join(WebSession, WebSession.customer_id == Customer.id)
            .where(WebSession.token_hash == sha256(secret), WebSession.expires_at > now(), Customer.suspended.is_(False))
        )
    ).first()
    return (row[0], row[1]) if row else None


async def logout_everywhere(s: AsyncSession, customer_id: uuid.UUID) -> None:
    await s.execute(delete(WebSession).where(WebSession.customer_id == customer_id))
    audit.record(s, "customer", "logout.everywhere", customer_id)


# Administrators need a second factor on top of their Telegram account.


def totp_setup(c: Customer) -> str:
    """Returns the otpauth address once. Refused when a factor is already in place."""
    if c.totp_secret:
        raise NotAllowed("A second factor is already set up.")
    secret = pyotp.random_base32()
    c.totp_secret = seal(settings().data_key, secret.encode(), f"totp:{c.id}")
    return pyotp.TOTP(secret).provisioning_uri(c.username or str(c.telegram_id), issuer_name="ReportIntel admin")


async def totp_verify(s: AsyncSession, c: Customer, web: WebSession, code: str) -> None:
    await rate_limit(f"totp:{c.id}", 5, 300, "Too many codes. Wait five minutes.")
    if not c.is_admin or not c.totp_secret:
        raise NotAllowed("Not available.")
    totp = pyotp.TOTP(unseal(settings().data_key, c.totp_secret, f"totp:{c.id}").decode())
    if not totp.verify(code, valid_window=1) or not await redis().set(f"totp-used:{c.id}:{code}", 1, nx=True, ex=120):
        raise AppError("The code is wrong or was already used.", 401)
    web.admin_verified = True
    audit.record(s, "admin", "admin.verified", c.id)
