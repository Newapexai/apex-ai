"""Life of an order: created, signed, submitted, then confirmed, failed or expired.

Two rules make it safe to crash at any moment. The signed transaction is stored before it is sent, so after a restart the engine knows
what may be on its way. And an order counts as done only when the blockchain says so; amounts come from the confirmed transaction."""

import asyncio
import functools
import logging
import uuid
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import audit
from ..cache import lock, publish
from ..clock import now
from ..config import settings
from ..db import session
from ..errors import AppError, NotAllowed, Unavailable
from ..licensing import service as licensing
from ..models import Flag, Order, Position, Token, TradingProfile, Wallet
from ..providers.http import TRADE, lane
from ..providers.hub import Hub
from ..providers.jupiter import SwapPlan
from ..providers.models import TokenMarket
from ..providers.rpc import TOKEN_PROGRAM, WSOL, RpcError
from . import chain
from .entry import Budget, size
from .settings import TradingSettings, preset
from .signer_client import SignerClient

log = logging.getLogger("reportintel.trading")
OPEN = ("created", "signed", "submitted")
Notify = Callable[[uuid.UUID, str, str, str, list[Any]], Awaitable[None]]


@dataclass
class Prepared:
    plan: SwapPlan
    tx: str
    last_valid_height: int
    token_program: str


async def profile(s: AsyncSession, customer_id: uuid.UUID, for_update: bool = False) -> TradingProfile:
    p = await s.get(TradingProfile, customer_id, with_for_update=for_update)
    if p is None:
        p = TradingProfile(customer_id=customer_id, preset="conservative", params=preset("conservative").model_dump())
        s.add(p)
        await s.flush()
    return p


async def wallet_of(s: AsyncSession, customer_id: uuid.UUID, kind: str) -> Wallet | None:
    return (
        await s.execute(select(Wallet).where(Wallet.customer_id == customer_id, Wallet.kind == kind, Wallet.disconnected_at.is_(None)))
    ).scalar_one_or_none()


async def halted(s: AsyncSession) -> bool:
    f = await s.get(Flag, "trading_halt")
    return bool(f and f.value.get("on"))


async def budget(s: AsyncSession, customer_id: uuid.UUID, balance: int) -> Budget:
    day = now() - timedelta(hours=24)
    spent = await s.scalar(
        select(func.coalesce(func.sum(Order.amount_in), 0)).where(
            Order.customer_id == customer_id,
            Order.side == "buy",
            Order.origin != "phantom",
            Order.created_at > day,
            Order.status.in_((*OPEN, "confirmed")),
        )
    )
    pos = (await s.execute(select(Position).where(Position.customer_id == customer_id, Position.status == "open"))).scalars().all()
    pending = (await s.execute(select(Order).where(Order.customer_id == customer_id, Order.side == "buy", Order.status.in_(OPEN)))).scalars().all()
    held = sum(int(p.cost_lamports * p.tokens / p.bought_tokens) for p in pos if p.bought_tokens)
    known = {p.mint for p in pos}
    access = await licensing.access(s, customer_id)
    return Budget(
        balance=balance,
        spent_24h=int(spent or 0),
        exposure=held + sum(int(o.amount_in) for o in pending),
        open_positions=len(pos) + len({o.mint for o in pending} - known),
        plan_positions=access.limit("max_positions"),
    )


