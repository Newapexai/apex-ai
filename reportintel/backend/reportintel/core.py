"""What bot, web API and worker share: the services, and the queries and actions behind every screen."""

import csv
import io
import json
import math
import secrets
import uuid
from datetime import timedelta
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import audit, identity, notifications
from .cache import rate_limit, redis
from .clock import now
from .config import settings
from .db import session
from .errors import AppError, NotAllowed, NotFound
from .licensing import service as licensing
from .market import service as market
from .models import AlertRule, Customer, Order, Position, Token, TradingProfile, WatchItem
from .providers.hub import Hub
from .providers.rpc import LAMPORTS
from .trading import positions
from .trading.engine import Engine, profile, wallet_of
from .trading.settings import PRESETS, TradingSettings, advanced_fields, preset
from .trading.signer_client import SignerClient
from .wallets import exceeds_mandate

FRESH = timedelta(minutes=30)
SORTS = {
    "score": Token.score.desc(),
    "new": Token.pool_created_at.desc(),
    "volume": Token.market["volume_1h"].as_float().desc(),
    "liquidity": Token.market["liquidity"].as_float().desc(),
    "change": Token.market["change_1h"].as_float().desc(),
}
FILTERS = {
    "min_liquidity": ("liquidity", 1),
    "min_market_cap": ("market_cap", 1),
    "max_market_cap": ("market_cap", -1),
    "min_volume_1h": ("volume_1h", 1),
    "min_change_1h": ("change_1h", 1),
    "min_holders": ("holders", 1),
}


