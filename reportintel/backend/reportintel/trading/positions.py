"""Watches open positions, sells when a rule applies, and opens new ones for customers who switched that on."""

import logging
import uuid
from datetime import timedelta

from sqlalchemy import select

from .. import audit
from ..cache import lock, publish, redis
from ..clock import now
from ..db import session
from ..errors import AppError
from ..licensing import service as licensing
from ..market.service import SECURITY_FRESH, fresh_security
from ..models import Customer, Position, Token, TradingProfile, Wallet
from ..providers.http import TRADE, lane
from ..providers.models import TokenMarket
from ..providers.rpc import WSOL
from .engine import Engine, esc, halted
from .entry import refusals
from .exits import Exit, State, decide
from .settings import ExitRules, TradingSettings

log = logging.getLogger("reportintel.positions")


def value(p: Position, price: float, sol: float) -> int:
    """Lamports at the market price, before price impact."""
    return int(float(p.tokens) / 10**p.decimals * price / sol * 1e9)


def gain(p: Position, worth: int) -> float:
    cost = p.cost_lamports * float(p.tokens / p.bought_tokens) if p.bought_tokens else 0
    return 100 * (worth / cost - 1) if cost else 0.0


async def monitor(engine: Engine) -> int:
    """One round over all open positions."""
    async with session() as s:
        rows = (
            await s.execute(
                select(Position, Token, TradingProfile, Wallet.kind)
                .join(Token, Token.mint == Position.mint)
                .outerjoin(TradingProfile, TradingProfile.customer_id == Position.customer_id)
                .outerjoin(Wallet, (Wallet.address == Position.wallet) & Wallet.disconnected_at.is_(None))
                .where(Position.status == "open")
            )
        ).all()
        stopped = await halted(s)
    if not rows:
        return 0
    with lane(TRADE):
        prices = await engine.hub.jupiter.prices(list({WSOL, *(p.mint for p, *_ in rows)}))
    sol = prices.get(WSOL)
    if not sol:
        return 0
    for p, token, prof, kind in rows:
        price = prices.get(p.mint)
        if price is None:
            await _missing(engine, p)
            continue
        worth = value(p, price, sol)
        g = gain(p, worth)
        peak = max(p.peak_gain_pct, g)
        async with session() as s:
            row = await s.get_one(Position, p.id, with_for_update=True)
            if row.status != "open":
                continue
            row.value_lamports, row.value_at, row.peak_gain_pct = worth, now(), peak
        await publish(f"customer:{p.customer_id}", {"type": "position", "id": p.id, "value": worth, "gain": round(g, 2)})
        m = TokenMarket(**token.market)
        recent = token.last_seen > now() - timedelta(minutes=10)
        report = fresh_security(token)
        x = decide(
            ExitRules(**p.exits),
            State(
                gain_pct=g,
                peak_gain_pct=peak,
                held_min=(now() - p.opened_at).total_seconds() / 60,
                done_steps=tuple(p.done_steps),
                score=token.score if token.analysis_at and token.analysis_at > now() - SECURITY_FRESH else None,
                liquidity=m.liquidity if recent else None,
                entry_liquidity=p.entry_liquidity,
                blockers=tuple(report.blockers) if report else (),
            ),
        )
        if x is None:
            continue
        if kind != "trading" or stopped or (prof and prof.emergency_stop):
            why = "It is in your own wallet, so only you can sell it." if kind != "trading" else "Automatic trading is stopped, so nothing was sold."
            await engine.tell(
                p.customer_id,
                "exit",
                f"exit:{p.id}:{x.step}:{x.reason[:12]}:{now():%Y%m%d}",
                f"🔔 <b>Exit signal for ${esc(p.symbol)}</b>\n{esc(x.reason)}\nNow {g:+.1f}%. {why}",
                [[("📈 Positions", "positions")]],
            )
            continue
        if await redis().exists(f"exitwait:{p.id}"):
            continue
        engine.background(_exit(engine, p, x))
    return len(rows)


async def _exit(engine: Engine, p: Position, x: Exit) -> None:
    async with lock(f"exit:{p.id}") as mine:
        if not mine:
            return
        try:
            o = await engine.sell(p.id, x.sell_pct, x.reason, "auto", f"exit:{p.id}:{uuid.uuid4().hex[:12]}", urgent=x.urgent, step=x.step)
        except AppError as e:
            log.warning("exit not possible", extra={"ctx": {"position": str(p.id), "error": e.message}})
            return
        if o and o.status != "confirmed":
            fails = await redis().incr(f"exitfails:{p.id}")
            await redis().expire(f"exitfails:{p.id}", 3600)
            await redis().set(f"exitwait:{p.id}", 1, ex=min(300, 5 * 2 ** min(fails, 6)))


