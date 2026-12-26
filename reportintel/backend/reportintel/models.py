"""Database schema. Lamports and raw token units are integers; nothing that is money is a float."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy import text as sql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .clock import now


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSONB, list[Any]: JSONB, datetime: DateTime(timezone=True)}


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _customer(**kw: Any) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True, **kw)


Raw = Numeric(20, 0)  # u64 does not fit in BIGINT


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[uuid.UUID] = _id()
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    username: Mapped[str | None] = mapped_column(String(64))
    display_name: Mapped[str | None] = mapped_column(String(128))
    is_admin: Mapped[bool] = mapped_column(default=False)
    suspended: Mapped[bool] = mapped_column(default=False)
    totp_secret: Mapped[str | None] = mapped_column(Text)  # encrypted, admins only
    risk_accepted_at: Mapped[datetime | None]
    risk_version: Mapped[int | None]
    prefs: Mapped[dict[str, Any]] = mapped_column(default=dict)  # notification preferences and scanner filters
    created_at: Mapped[datetime] = mapped_column(default=now)


class WebSession(Base):
    __tablename__ = "web_sessions"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    admin_verified: Mapped[bool] = mapped_column(default=False)  # second factor passed
    created_at: Mapped[datetime] = mapped_column(default=now)
    expires_at: Mapped[datetime]
    user_agent: Mapped[str | None] = mapped_column(String(200))


class Plan(Base):
    __tablename__ = "plans"
    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    price_cents: Mapped[int]
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    period_days: Mapped[int] = mapped_column(default=30)
    features: Mapped[list[Any]] = mapped_column(default=list)
    limits: Mapped[dict[str, Any]] = mapped_column(default=dict)
    description: Mapped[list[Any]] = mapped_column(default=list)
    active: Mapped[bool] = mapped_column(default=True)
    rank: Mapped[int] = mapped_column(default=0)


class ActivationKey(Base):
    __tablename__ = "activation_keys"
    id: Mapped[uuid.UUID] = _id()
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    hint: Mapped[str] = mapped_column(String(8))  # last characters, to recognise a key
    plan_code: Mapped[str] = mapped_column(ForeignKey("plans.code"))
    duration_days: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), default="unused", index=True)  # unused, active, replaced, expired, revoked
    source: Mapped[str] = mapped_column(String(12), default="manual")  # manual, promo, payment
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=now)
    created_by: Mapped[uuid.UUID | None]
    redeem_by: Mapped[datetime | None]
    customer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customers.id"), index=True)
    activated_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]
    renews_key_id: Mapped[uuid.UUID | None]  # the key this one prolonged
    payment_id: Mapped[uuid.UUID | None] = mapped_column(unique=True)
    revoked_at: Mapped[datetime | None]
    revoke_reason: Mapped[str | None] = mapped_column(String(200))


class Subscription(Base):
    __tablename__ = "subscriptions"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    plan_code: Mapped[str] = mapped_column(ForeignKey("plans.code"))
    status: Mapped[str] = mapped_column(String(12), default="active", index=True)  # active, expired, revoked
    key_id: Mapped[uuid.UUID]
    started_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    renewals: Mapped[int] = mapped_column(default=0)


class PromoCode(Base):
    __tablename__ = "promo_codes"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    percent_off: Mapped[int]
    plan_code: Mapped[str | None] = mapped_column(ForeignKey("plans.code"))
    max_uses: Mapped[int]
    uses: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime | None]
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    provider: Mapped[str] = mapped_column(String(20))
    provider_ref: Mapped[str | None] = mapped_column(String(120), unique=True)
    provider_payment: Mapped[str | None] = mapped_column(String(120), index=True)
    plan_code: Mapped[str] = mapped_column(ForeignKey("plans.code"))
    period_days: Mapped[int]
    amount_cents: Mapped[int]
    currency: Mapped[str] = mapped_column(String(3))
    promo_code: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)  # pending, paid, failed, refunded
    created_at: Mapped[datetime] = mapped_column(default=now)
    verified_at: Mapped[datetime | None]


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id: Mapped[str] = mapped_column(String(140), primary_key=True)  # provider:event id
    kind: Mapped[str] = mapped_column(String(80))
    received_at: Mapped[datetime] = mapped_column(default=now)
    result: Mapped[str | None] = mapped_column(String(200))


class Token(Base):
    __tablename__ = "tokens"
    mint: Mapped[str] = mapped_column(String(44), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(80))
    decimals: Mapped[int | None]
    image: Mapped[str | None] = mapped_column(Text)
    launchpad: Mapped[str | None] = mapped_column(String(40))
    sources: Mapped[list[Any]] = mapped_column(default=list)
    pool_created_at: Mapped[datetime | None]
    first_seen: Mapped[datetime] = mapped_column(default=now, index=True)
    last_seen: Mapped[datetime] = mapped_column(default=now, index=True)
    market: Mapped[dict[str, Any]] = mapped_column(default=dict)  # latest TokenMarket
    security: Mapped[dict[str, Any] | None]
    security_at: Mapped[datetime | None]
    score: Mapped[float | None] = mapped_column(Float, index=True)
    analysis: Mapped[dict[str, Any] | None]
    analysis_at: Mapped[datetime | None]


class Snapshot(Base):
    __tablename__ = "snapshots"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mint: Mapped[str] = mapped_column(ForeignKey("tokens.mint", ondelete="CASCADE"))
    ts: Mapped[datetime] = mapped_column(default=now)
    price: Mapped[float] = mapped_column(Float)
    liquidity: Mapped[float | None] = mapped_column(Float)
    market_cap: Mapped[float | None] = mapped_column(Float)
    volume_1h: Mapped[float | None] = mapped_column(Float)
    holders: Mapped[int | None]
    score: Mapped[float | None] = mapped_column(Float)
    __table_args__ = (Index("ix_snapshots_mint_ts", "mint", "ts"),)


class Prediction(Base):
    """Append-only: a trigger refuses UPDATE and DELETE. Each row carries the hash of the one before."""

    __tablename__ = "predictions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mint: Mapped[str] = mapped_column(String(44), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    horizon_min: Mapped[int]
    due_at: Mapped[datetime] = mapped_column(index=True)
    price: Mapped[float] = mapped_column(Float)
    liquidity: Mapped[float | None] = mapped_column(Float)
    score: Mapped[float] = mapped_column(Float)
    p_up: Mapped[float] = mapped_column(Float)
    p_down: Mapped[float] = mapped_column(Float)
    volatility: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    model: Mapped[str] = mapped_column(String(40))
    features: Mapped[dict[str, Any]]
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)


class Outcome(Base):
    """Append-only as well: what really happened to a prediction."""

    __tablename__ = "outcomes"
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), primary_key=True)
    resolved_at: Mapped[datetime] = mapped_column(default=now)
    price: Mapped[float | None] = mapped_column(Float)
    change: Mapped[float | None] = mapped_column(Float)
    result: Mapped[str] = mapped_column(String(8))  # up, down, flat, gone, unknown


class ModelVersion(Base):
    __tablename__ = "model_versions"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    active: Mapped[bool] = mapped_column(default=False)
    params: Mapped[dict[str, Any]]
    metrics: Mapped[dict[str, Any]]


class Wallet(Base):
    """Public addresses only. Private keys of trading wallets exist solely inside the signer."""

    __tablename__ = "wallets"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    address: Mapped[str] = mapped_column(String(44))
    kind: Mapped[str] = mapped_column(String(10))  # external, trading
    owner_address: Mapped[str | None] = mapped_column(String(44))  # trading wallets: the only withdrawal target
    verified_at: Mapped[datetime] = mapped_column(default=now)
    disconnected_at: Mapped[datetime | None]
    __table_args__ = (
        Index("uq_wallet_active", "address", unique=True, postgresql_where=sql("disconnected_at IS NULL")),
        Index("uq_wallet_kind", "customer_id", "kind", unique=True, postgresql_where=sql("disconnected_at IS NULL")),
    )


class TradingProfile(Base):
    __tablename__ = "trading_profiles"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    preset: Mapped[str] = mapped_column(String(14), default="conservative")
    params: Mapped[dict[str, Any]] = mapped_column(default=dict)
    auto_enabled: Mapped[bool] = mapped_column(default=False)
    emergency_stop: Mapped[bool] = mapped_column(default=False)
    mandate: Mapped[dict[str, Any] | None]  # copy for display; the signer has its own
    mandate_expires: Mapped[datetime | None]


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    position_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    wallet: Mapped[str] = mapped_column(String(44))
    side: Mapped[str] = mapped_column(String(4))  # buy, sell
    mint: Mapped[str] = mapped_column(String(44), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    origin: Mapped[str] = mapped_column(String(10))  # auto, manual, phantom
    reason: Mapped[str] = mapped_column(String(200))
    # created, signed, submitted: open.  confirmed, failed, expired, rejected: final.
    status: Mapped[str] = mapped_column(String(12), default="created", index=True)
    amount_in: Mapped[Decimal] = mapped_column(Raw)  # lamports for a buy, raw tokens for a sell
    quoted_out: Mapped[Decimal | None] = mapped_column(Raw)
    min_out: Mapped[Decimal | None] = mapped_column(Raw)
    price_impact_pct: Mapped[float | None] = mapped_column(Float)
    slippage_bps: Mapped[int]
    step: Mapped[int | None]  # take-profit step this sale fulfils
    signature: Mapped[str | None] = mapped_column(String(90), unique=True)
    signed_tx: Mapped[str | None] = mapped_column(Text)
    last_valid_height: Mapped[int | None] = mapped_column(BigInteger)
    error: Mapped[str | None] = mapped_column(String(300))
    # Filled only from the confirmed transaction on the blockchain.
    filled_tokens: Mapped[Decimal | None] = mapped_column(Raw)
    filled_lamports: Mapped[int | None] = mapped_column(BigInteger)  # SOL that left (buy) or arrived (sell), fees included
    fee_lamports: Mapped[int | None] = mapped_column(BigInteger)
    slot: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    confirmed_at: Mapped[datetime | None]


class Position(Base):
    __tablename__ = "positions"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    wallet: Mapped[str] = mapped_column(String(44))
    mint: Mapped[str] = mapped_column(String(44))
    symbol: Mapped[str] = mapped_column(String(32))
    decimals: Mapped[int]
    status: Mapped[str] = mapped_column(String(8), default="open", index=True)
    tokens: Mapped[Decimal] = mapped_column(Raw)
    bought_tokens: Mapped[Decimal] = mapped_column(Raw)
    cost_lamports: Mapped[int] = mapped_column(BigInteger)  # everything spent, fees included
    proceeds_lamports: Mapped[int] = mapped_column(BigInteger, default=0)
    entry_liquidity: Mapped[float | None] = mapped_column(Float)
    value_lamports: Mapped[int | None] = mapped_column(BigInteger)
    value_at: Mapped[datetime | None]
    peak_gain_pct: Mapped[float] = mapped_column(Float, default=0.0)
    exits: Mapped[dict[str, Any]]  # exit rules at entry, editable
    done_steps: Mapped[list[Any]] = mapped_column(default=list)
    opened_at: Mapped[datetime] = mapped_column(default=now)
    closed_at: Mapped[datetime | None]
    close_reason: Mapped[str | None] = mapped_column(String(200))
    __table_args__ = (Index("uq_position_open", "customer_id", "wallet", "mint", unique=True, postgresql_where=sql("status = 'open'")),)


class WatchItem(Base):
    __tablename__ = "watchlist"
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True)
    mint: Mapped[str] = mapped_column(String(44), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(default=now)


class AlertRule(Base):
    __tablename__ = "alert_rules"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    mint: Mapped[str] = mapped_column(String(44), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    metric: Mapped[str] = mapped_column(String(16))  # price, market_cap, liquidity, score
    above: Mapped[bool] = mapped_column(Boolean)
    value: Mapped[float] = mapped_column(Float)
    active: Mapped[bool] = mapped_column(default=True)
    fired_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=now)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = _id()
    customer_id: Mapped[uuid.UUID] = _customer()
    kind: Mapped[str] = mapped_column(String(20))
    dedupe: Mapped[str] = mapped_column(String(140))
    text: Mapped[str] = mapped_column(Text)
    buttons: Mapped[list[Any]] = mapped_column(default=list)
    created_at: Mapped[datetime] = mapped_column(default=now, index=True)
    sent_at: Mapped[datetime | None]
    attempts: Mapped[int] = mapped_column(default=0)
    failed: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (
        UniqueConstraint("customer_id", "dedupe"),
        Index("ix_notifications_open", "created_at", postgresql_where=sql("sent_at IS NULL AND NOT failed")),
    )


class Audit(Base):
    """Append-only record of everything that touches money, access or configuration."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ts: Mapped[datetime] = mapped_column(default=now, index=True)
    actor: Mapped[str] = mapped_column(String(60))
    customer_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    action: Mapped[str] = mapped_column(String(60), index=True)
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)


class ErrorLog(Base):
    __tablename__ = "error_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ts: Mapped[datetime] = mapped_column(default=now, index=True)
    component: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)


class Flag(Base):
    """Platform-wide switches and admin configuration, for example trading_halt and flagged_wallets."""

    __tablename__ = "flags"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict[str, Any]]
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


__all__ = [c.__name__ for c in Base.__subclasses__()] + ["Base"]