class Core:
    def __init__(self, transport: Any = None, signer: SignerClient | None = None):
        self.hub = Hub(transport)
        self.signer = signer or SignerClient()
        self.engine = Engine(self.hub, self.signer, notifications.queue)

    async def close(self) -> None:
        await self.hub.close()
        await self.signer.close()

    # Market

    async def tokens(
        self, customer_id: uuid.UUID, kind: str, filters: dict[str, Any] | None = None, sort: str = "score", limit: int = 100
    ) -> list[Token]:
        """kind: scanner, trending, new, opportunities. Only tokens that a provider confirmed within the last 30 minutes."""
        async with session() as s:
            access = await licensing.access(s, customer_id)
            access.need("trending" if kind == "trending" else "scanner")
            q = select(Token).where(Token.last_seen > now() - FRESH)
            used = {k: v for k, v in (filters or {}).items() if v not in (None, "")}
            if used:
                access.need("filters")
            for name, value in used.items():
                if name == "min_score":
                    q = q.where(Token.score >= float(value))
                elif name == "max_risk":
                    q = q.where(Token.security["risk"].as_integer() <= int(value))
                elif name == "max_age_h":
                    q = q.where(Token.pool_created_at > now() - timedelta(hours=float(value)))
                elif name in FILTERS:
                    field, sign = FILTERS[name]
                    col = Token.market[field].as_float()
                    q = q.where(col >= float(value) if sign > 0 else col <= float(value))
                else:
                    raise AppError(f"Unknown filter: {name}")
            n = min(limit, access.limit("scan_rows"))
            if kind == "trending":
                order = [x for x in (await redis().get("trending") or "").split(",") if x]
                rows = {t.mint: t for t in (await s.execute(q.where(Token.mint.in_(order)))).scalars()}
                return [rows[m] for m in order if m in rows][:n]
            if kind == "new":
                q, sort = q.where(Token.pool_created_at.is_not(None)), "new"
            if kind == "opportunities":
                q = q.where(Token.score >= 65, Token.security.is_not(None), Token.security["risk"].as_integer() < 50)
            return list((await s.execute(q.order_by(SORTS.get(sort, SORTS["score"]).nulls_last()).limit(n))).scalars())

    async def analyse(self, customer_id: uuid.UUID, mint: str) -> Token:
        async with session() as s:
            (await licensing.access(s, customer_id)).need("analysis")
            t = await s.get(Token, mint)
            if t and t.security and t.analysis_at and t.analysis_at > now() - timedelta(seconds=90) and market.fresh_security(t):
                return t
        await rate_limit(f"analyse:{customer_id}", 20, 60)
        return await market.analyse_now(self.hub, mint)

    # Watchlist and alert rules

    async def watchlist(self, customer_id: uuid.UUID) -> list[tuple[WatchItem, Token | None]]:
        async with session() as s:
            q = select(WatchItem, Token).outerjoin(Token, Token.mint == WatchItem.mint).where(WatchItem.customer_id == customer_id)
            return [(w, t) for w, t in (await s.execute(q.order_by(WatchItem.added_at.desc()))).all()]

    async def watch(self, customer_id: uuid.UUID, mint: str, on: bool) -> None:
        async with session() as s:
            if not on:
                await s.execute(delete(WatchItem).where(WatchItem.customer_id == customer_id, WatchItem.mint == mint))
                return
            access = await licensing.access(s, customer_id)
            access.need("watchlist")
            await s.get(Customer, customer_id, with_for_update=True)
            if await s.get(WatchItem, (customer_id, mint)):
                return
            if await s.get(Token, mint) is None:
                raise NotFound("Please analyse this token first.")
            n = await s.scalar(select(func.count()).select_from(WatchItem).where(WatchItem.customer_id == customer_id)) or 0
            if n >= access.limit("watchlist"):
                raise NotAllowed(f"Your plan allows {access.limit('watchlist')} tokens on the watchlist.")
            s.add(WatchItem(customer_id=customer_id, mint=mint))

    async def add_rule(self, customer_id: uuid.UUID, mint: str, metric: str, above: bool, value: float) -> AlertRule:
        if metric not in ("price", "market_cap", "liquidity", "score") or not 0 < value < 1e15:
            raise AppError("This alert rule is not valid.")
        async with session() as s:
            access = await licensing.access(s, customer_id)
            access.need("custom_alerts")
            await s.get(Customer, customer_id, with_for_update=True)
            token = await s.get(Token, mint)
            if token is None:
                raise NotFound("Please analyse this token first.")
            n = await s.scalar(select(func.count()).select_from(AlertRule).where(AlertRule.customer_id == customer_id, AlertRule.active)) or 0
            if n >= access.limit("alert_rules"):
                raise NotAllowed(f"Your plan allows {access.limit('alert_rules')} alert rules.")
            r = AlertRule(customer_id=customer_id, mint=mint, symbol=token.symbol, metric=metric, above=above, value=value)
            s.add(r)
        return r

    async def rules(self, customer_id: uuid.UUID) -> list[AlertRule]:
        async with session() as s:
            return list(
                (
                    await s.execute(select(AlertRule).where(AlertRule.customer_id == customer_id).order_by(AlertRule.created_at.desc()).limit(200))
                ).scalars()
            )

    async def remove_rule(self, customer_id: uuid.UUID, rule_id: uuid.UUID) -> None:
        async with session() as s:
            await s.execute(delete(AlertRule).where(AlertRule.id == rule_id, AlertRule.customer_id == customer_id))

    # Trading

    async def trading(self, customer_id: uuid.UUID) -> tuple[TradingProfile, TradingSettings]:
        async with session() as s:
            p = await profile(s, customer_id)
            return p, TradingSettings(**p.params)

    async def save_settings(self, customer_id: uuid.UUID, changes: dict[str, Any], preset_name: str | None = None) -> tuple[TradingSettings, bool]:
        """Returns the settings and whether they need a new signature. Until then the signed limits stay in force."""
        async with session() as s:
            access = await licensing.access(s, customer_id)
            access.need("auto_trading")
            p = await profile(s, customer_id, for_update=True)
            if preset_name and preset_name not in PRESETS:
                raise AppError("This preset does not exist.")
            base = preset(preset_name).model_dump() if preset_name else dict(p.params)
            exits = {**base["exits"], **(changes.get("exits") or {})}
            try:
                t = TradingSettings(**{**base, **changes, "exits": exits})
            except ValidationError as e:
                first = e.errors()[0]
                raise AppError(f"{'.'.join(str(x) for x in first['loc']) or 'Settings'}: {first['msg'].removeprefix('Value error, ')}") from e
            if t.max_trade_sol > settings().global_max_trade_sol:
                raise AppError(f"The platform allows at most {settings().global_max_trade_sol:g} SOL per trade.")
            extra = advanced_fields(t)
            if extra and not access.has("advanced_trading"):
                raise NotAllowed(f"This belongs to the Elite plan: {', '.join(extra)}.")
            p.params, p.preset = t.model_dump(), preset_name if preset_name and not changes else "custom" if changes else p.preset
            audit.record(s, "customer", "settings.saved", customer_id, preset=p.preset)
            return t, exceeds_mandate(t, p.mandate)

    async def set_auto(self, customer: Customer, on: bool) -> None:
        async with session() as s:
            p = await profile(s, customer.id, for_update=True)
            if on:
                (await licensing.access(s, customer.id)).need("auto_trading")
                if not identity.risk_ok(customer):
                    raise NotAllowed("Please read and accept the risk notice first (/start).")
                if await wallet_of(s, customer.id, "trading") is None:
                    raise AppError("You need a trading wallet first. Open the wallet page in the dashboard.")
                if p.mandate is None or p.mandate_expires is None or p.mandate_expires <= now():
                    raise AppError("Automatic trading needs your signed authorisation. Open the wallet page in the dashboard.")
                if exceeds_mandate(TradingSettings(**p.params), p.mandate):
                    raise AppError("Your settings allow more than you signed. Please sign the new limits on the wallet page.")
                if p.emergency_stop:
                    raise AppError("Your emergency stop is active. Switch it off first.")
            p.auto_enabled = on
            audit.record(s, "customer", "auto.on" if on else "auto.off", customer.id)

    async def preview_buy(self, customer_id: uuid.UUID, mint: str, sol: float) -> dict[str, Any]:
        """A real quote for the customer's own wallet. Nothing is signed."""
        await rate_limit(f"preview:{customer_id}", 15, 60)
        lamports = round(sol * LAMPORTS)
        if lamports <= 0:
            raise AppError("Please enter an amount above zero.")
        token = await self.analyse(customer_id, mint)
        async with session() as s:
            (await licensing.access(s, customer_id)).need("auto_trading")
            w = await wallet_of(s, customer_id, "trading")
            t = TradingSettings(**(await profile(s, customer_id)).params)
        if w is None:
            raise AppError("You have no trading wallet yet. Create one on the wallet page of the dashboard.")
        plan = await self.engine.quote("buy", mint, lamports, t.max_slippage_bps, w.address)
        dec = token.decimals or 0
        out = {
            "mint": mint,
            "symbol": token.symbol,
            "sol": lamports / LAMPORTS,
            "lamports": lamports,
            "tokens": plan.out / 10**dec,
            "min_tokens": plan.min_out / 10**dec,
            "impact_pct": plan.price_impact_pct,
            "max_impact_pct": t.max_price_impact_pct,
            "slippage_pct": t.max_slippage_bps / 100,
            "route": plan.route,
            "max_priority_sol": t.max_priority_lamports / LAMPORTS,
            "blockers": (token.security or {}).get("blockers", []),
            "risk": (token.security or {}).get("risk"),
            "id": secrets.token_urlsafe(9),
        }
        await redis().set(f"preview:{customer_id}:{out['id']}", json.dumps(out), ex=90)
        return out

    async def confirm_buy(self, customer_id: uuid.UUID, preview_id: str, accept_danger: bool = False) -> Order | None:
        raw = await redis().get(f"preview:{customer_id}:{preview_id}")
        if not raw:
            raise AppError("This preview has expired. Prices change quickly, so please ask for a new one.")
        p = json.loads(raw)
        if p["blockers"] and not accept_danger:
            raise AppError("There is a critical security warning. Please confirm it explicitly.")
        return await self.engine.buy(customer_id, p["mint"], "Bought by you", "manual", f"manual:{customer_id}:{preview_id}", p["lamports"])

    async def sell(self, customer_id: uuid.UUID, position_id: uuid.UUID, pct: float, key: str) -> Order | None:
        if not 0 < pct <= 100:
            raise AppError("The share must be between 0 and 100 per cent.")
        return await self.engine.sell(position_id, pct, f"Sold by you ({pct:g}%)", "manual", f"manual:{customer_id}:{key}", customer_id=customer_id)

    async def positions(self, customer_id: uuid.UUID, status: str | None = "open") -> list[Position]:
        async with session() as s:
            q = select(Position).where(Position.customer_id == customer_id)
            return list(
                (await s.execute((q.where(Position.status == status) if status else q).order_by(Position.opened_at.desc()).limit(200))).scalars()
            )

    async def save_exits(self, customer_id: uuid.UUID, position_id: uuid.UUID, exits: dict[str, Any]) -> Position:
        """Changes the exit rules of one open position."""
        async with session() as s:
            access = await licensing.access(s, customer_id)
            p = await s.get(Position, position_id, with_for_update=True)
            if p is None or p.customer_id != customer_id or p.status != "open":
                raise NotFound("This position does not exist.")
            try:
                t = TradingSettings(exits=exits)  # type: ignore[arg-type]
            except ValidationError as e:
                raise AppError(e.errors()[0]["msg"].removeprefix("Value error, ")) from e
            if advanced_fields(t) and not access.has("advanced_trading"):
                raise NotAllowed("This belongs to the Elite plan.")
            if t.exits.take_profit != TradingSettings(exits=p.exits).exits.take_profit:  # type: ignore[arg-type]
                p.done_steps = []
            p.exits = t.exits.model_dump()
            audit.record(s, "customer", "exits.saved", customer_id, position=str(p.id))
        return p

    async def history(self, customer_id: uuid.UUID, limit: int = 100) -> list[Order]:
        async with session() as s:
            return list(
                (await s.execute(select(Order).where(Order.customer_id == customer_id).order_by(Order.created_at.desc()).limit(limit))).scalars()
            )

    async def performance(self, customer_id: uuid.UUID) -> dict[str, Any]:
        """Results from booked transactions only."""
        rows = await self.positions(customer_id, None)
        closed = [p for p in rows if p.status == "closed" and p.proceeds_lamports]
        results = [(p, p.proceeds_lamports - p.cost_lamports) for p in closed]
        opened = [p for p in rows if p.status == "open"]
        cost = sum(int(p.cost_lamports * p.tokens / p.bought_tokens) for p in opened if p.bought_tokens)
        value = [p.value_lamports for p in opened]
        curve, total = [], 0
        for p, r in sorted(results, key=lambda x: x[0].closed_at or now()):
            total += r
            curve.append([(p.closed_at or now()).timestamp(), total / LAMPORTS])
        wins = [r for _, r in results if r > 0]
        async with session() as s:
            fees = await s.scalar(
                select(func.coalesce(func.sum(Order.fee_lamports), 0)).where(Order.customer_id == customer_id, Order.status == "confirmed")
            )
        return {
            "closed": len(closed),
            "win_rate": len(wins) / len(closed) if closed else None,
            "realised_sol": total / LAMPORTS,
            "open": len(opened),
            "open_cost_sol": cost / LAMPORTS,
            "open_value_sol": None if None in value else sum(v or 0 for v in value) / LAMPORTS,
            "network_fees_sol": int(fees or 0) / LAMPORTS,
            "best_pct": max((100 * r / p.cost_lamports for p, r in results), default=None),
            "worst_pct": min((100 * r / p.cost_lamports for p, r in results), default=None),
            "curve": curve,
        }

    async def report_csv(self, customer_id: uuid.UUID) -> str:
        async with session() as s:
            (await licensing.access(s, customer_id)).need("reports")
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["created", "confirmed", "side", "symbol", "mint", "status", "tokens_raw", "sol", "fee_sol", "reason", "signature", "slot"])
        for o in await self.history(customer_id, 10_000):
            symbol = "'" + o.symbol if o.symbol[:1] in "=+-@\t\r" else o.symbol  # no formulas in a spreadsheet
            w.writerow(
                [
                    o.created_at.isoformat(),
                    o.confirmed_at.isoformat() if o.confirmed_at else "",
                    o.side,
                    symbol,
                    o.mint,
                    o.status,
                    o.filled_tokens or "",
                    "" if o.filled_lamports is None else o.filled_lamports / LAMPORTS,
                    "" if o.fee_lamports is None else o.fee_lamports / LAMPORTS,
                    o.reason,
                    o.signature or "",
                    o.slot or "",
                ]
            )
        return buf.getvalue()

    async def sell_all(self, customer_id: uuid.UUID) -> list[str]:
        return await positions.sell_all(self.engine, customer_id)

    async def emergency(self, customer_id: uuid.UUID, on: bool) -> None:
        await positions.emergency_stop(self.engine, customer_id, on)


async def subscription_view(s: AsyncSession, customer_id: uuid.UUID) -> dict[str, Any]:
    a = await licensing.access(s, customer_id)
    sub = a.subscription
    return {
        "status": a.status,
        "plan": a.plan.code if a.plan else None,
        "name": a.plan.name if a.plan else None,
        "features": a.plan.features if a.active and a.plan else [],
        "limits": a.plan.limits if a.active and a.plan else {},
        "expires_at": sub.expires_at.isoformat() if sub else None,
        "started_at": sub.started_at.isoformat() if sub else None,
        "renewals": sub.renewals if sub else 0,
        "days_left": max(0, math.ceil((sub.expires_at - now()).total_seconds() / 86400)) if sub and a.active else 0,
    }