async def _missing(engine: Engine, p: Position) -> None:
    if p.value_at and p.value_at < now() - timedelta(minutes=10):
        await engine.tell(
            p.customer_id,
            "security",
            f"noprice:{p.id}:{now():%Y%m%d}",
            f"⚠️ <b>No price for ${esc(p.symbol)}</b>\nNo source has delivered a price for ten minutes. Automatic exits cannot work without one.",
            [[("📈 Positions", "positions")]],
        )


async def auto_trade(engine: Engine) -> int:
    """Offers the best analysed tokens to every customer whose automatic trading is on."""
    async with session() as s:
        if await halted(s):
            return 0
        fresh = now() - timedelta(minutes=3)
        tokens = (
            (
                await s.execute(
                    select(Token).where(Token.analysis_at > fresh, Token.last_seen > fresh, Token.score >= 50).order_by(Token.score.desc()).limit(50)
                )
            )
            .scalars()
            .all()
        )
        profiles = (
            await s.execute(
                select(TradingProfile, Customer)
                .join(Customer, Customer.id == TradingProfile.customer_id)
                .where(
                    TradingProfile.auto_enabled,
                    TradingProfile.emergency_stop.is_(False),
                    TradingProfile.mandate_expires > now(),
                    Customer.suspended.is_(False),
                )
            )
        ).all()
        ready = [(p, a) for p, _ in profiles if (a := await licensing.access(s, p.customer_id)).has("auto_trading")]
        open_mints: dict[uuid.UUID, set[str]] = {}
        for cid, mint in (await s.execute(select(Position.customer_id, Position.mint).where(Position.status == "open"))).all():
            open_mints.setdefault(cid, set()).add(mint)
    ready.sort(key=lambda x: not x[1].has("priority"))
    for prof, _ in ready:
        engine.background(_trade_for(engine, prof, list(tokens), open_mints.get(prof.customer_id, set())))
    return len(ready)


async def _trade_for(engine: Engine, prof: TradingProfile, tokens: list[Token], held: set[str]) -> None:
    async with lock(f"auto:{prof.customer_id}") as mine:
        if not mine:
            return
        t = TradingSettings(**prof.params)
        for token in tokens:
            if token.mint in held or await redis().exists(f"tried:{prof.customer_id}:{token.mint}"):
                continue
            a, report = token.analysis or {}, fresh_security(token)
            if report is None or refusals(t, TokenMarket(**token.market), report, token.score, a.get("p_up")):
                continue
            # One attempt per token and six hours, whatever its result, so that a loss is not repeated at once.
            await redis().set(f"tried:{prof.customer_id}:{token.mint}", 1, ex=6 * 3600)
            try:
                await engine.buy(
                    prof.customer_id,
                    token.mint,
                    f"AI score {token.score:.0f}, risk {report.risk}",
                    "auto",
                    f"auto:{prof.customer_id}:{token.mint}:{a.get('at')}",
                )
            except AppError as e:
                log.info("no automatic purchase", extra={"ctx": {"customer": str(prof.customer_id), "why": e.message}})
                return  # budget or authorisation: true for the next token too


async def sell_all(engine: Engine, customer_id: uuid.UUID) -> list[str]:
    async with session() as s:
        ids = (await s.execute(select(Position).where(Position.customer_id == customer_id, Position.status == "open"))).scalars().all()
    out = []
    for p in ids:
        try:
            o = await engine.sell(p.id, 100, "Sell all", "manual", f"all:{p.id}:{uuid.uuid4().hex[:12]}", customer_id=customer_id)
            out.append(f"${p.symbol}: " + ("sold" if o and o.status == "confirmed" else (o.error if o and o.error else "already closed")))
        except AppError as e:
            out.append(f"${p.symbol}: {e.message}")
    return out


async def emergency_stop(engine: Engine, customer_id: uuid.UUID, on: bool) -> None:
    async with session() as s:
        prof = await s.get(TradingProfile, customer_id, with_for_update=True)
        if prof is None:
            raise AppError("There is nothing to stop: you have not set up trading.")
        prof.emergency_stop = on
        if on:
            prof.auto_enabled = False
        audit.record(s, "customer", "emergency.on" if on else "emergency.off", customer_id)
