"""Everything that runs without a person: scanning, watching positions, trading, predictions, messages, subscriptions, training.

Several workers may run at the same time. Each job takes a lock in Redis, so only one of them does it."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta

from sqlalchemy import select, update

from . import audit, log, notifications
from .ai import ledger
from .cache import lock, redis
from .clock import now
from .config import settings
from .core import Core
from .db import session
from .licensing import service as licensing
from .licensing.plans import ensure_plans
from .market import service as market
from .models import AlertRule, Customer, Subscription, Token, TradingProfile
from .providers.http import BACKGROUND, lane
from .telegram.api import Telegram, TelegramError
from .telegram.bot import opportunity
from .telegram.screens import usd
from .trading import positions
from .trading.engine import esc

logger = logging.getLogger("reportintel.worker")


async def opportunities() -> int:
    """Tells subscribers about new strong tokens, once per token and day."""
    async with session() as s:
        tokens = (
            (
                await s.execute(
                    select(Token)
                    .where(Token.score >= 75, Token.analysis_at > now() - timedelta(minutes=5), Token.security["risk"].as_integer() < 50)
                    .order_by(Token.score.desc())
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        if not tokens:
            return 0
        people = (
            (
                await s.execute(
                    select(Customer)
                    .join(Subscription, Subscription.customer_id == Customer.id)
                    .where(Subscription.status == "active", Subscription.expires_at > now(), Customer.risk_accepted_at.is_not(None))
                )
            )
            .scalars()
            .all()
        )
    n = 0
    for c in people:
        for t in tokens:
            if t.score is not None and t.score >= float((c.prefs or {}).get("min_alert_score", 75)):
                n += await notifications.queue(c.id, "opportunity", f"opp:{t.mint}:{now():%Y%m%d}", *opportunity(t))
    return n


async def alert_rules() -> int:
    async with session() as s:
        rows = (
            await s.execute(
                select(AlertRule, Token)
                .join(Token, Token.mint == AlertRule.mint)
                .where(AlertRule.active, Token.last_seen > now() - timedelta(minutes=10))
            )
        ).all()
    n = 0
    for r, t in rows:
        value = t.score if r.metric == "score" else t.market.get(r.metric)
        if value is None or not (value >= r.value if r.above else value <= r.value):
            continue
        async with session() as s:
            (await s.execute(update(AlertRule).where(AlertRule.id == r.id).values(active=False, fired_at=now())))
        shown = f"{value:.0f}" if r.metric == "score" else usd(value)
        n += await notifications.queue(
            r.customer_id,
            "alert",
            f"rule:{r.id}",
            f"🔔 <b>${esc(t.symbol)}</b>: {r.metric.replace('_', ' ')} is {shown}\nYour rule: "
            f"{'above' if r.above else 'below'} {r.value:g}. The rule is now off.",
            [[("📊 Full Analysis", f"t:{t.mint}")]],
        )
    return n


async def subscriptions() -> int:
    async with session() as s:
        expired = await licensing.expire_due(s)
        soon = (
            (await s.execute(select(Subscription).where(Subscription.status == "active", Subscription.expires_at < now() + timedelta(days=7))))
            .scalars()
            .all()
        )
        ending = (await s.execute(select(TradingProfile).where(TradingProfile.mandate_expires < now() + timedelta(days=2)))).scalars().all()
    for cid in expired:
        await notifications.queue(
            cid,
            "subscription",
            f"expired:{cid}:{now():%Y%m%d}",
            "💎 <b>Your subscription has expired</b>\n\nNew purchases are paused. Exit rules of open positions keep working, and you can sell and withdraw at any time.",
            [[("🔁 Renew Subscription", "plans")]],
        )
    for sub in soon:
        days = (sub.expires_at - now()).total_seconds() / 86400
        step = 1 if days <= 1 else 3 if days <= 3 else 7
        await notifications.queue(
            sub.customer_id,
            "subscription",
            f"soon:{sub.key_id}:{step}",
            f"💎 Your {sub.plan_code} subscription ends on {sub.expires_at:%d %B %Y}.",
            [[("🔁 Renew Subscription", "plans")]],
        )
    for p in ending:
        over = p.mandate_expires is not None and p.mandate_expires < now()
        await notifications.queue(
            p.customer_id,
            "security",
            f"mandate:{p.mandate_expires}:{over}",
            "✍️ <b>Your trading authorisation "
            + ("has expired" if over else "ends within two days")
            + "</b>\n\nWithout it the signer refuses every trade, also a stop-loss. Please sign a new one.",
            [[("✍️ Sign again", "dash:/wallet")]],
        )
    return len(expired)


async def deliver(tg: Telegram) -> int:
    n = 0
    if not settings().telegram_token:
        return n  # nothing can be sent yet; the messages wait
    for note, chat in await notifications.pending():
        try:
            await tg.send(chat, note.text, note.buttons)
            await notifications.mark(note.id, True)
            n += 1
        except TelegramError as e:
            await notifications.mark(note.id, False, final=e.code in (400, 403))  # blocked the bot, or the text is not valid
        await asyncio.sleep(0.04)  # Telegram allows about 30 messages per second
    return n


async def every(name: str, seconds: float, job: Callable[[], Awaitable[object]]) -> None:
    while True:
        try:
            async with lock(f"job:{name}") as mine:
                if mine:
                    await job()
                    await redis().hset("jobs", name, int(now().timestamp()))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await audit.report_error(name, e)
        await redis().set("beat:worker", 1, ex=180)
        await asyncio.sleep(seconds)


async def train() -> None:
    async with session() as s:
        report = await ledger.train(s)
    logger.info("training", extra={"ctx": report})


async def nightly() -> None:
    async with session() as s:
        await market.cleanup(s)
        broken = await ledger.verify_chain(s)
    if broken is not None:
        await audit.report_error("ledger", RuntimeError(f"prediction {broken} does not match its hash"))


async def main() -> None:
    log.setup(settings().log_level)
    core, tg = Core(), Telegram()
    async with session() as s:
        await ensure_plans(s)

    async def scan() -> None:
        with lane(BACKGROUND):
            await market.scan(core.hub)
        await alert_rules()
        await opportunities()

    async def resolve() -> None:
        with lane(BACKGROUND):
            await market.resolve_predictions(core.hub)

    await core.engine.recover()
    await asyncio.gather(
        every("scan", settings().scan_interval_s, scan),
        every("trade", 10, lambda: positions.auto_trade(core.engine)),
        every("positions", settings().position_interval_s, lambda: positions.monitor(core.engine)),
        every("recover", 30, core.engine.recover),
        every("predictions", 60, resolve),
        every("messages", 1, lambda: deliver(tg)),
        every("subscriptions", 60, subscriptions),
        every("training", 6 * 3600, train),
        every("nightly", 12 * 3600, nightly),
    )


def run() -> None:
    asyncio.run(main())