def first[**P, R](f: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
    """Requests of this method go before those of customers who look around and of the scanner."""

    @functools.wraps(f)
    async def run(*a: P.args, **k: P.kwargs) -> R:
        with lane(TRADE):
            return await f(*a, **k)

    return run


class Engine:
    def __init__(self, hub: Hub, signer: SignerClient, notify: Notify):
        self.hub, self.signer, self.notify = hub, signer, notify
        self.poll_s = 1.5
        self.running: set[asyncio.Task[Any]] = set()

    def background(self, job: Coroutine[Any, Any, Any]) -> None:
        """Carries a trade out beside the watching loop, so that one slow transaction never delays another customer's stop-loss."""

        async def guarded() -> None:
            try:
                await job
            except Exception as e:
                await audit.report_error("trading", e)

        task = asyncio.create_task(guarded())
        self.running.add(task)
        task.add_done_callback(self.running.discard)

    async def drain(self) -> None:
        while self.running:
            await asyncio.gather(*self.running)

    async def tell(self, customer_id: uuid.UUID, kind: str, dedupe: str, text: str, buttons: list[Any]) -> None:
        """A message that cannot be stored must not disturb the booking of a trade."""
        try:
            await self.notify(customer_id, kind, dedupe, text, buttons)
        except Exception as e:
            await audit.report_error("notifications", e)

    # Opening orders

    @first
    async def buy(self, customer_id: uuid.UUID, mint: str, reason: str, origin: str, key: str, lamports: int | None = None) -> Order | None:
        """Creates and carries out a purchase from the trading wallet. Returns None when this key was already used."""
        async with session() as s:
            wallet = await wallet_of(s, customer_id, "trading")
            if wallet is None:
                raise AppError("You have no trading wallet yet. Open the dashboard to create one.")
        balance = await self.hub.rpc.balance(wallet.address)
        async with session() as s:
            if await s.scalar(select(Order.id).where(Order.idempotency_key == key)):
                return None
            prof = await profile(s, customer_id, for_update=True)  # serialises all orders of one customer
            (await licensing.access(s, customer_id)).need("auto_trading")
            if await halted(s):
                raise NotAllowed("Trading is stopped for the whole platform at the moment.")
            if prof.emergency_stop:
                raise NotAllowed("Your emergency stop is active. Switch it off in the trading settings first.")
            t = TradingSettings(**prof.params)
            amount, why = size(t, await budget(s, customer_id, balance), settings().global_max_trade_sol, lamports)
            if why:
                raise AppError(f"No purchase: {why}.")
            token = await s.get(Token, mint)
            if token is None:
                raise AppError("Please analyse this token first.")
            order = Order(
                customer_id=customer_id,
                idempotency_key=key,
                wallet=wallet.address,
                side="buy",
                mint=mint,
                symbol=token.symbol,
                origin=origin,
                reason=reason[:200],
                amount_in=Decimal(amount),
                slippage_bps=t.max_slippage_bps,
                status="created",
            )
            s.add(order)
            await s.flush()
            audit.record(s, origin, "order.created", customer_id, order=str(order.id), side="buy", mint=mint, lamports=amount, reason=reason)
        return await self.execute(order.id, t, max_impact=t.max_price_impact_pct)

    @first
    async def sell(
        self,
        position_id: uuid.UUID,
        pct: float,
        reason: str,
        origin: str,
        key: str,
        urgent: bool = False,
        customer_id: uuid.UUID | None = None,
        step: int | None = None,
    ) -> Order | None:
        """Sells a share of a position. Needs no subscription: nobody may be locked into a position."""
        async with session() as s:
            pos = await s.get(Position, position_id)
            if pos is None or (customer_id and pos.customer_id != customer_id):
                raise AppError("This position does not exist.", 404)
            if pos.status != "open":
                raise AppError("This position is already closed.")
            trading = await wallet_of(s, pos.customer_id, "trading")
            if trading is None or trading.address != pos.wallet:
                raise AppError("These tokens are in your own wallet. Only you can sell them: open the position in the dashboard and sign in Phantom.")
        held = await self.hub.rpc.token_balance(pos.wallet, pos.mint)
        async with session() as s:
            if await s.scalar(select(Order.id).where(Order.idempotency_key == key)):
                return None
            prof = await profile(s, pos.customer_id, for_update=True)
            t = TradingSettings(**prof.params)
            pos = await s.get_one(Position, position_id, with_for_update=True)
            if pos.status != "open":
                return None
            if await s.scalar(select(Order.id).where(Order.position_id == pos.id, Order.side == "sell", Order.status.in_(OPEN))):
                raise AppError("A sale of this position is already running.")
            if held <= 0:
                pos.status, pos.closed_at, pos.close_reason = "closed", now(), "The tokens are no longer in the trading wallet"
                audit.record(s, "system", "position.gone", pos.customer_id, position=str(pos.id))
                return None
            pos.tokens = min(pos.tokens, Decimal(held))
            amount = held if pct >= 99.99 and held <= pos.tokens * Decimal("1.001") else int(pos.tokens * Decimal(str(min(pct, 100))) / 100)
            if amount <= 0:
                raise AppError("This part is too small to sell.")
            order = Order(
                customer_id=pos.customer_id,
                idempotency_key=key,
                position_id=pos.id,
                wallet=pos.wallet,
                side="sell",
                mint=pos.mint,
                symbol=pos.symbol,
                origin=origin,
                reason=reason[:200],
                amount_in=Decimal(amount),
                slippage_bps=t.max_slippage_bps,
                step=step,
                status="created",
            )
            s.add(order)
            await s.flush()
            audit.record(s, origin, "order.created", pos.customer_id, order=str(order.id), side="sell", mint=pos.mint, raw=amount, reason=reason)
        # A protective sale must get out, so only the customer's slippage limit applies to it, not the limit on price impact.
        return await self.execute(
            order.id, t, max_impact=None if urgent or origin == "manual" else max(t.max_price_impact_pct, 5), whole=amount == held
        )

    # Carrying out

    async def quote(self, side: str, mint: str, amount: int, slippage_bps: int, wallet: str) -> SwapPlan:
        a, b = (WSOL, mint) if side == "buy" else (mint, WSOL)
        return await self.hub.jupiter.swap(a, b, amount, slippage_bps, wallet)

    async def prepare(
        self, side: str, mint: str, amount: int, t: TradingSettings, wallet: str, max_impact: float | None, close: bool = False
    ) -> Prepared:
        """Quote, limits, transaction. Used for the trading wallet and for transactions that Phantom signs."""
        account = await self.hub.rpc.account(mint)
        if account is None:
            raise AppError("This token does not exist on the blockchain.")
        program = account["owner"]
        plan = await self.quote(side, mint, amount, t.max_slippage_bps, wallet)
        if max_impact is not None:
            if plan.price_impact_pct is None:
                raise AppError("The price impact is unknown, so the trade was not made.")
            if plan.price_impact_pct > max_impact:
                raise AppError(f"The price impact would be {plan.price_impact_pct:.1f}%, your maximum is {max_impact:g}%.")
        ixs = [chain.from_json(i) for i in plan.instructions]
        if close and program == TOKEN_PROGRAM:
            ixs.append(chain.close_account(chain.ata(wallet, mint, program), wallet, program))
        blockhash, height = await self.hub.rpc.latest_blockhash()
        draft = chain.unsigned(wallet, ixs, plan.lookup_tables, blockhash, chain.MAX_UNITS, 0)
        sim = await self.hub.rpc.simulate(draft, [wallet])
        if sim.get("err"):
            raise AppError(f"The trade would fail on the blockchain and was not sent ({_reason(sim)}).")
        units = min(chain.MAX_UNITS, int(sim.get("unitsConsumed") or 400_000) * 5 // 4 + 5_000)
        price = min(await self._unit_price(), t.max_priority_lamports * 1_000_000 // units)
        return Prepared(plan, chain.unsigned(wallet, ixs, plan.lookup_tables, blockhash, units, price), height, program)

    async def _unit_price(self) -> int:
        try:
            fees = sorted(f["prioritizationFee"] for f in await self.hub.rpc.call("getRecentPrioritizationFees", []) if f["prioritizationFee"])
        except (AppError, KeyError, TypeError):
            fees = []
        return max(50_000, fees[len(fees) * 3 // 4]) if fees else 100_000

    async def execute(self, order_id: uuid.UUID, t: TradingSettings, max_impact: float | None, whole: bool = False) -> Order:
        async with session() as s:
            o = await s.get_one(Order, order_id)
        try:
            p = await self.prepare(o.side, o.mint, int(o.amount_in), t, o.wallet, max_impact, close=whole)
            signed = await self.signer.call(
                "/swap",
                address=o.wallet,
                side=o.side,
                mint=o.mint,
                token_program=p.token_program,
                amount_in=int(o.amount_in),
                min_out=p.plan.min_out,
                tx=p.tx,
                last_valid_height=p.last_valid_height,
            )
        except Exception as e:
            # Nothing was sent, so this end is certain.
            message = e.message if isinstance(e, AppError) else "An unexpected error occurred. Nothing was sent."
            o = await self._finish(order_id, "rejected", error=message)
            if not isinstance(e, AppError):
                await audit.report_error("trading", e)
            return o
        async with session() as s:
            o = await s.get_one(Order, order_id, with_for_update=True)
            o.status, o.signature, o.signed_tx, o.last_valid_height = "signed", signed["signature"], signed["tx"], p.last_valid_height
            o.quoted_out, o.min_out, o.price_impact_pct = Decimal(p.plan.out), Decimal(p.plan.min_out), p.plan.price_impact_pct
        return await self.settle(order_id)

    @first
    async def settle(self, order_id: uuid.UUID) -> Order:
        """Sends the stored transaction until the blockchain has it or can no longer accept it. Sending the same signed transaction
        again is harmless: it can be carried out only once."""
        async with lock(f"settle:{order_id}") as mine:
            async with session() as s:
                o = await s.get_one(Order, order_id)
            if not mine or o.status not in ("signed", "submitted") or not o.signature:
                return o
            errors = 0
            while True:
                try:
                    status = await self.hub.rpc.status(o.signature)
                    if status and status.get("err"):
                        return await self._finish(order_id, "failed", error=f"The blockchain rejected the transaction ({_err(status['err'])}).")
                    if status and status.get("confirmationStatus") in ("confirmed", "finalized"):
                        tx = await self.hub.rpc.transaction(o.signature)
                        if tx:
                            return await self._confirm(order_id, tx)
                    elif status is None:
                        if await self.hub.rpc.block_height() > (o.last_valid_height or 0) + 5:
                            # Asked once more after the last possible block, so that a late arrival is not missed.
                            if await self.hub.rpc.status(o.signature) is None:
                                return await self._finish(
                                    order_id, "expired", error="The network did not take the transaction in time. Nothing was traded."
                                )
                            continue
                        if o.signed_tx:
                            await self._send(o)
                    errors = 0
                except Unavailable:
                    errors += 1
                    if errors > 20:
                        log.warning("order stays open, will be settled later", extra={"ctx": {"order": str(order_id)}})
                        return o
                await asyncio.sleep(self.poll_s)

    async def _send(self, o: Order) -> None:
        try:
            await self.hub.rpc.send(o.signed_tx or "")
        except RpcError as e:
            log.info("send refused", extra={"ctx": {"order": str(o.id), "error": e.message}})  # the status decides, not this answer
        if o.status == "signed":
            async with session() as s:
                (await s.get_one(Order, o.id)).status = "submitted"
            o.status = "submitted"

    async def _finish(self, order_id: uuid.UUID, status: str, error: str) -> Order:
        async with session() as s:
            o = await s.get_one(Order, order_id, with_for_update=True)
            if o.status not in OPEN:
                return o
            o.status, o.error, o.signed_tx = status, error[:300], None
            audit.record(s, "system", f"order.{status}", o.customer_id, order=str(o.id), error=error[:300])
        if o.side == "buy" and o.signature and o.origin != "phantom":
            try:
                await self.signer.call("/release", value=o.signature)
            except AppError:
                log.info("daily allowance not released yet", extra={"ctx": {"order": str(o.id)}})
        await publish(f"customer:{o.customer_id}", {"type": "order", "id": o.id, "status": status})
        if o.origin == "auto" and o.side == "buy" and status == "rejected":
            return o  # an idea that did not pass the last check is no news
        verb = "Purchase" if o.side == "buy" else "Sale"
        # An automatic sale is tried again and again. One message per hour is enough for that.
        dedupe = f"autofail:{o.position_id}:{now():%Y%m%d%H}" if o.origin == "auto" and o.side == "sell" else f"order:{o.id}:{status}"
        await self.tell(
            o.customer_id, "failed", dedupe, f"❌ <b>{verb} of ${esc(o.symbol)} not completed</b>\n{esc(error)}", [[("📜 Trade history", "history")]]
        )
        return o

    async def _confirm(self, order_id: uuid.UUID, tx: dict[str, Any]) -> Order:
        async with session() as s:
            o = await s.get_one(Order, order_id, with_for_update=True)
            if o.status not in OPEN:
                return o  # already booked by somebody else
            fill = chain.read_fill(tx, o.wallet, o.mint)
            good = tx["meta"].get("err") is None and (fill.tokens > 0 if o.side == "buy" else fill.tokens < 0)
            o.slot, o.fee_lamports, o.confirmed_at, o.signed_tx = fill.slot, fill.fee, now(), None
            o.filled_tokens, o.filled_lamports = Decimal(abs(fill.tokens)), abs(fill.lamports) if o.side == "buy" else fill.lamports
            o.status = "confirmed" if good else "failed"
            if not good:
                o.error = "The transaction is on the blockchain, but it did not move the token."
                pos = None
            else:
                pos = await self._book(s, o, fill.decimals)
            audit.record(
                s,
                "blockchain",
                f"order.{o.status}",
                o.customer_id,
                order=str(o.id),
                signature=o.signature,
                tokens=str(o.filled_tokens),
                lamports=o.filled_lamports,
                slot=o.slot,
            )
        if good:
            await self.tell(o.customer_id, "trade", f"order:{o.id}:confirmed", _receipt(o, pos), [[("📈 Positions", "positions")]])
        await publish(f"customer:{o.customer_id}", {"type": "order", "id": o.id, "status": o.status})
        return o

    async def _book(self, s: AsyncSession, o: Order, decimals: int | None) -> Position | None:
        tokens, lamports = o.filled_tokens or Decimal(0), o.filled_lamports or 0
        q = select(Position).where(
            Position.customer_id == o.customer_id, Position.wallet == o.wallet, Position.mint == o.mint, Position.status == "open"
        )
        pos = (await s.execute(q.with_for_update())).scalar_one_or_none()
        token = await s.get(Token, o.mint)
        if o.side == "buy":
            if pos is None:
                prof = await profile(s, o.customer_id)
                market = TokenMarket(**token.market) if token and token.market else None
                pos = Position(
                    id=uuid.uuid4(),
                    customer_id=o.customer_id,
                    wallet=o.wallet,
                    mint=o.mint,
                    symbol=o.symbol,
                    decimals=decimals or 0,
                    tokens=Decimal(0),
                    bought_tokens=Decimal(0),
                    cost_lamports=0,
                    proceeds_lamports=0,
                    peak_gain_pct=0.0,
                    done_steps=[],
                    entry_liquidity=market.liquidity if market else None,
                    exits=TradingSettings(**prof.params).exits.model_dump(),
                )
                s.add(pos)
            pos.tokens += tokens
            pos.bought_tokens += tokens
            pos.cost_lamports += lamports
            o.position_id = pos.id
        elif pos is not None:
            pos.tokens = max(Decimal(0), pos.tokens - tokens)
            pos.proceeds_lamports += lamports
            o.position_id = pos.id
            if o.step is not None:
                pos.done_steps = sorted({*pos.done_steps, o.step})
            if pos.tokens <= pos.bought_tokens / 1000:  # dust that no market would take
                pos.status, pos.closed_at, pos.close_reason, pos.value_lamports = "closed", now(), o.reason, 0
        await s.flush()
        return pos

    @first
    async def recover(self) -> int:
        """After a restart, and regularly: finishes what was left open."""
        async with session() as s:
            stale = (
                (
                    await s.execute(
                        select(Order).where(Order.status == "created", Order.origin != "phantom", Order.created_at < now() - timedelta(minutes=3))
                    )
                )
                .scalars()
                .all()
            )
            running = (
                (await s.execute(select(Order.id).where(Order.status.in_(("signed", "submitted")), Order.created_at < now() - timedelta(seconds=20))))
                .scalars()
                .all()
            )
            abandoned = (
                (
                    await s.execute(
                        select(Order).where(Order.status == "created", Order.origin == "phantom", Order.created_at < now() - timedelta(minutes=5))
                    )
                )
                .scalars()
                .all()
            )
        for o in stale:
            await self._finish(o.id, "rejected", "The order was interrupted before it was signed. Nothing was sent.")
        for o in abandoned:
            async with session() as s:
                row = await s.get_one(Order, o.id, with_for_update=True)
                if row.status == "created":
                    row.status, row.error = "expired", "Not signed in Phantom."
        await asyncio.gather(*(self.settle(i) for i in running))
        return len(stale) + len(running)

    # Trades that the customer signs in Phantom. The platform only prepares and checks them.

    async def phantom_prepare(self, customer_id: uuid.UUID, side: str, mint: str, amount: int) -> tuple[Order, Prepared]:
        async with session() as s:
            wallet = await wallet_of(s, customer_id, "external")
            if wallet is None:
                raise AppError("Please connect Phantom first.")
            t = TradingSettings(**(await profile(s, customer_id)).params)
            token = await s.get(Token, mint)
            if token is None:
                raise AppError("Please analyse this token first.")
        p = await self.prepare(side, mint, amount, t, wallet.address, t.max_price_impact_pct)
        async with session() as s:
            o = Order(
                customer_id=customer_id,
                idempotency_key=f"phantom:{uuid.uuid4()}",
                wallet=wallet.address,
                side=side,
                mint=mint,
                symbol=token.symbol,
                origin="phantom",
                reason="Signed in Phantom",
                amount_in=Decimal(amount),
                quoted_out=Decimal(p.plan.out),
                min_out=Decimal(p.plan.min_out),
                price_impact_pct=p.plan.price_impact_pct,
                slippage_bps=t.max_slippage_bps,
                last_valid_height=p.last_valid_height,
                status="created",
            )
            s.add(o)
        return o, p

    async def phantom_submitted(self, customer_id: uuid.UUID, order_id: uuid.UUID, signature: str) -> Order:
        async with session() as s:
            o = await s.get(Order, order_id, with_for_update=True)
            if o is None or o.customer_id != customer_id or o.origin != "phantom" or o.status != "created":
                raise AppError("This order does not exist.", 404)
            if await s.scalar(select(Order.id).where(Order.signature == signature)):
                raise AppError("This transaction was already recorded.")
            o.signature, o.status = signature, "submitted"
        return o


def esc(x: Any) -> str:
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _err(e: Any) -> str:
    text = str(e)
    return "slippage limit exceeded" if "6001" in text else "not enough SOL" if "Insufficient" in text else text[:120]


def _reason(sim: dict[str, Any]) -> str:
    logs = " ".join(sim.get("logs") or [])
    return "not enough SOL" if "insufficient lamports" in logs else "slippage limit exceeded" if "0x1771" in logs else _err(sim["err"])


def _receipt(o: Order, pos: Position | None) -> str:
    sol, link = (o.filled_lamports or 0) / 1e9, f'<a href="https://solscan.io/tx/{o.signature}">Transaction</a>'
    n = float(o.filled_tokens or 0) / 10 ** (pos.decimals if pos else 0)
    if o.side == "buy":
        return f"✅ <b>Bought ${esc(o.symbol)}</b>\n{n:,.4g} tokens for {sol:.4f} SOL, fees included\nReason: {esc(o.reason)}\n{link} confirmed in slot {o.slot}"
    out = f"✅ <b>Sold ${esc(o.symbol)}</b>\n{n:,.4g} tokens for {sol:.4f} SOL after fees\nReason: {esc(o.reason)}\n"
    if pos and pos.status == "closed" and pos.cost_lamports:
        pnl = pos.proceeds_lamports - pos.cost_lamports
        out += f"Position closed: {pnl / 1e9:+.4f} SOL ({100 * pnl / pos.cost_lamports:+.1f}%)\n"
    return out + f"{link} confirmed in slot {o.slot}"
