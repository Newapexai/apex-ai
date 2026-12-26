"""API of the dashboard. Every query is bound to the signed-in customer; no route accepts a customer id."""

import uuid
from datetime import timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import identity, wallets
from ..ai import backtest, explain, ledger
from ..cache import cached, rate_limit, redis
from ..clock import now
from ..config import settings
from ..core import subscription_view
from ..db import session
from ..errors import AppError, NotFound
from ..licensing import payments
from ..licensing import service as licensing
from ..licensing.plans import FEATURES, active_plans
from ..market import service as market
from ..models import Customer, Outcome, Prediction, Snapshot, Token, WatchItem
from ..notifications import ALWAYS, KINDS
from ..providers.rpc import WSOL
from ..trading.engine import wallet_of
from ..trading.settings import PRESETS, ExitRules, TradingSettings, preset
from . import views
from .deps import COOKIE, CoreDep, Me, client_ip, soon

router = APIRouter(prefix="/api")
Mint = Annotated[str, Field(min_length=32, max_length=44, pattern=r"^[1-9A-HJ-NP-Za-km-z]+$")]
Signature = Annotated[str, Body(embed=True, min_length=64, max_length=90, pattern=r"^[1-9A-HJ-NP-Za-km-z]+$")]


# Session


@router.post("/login")
async def login(request: Request, response: Response, token: Annotated[str, Body(embed=True, max_length=100)]) -> dict[str, Any]:
    async with session() as s:
        secret, c, path = await identity.redeem_login(s, token, client_ip(request), request.headers.get("user-agent"))
    response.set_cookie(
        COOKIE,
        secret,
        httponly=True,
        secure=COOKIE.startswith("__Host-"),
        samesite="lax",
        path="/",
        max_age=identity.ADMIN_HOURS * 3600 if c.is_admin else identity.SESSION_DAYS * 86400,
    )
    return {"path": path}


@router.post("/logout")
async def logout(response: Response, me: Me, everywhere: Annotated[bool, Body(embed=True)] = False) -> dict[str, bool]:
    async with session() as s:
        if everywhere:
            await identity.logout_everywhere(s, me.id)
        else:
            await s.delete(await s.merge(me.web))
    response.delete_cookie(COOKIE, path="/", secure=COOKIE.startswith("__Host-"), httponly=True, samesite="lax")
    return {"ok": True}


@router.get("/me")
async def me_(me: Me) -> dict[str, Any]:
    c = me.customer
    async with session() as s:
        sub = await subscription_view(s, me.id)
    return {
        "name": c.display_name or c.username or "Customer",
        "username": c.username,
        "risk_accepted": identity.risk_ok(c),
        "admin": c.telegram_id in settings().admin_ids,
        "admin_verified": me.web.admin_verified,
        "subscription": sub,
        "prefs": c.prefs,
        "notify_kinds": [{"id": k, "label": v, "always": k in ALWAYS} for k, v in KINDS.items()],
        "bot": settings().telegram_bot_username,
    }


@router.post("/risk")
async def accept_risk(me: Me) -> dict[str, bool]:
    async with session() as s:
        identity.accept_risk(s, await s.get_one(Customer, me.id))
    return {"ok": True}


class Prefs(BaseModel):
    notify: dict[Literal["opportunity", "exit", "position", "alert"], bool] | None = None
    min_alert_score: float | None = Field(None, ge=65, le=100)


@router.put("/prefs")
async def prefs(me: Me, body: Prefs) -> dict[str, Any]:
    async with session() as s:
        c = await s.get_one(Customer, me.id, with_for_update=True)
        c.prefs = {**c.prefs, **body.model_dump(exclude_none=True)}
    return c.prefs


# Market


@router.get("/market/{kind}")
async def tokens(
    me: Me, core: CoreDep, kind: Literal["scanner", "trending", "new", "opportunities"], request: Request, sort: str = "score"
) -> dict[str, Any]:
    filters = {k: v for k, v in request.query_params.items() if k != "sort"}
    try:
        rows = await core.tokens(me.id, kind, filters, sort)
    except ValueError as e:
        raise AppError("A filter value is not a number.") from e
    return {"rows": [views.row(t) for t in rows], "scan": await redis().hgetall("scan")}


@router.get("/overview")
async def overview(me: Me, core: CoreDep) -> dict[str, Any]:
    async with session() as s:
        words = await cached("narratives", 300, lambda: market.narratives(s))
        access = await licensing.access(s, me.id)
        numbers = await ledger.counts(s)
    best = [views.row(t) for t in await core.tokens(me.id, "scanner", limit=6)] if access.has("scanner") else []
    return {
        "scan": await redis().hgetall("scan"),
        "narratives": words,
        "best": best,
        "counts": numbers,
        "performance": await core.performance(me.id),
        "positions": [views.position(p, False) for p in await core.positions(me.id)][:5],
    }


@router.get("/search")
async def search(me: Me, core: CoreDep, q: Annotated[str, Query(min_length=2, max_length=60)]) -> list[dict[str, Any]]:
    async with session() as s:
        (await licensing.access(s, me.id)).need("analysis")
    await rate_limit(f"search:{me.id}", 20, 60)
    return [
        {"mint": m.mint, "symbol": m.symbol, "name": m.name, "image": m.image, "liquidity": m.liquidity, "verified": m.verified}
        for m in await market.find(core.hub, q)
    ]


@router.get("/token/{mint}")
async def token(me: Me, core: CoreDep, mint: Mint) -> dict[str, Any]:
    t = await core.analyse(me.id, mint)
    async with session() as s:
        a = await licensing.access(s, me.id)
        watched = await s.get(WatchItem, (me.id, mint)) is not None
    return {**views.token(t, a.has("advanced_analysis")), "watched": watched}


@router.get("/token/{mint}/candles")
async def candles(me: Me, core: CoreDep, mint: Mint, interval: Literal["5m", "15m", "1h", "4h", "1d"] = "1h") -> dict[str, Any]:
    async with session() as s:
        (await licensing.access(s, me.id)).need("analysis")
        t = await s.get(Token, mint)
    if t is None:
        raise NotFound("Please analyse this token first.")
    pool = t.market.get("pool")
    if not pool:
        found = await core.hub.gecko.token(mint)
        pool = found.pool if found else None
    if not pool:
        raise NotFound("No provider has a price history for this token.")
    return {"rows": await cached(f"candles:{pool}:{interval}", 60, lambda: core.hub.gecko.candles(pool, interval)), "source": "geckoterminal"}


@router.get("/token/{mint}/explain")
async def explanation(me: Me, core: CoreDep, mint: Mint) -> dict[str, Any]:
    await rate_limit(f"explain:{me.id}", 10, 300)
    t = await core.analyse(me.id, mint)
    facts = (t.analysis or {}).get("summary", "")
    text = await cached(f"explain:{mint}:{(t.analysis or {}).get('at')}", 600, lambda: explain.reword(facts))
    return {"text": text or facts, "by_model": bool(text)}


# Wallets


@router.get("/wallets")
async def my_wallets(me: Me, core: CoreDep) -> dict[str, Any]:
    async with session() as s:
        ext, tr = await wallet_of(s, me.id, "external"), await wallet_of(s, me.id, "trading")
    out: dict[str, Any] = {"external": None, "trading": None}
    for name, w in (("external", ext), ("trading", tr)):
        if w:
            try:
                h: dict[str, Any] = await wallets.holdings(core.hub, w.address)
            except AppError as e:
                h = {"address": w.address, "error": e.message}
            out[name] = {**h, "owner": w.owner_address, "since": w.verified_at}
    p, t = await core.trading(me.id)
    return {**out, "mandate": p.mandate, "mandate_expires": p.mandate_expires, "needs_signature": wallets.exceeds_mandate(t, p.mandate)}


@router.get("/wallets/{kind}/activity")
async def activity(me: Me, core: CoreDep, kind: Literal["external", "trading"]) -> list[dict[str, Any]]:
    async with session() as s:
        w = await wallet_of(s, me.id, kind)
    return await wallets.activity(core.hub, w.address) if w else []


@router.post("/wallets/connect")
async def connect(me: Me, address: Annotated[str, Body(embed=True, max_length=44)]) -> dict[str, str]:
    return {"text": await wallets.begin_connect(me.customer, address)}


@router.post("/wallets/connect/confirm")
async def connect_confirm(me: Me, signature: Signature) -> dict[str, str]:
    return {"address": (await wallets.finish_connect(me.customer, signature)).address}


@router.delete("/wallets/external")
async def disconnect(me: Me) -> dict[str, bool]:
    await wallets.disconnect(me.customer)
    return {"ok": True}


@router.post("/wallets/trading")
async def trading_wallet(me: Me) -> dict[str, str]:
    return {"text": await wallets.begin_trading_wallet(me.customer)}


@router.post("/wallets/trading/confirm")
async def trading_wallet_confirm(me: Me, core: CoreDep, signature: Signature) -> dict[str, str]:
    return {"address": (await wallets.finish_trading_wallet(core.signer, me.customer, signature)).address}


@router.post("/mandate")
async def mandate(me: Me, days: Annotated[int, Body(embed=True)] = 30) -> dict[str, Any]:
    return await wallets.begin_mandate(me.customer, days)


@router.post("/mandate/confirm")
async def mandate_confirm(me: Me, core: CoreDep, signature: Signature) -> dict[str, Any]:
    return {"expires": await wallets.finish_mandate(core.signer, me.customer, signature)}


@router.delete("/mandate")
async def mandate_revoke(me: Me, core: CoreDep) -> dict[str, bool]:
    await wallets.revoke_mandate(core.signer, me.customer)
    return {"ok": True}


class Withdrawal(BaseModel):
    asset: str = Field(max_length=44)  # "SOL" or a token address
    amount: str | None = Field(None, pattern=r"^\d{1,20}$")  # lamports or raw units, None for everything


@router.post("/withdraw")
async def withdraw(me: Me, core: CoreDep, body: Withdrawal) -> dict[str, Any]:
    await rate_limit(f"withdraw:{me.id}", 10, 600)
    r = await wallets.withdraw(core.signer, core.hub, me.customer, body.asset, int(body.amount) if body.amount else None)
    return {**r, "amount": str(r["amount"])}


# Trading


@router.get("/trading")
async def trading(me: Me, core: CoreDep) -> dict[str, Any]:
    p, t = await core.trading(me.id)
    return {
        "preset": p.preset,
        "settings": t.model_dump(),
        "auto": p.auto_enabled,
        "emergency": p.emergency_stop,
        "mandate_expires": p.mandate_expires,
        "needs_signature": wallets.exceeds_mandate(t, p.mandate),
        "presets": {k: preset(k).model_dump() for k in PRESETS},
        "platform_max_trade_sol": settings().global_max_trade_sol,
    }


class Save(BaseModel):
    preset: str | None = None
    changes: dict[str, Any] = {}


@router.put("/trading")
async def save_trading(me: Me, core: CoreDep, body: Save) -> dict[str, Any]:
    t, sign = await core.save_settings(me.id, body.changes, body.preset)
    return {"settings": t.model_dump(), "needs_signature": sign}


@router.post("/trading/auto")
async def auto(me: Me, core: CoreDep, on: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
    await core.set_auto(me.customer, on)
    return {"auto": on}


@router.post("/trading/emergency")
async def emergency(me: Me, core: CoreDep, on: Annotated[bool, Body(embed=True)]) -> dict[str, bool]:
    await core.emergency(me.id, on)
    return {"emergency": on}


@router.post("/trade/preview")
async def preview(me: Me, core: CoreDep, mint: Annotated[Mint, Body()], sol: Annotated[float, Body(gt=0, le=1000)]) -> dict[str, Any]:
    return await core.preview_buy(me.id, mint, sol)


@router.post("/trade/buy")
async def buy(me: Me, core: CoreDep, id: Annotated[str, Body(max_length=20)], accept_danger: Annotated[bool, Body()] = False) -> dict[str, Any]:
    return {"order": views.order(await soon(core.confirm_buy(me.id, id, accept_danger)))}


@router.post("/trade/sell")
async def sell(
    me: Me,
    core: CoreDep,
    position: Annotated[uuid.UUID, Body()],
    pct: Annotated[float, Body(gt=0, le=100)],
    key: Annotated[str, Body(min_length=8, max_length=40)],
) -> dict[str, Any]:
    return {"order": views.order(await soon(core.sell(me.id, position, pct, key)))}


@router.post("/trade/sell-all")
async def sell_all(me: Me, core: CoreDep) -> dict[str, Any]:
    return {"result": await soon(core.sell_all(me.id))}


@router.post("/trade/phantom")
async def phantom(
    me: Me,
    core: CoreDep,
    side: Annotated[Literal["buy", "sell"], Body()],
    mint: Annotated[Mint, Body()],
    amount: Annotated[str, Body(pattern=r"^\d{1,20}$")],
) -> dict[str, Any]:
    """Prepares a trade for the customer's own wallet. Only Phantom can sign it."""
    if not identity.risk_ok(me.customer):
        raise AppError("Please accept the risk notice first.")
    async with session() as s:
        if side == "buy":  # selling is always possible
            (await licensing.access(s, me.id)).need("auto_trading")
    await rate_limit(f"preview:{me.id}", 15, 60)
    o, p = await core.engine.phantom_prepare(me.id, side, mint, int(amount))
    return {
        "id": o.id,
        "transaction": p.tx,
        "out": str(p.plan.out),
        "min_out": str(p.plan.min_out),
        "impact_pct": p.plan.price_impact_pct,
        "route": p.plan.route,
    }


@router.post("/trade/phantom/{order_id}")
async def phantom_done(me: Me, core: CoreDep, order_id: uuid.UUID, signature: Signature) -> dict[str, Any]:
    await core.engine.phantom_submitted(me.id, order_id, signature)
    return {"order": views.order(await soon(core.engine.settle(order_id)))}


@router.get("/positions")
async def positions(me: Me, core: CoreDep, status: Literal["open", "closed", "all"] = "open") -> list[dict[str, Any]]:
    async with session() as s:
        w = await wallet_of(s, me.id, "trading")
    return [views.position(p, w is None or w.address != p.wallet) for p in await core.positions(me.id, None if status == "all" else status)]


@router.put("/positions/{position_id}/exits")
async def exits(me: Me, core: CoreDep, position_id: uuid.UUID, body: ExitRules) -> dict[str, Any]:
    return views.position(await core.save_exits(me.id, position_id, body.model_dump()), False)


@router.get("/history")
async def history(me: Me, core: CoreDep) -> list[dict[str, Any] | None]:
    return [views.order(o) for o in await core.history(me.id, 300)]


@router.get("/performance")
async def performance(me: Me, core: CoreDep) -> dict[str, Any]:
    async with session() as s:
        (await licensing.access(s, me.id)).need("portfolio_analytics")
    return await core.performance(me.id)


@router.get("/report.csv")
async def report(me: Me, core: CoreDep) -> Response:
    return Response(
        await core.report_csv(me.id), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="reportintel-trades.csv"'}
    )


# Watchlist, rules, predictions


@router.get("/watchlist")
async def watchlist(me: Me, core: CoreDep) -> dict[str, Any]:
    return {"tokens": [views.row(t) for _, t in await core.watchlist(me.id) if t], "rules": [views.rule(r) for r in await core.rules(me.id)]}


@router.put("/watchlist/{mint}")
async def watch(me: Me, core: CoreDep, mint: Mint) -> dict[str, bool]:
    await core.watch(me.id, mint, True)
    return {"ok": True}


@router.delete("/watchlist/{mint}")
async def unwatch(me: Me, core: CoreDep, mint: Mint) -> dict[str, bool]:
    await core.watch(me.id, mint, False)
    return {"ok": True}


class Rule(BaseModel):
    mint: Mint
    metric: Literal["price", "market_cap", "liquidity", "score"]
    above: bool
    value: float


@router.post("/rules")
async def add_rule(me: Me, core: CoreDep, body: Rule) -> dict[str, Any]:
    return views.rule(await core.add_rule(me.id, body.mint, body.metric, body.above, body.value))


@router.delete("/rules/{rule_id}")
async def remove_rule(me: Me, core: CoreDep, rule_id: uuid.UUID) -> dict[str, bool]:
    await core.remove_rule(me.id, rule_id)
    return {"ok": True}


@router.get("/predictions")
async def predictions(me: Me, mint: Mint | None = None) -> dict[str, Any]:
    async with session() as s:
        (await licensing.access(s, me.id)).need("advanced_analysis")
        q = select(Prediction, Outcome.result, Outcome.change, Outcome.price).outerjoin(Outcome).order_by(Prediction.id.desc()).limit(200)
        rows = (await s.execute(q.where(Prediction.mint == mint) if mint else q)).all()
        track, trained = await ledger.track_record(s), await ledger.active_model(s)
    return {
        "rows": [views.prediction(*r) for r in rows],
        "track": {"resolved": track.resolved, "buckets": track.buckets, "up_share": track.up_share, "brier_up": track.brier_up},
        "model": {"name": trained.name, "metrics": trained.metrics, "created_at": trained.created_at}
        if trained
        else {"name": "formula-1", "metrics": None},
    }


class Backtest(BaseModel):
    preset: str | None = None
    settings: dict[str, Any] = {}
    days: int = Field(7, ge=1, le=45)


@router.post("/backtest")
async def run_backtest(me: Me, core: CoreDep, body: Backtest) -> dict[str, Any]:
    async with session() as s:
        (await licensing.access(s, me.id)).need("backtest")
    await rate_limit(f"backtest:{me.id}", 6, 300)
    try:
        t = TradingSettings(**{**(PRESETS[body.preset] if body.preset else (await core.trading(me.id))[1].model_dump()), **body.settings})
    except (KeyError, ValueError) as e:
        raise AppError("These settings are not valid.") from e
    sol = (await core.hub.jupiter.prices([WSOL])).get(WSOL)
    if not sol:
        raise AppError("There is no SOL price at the moment.", 503)
    async with session() as s:
        since = now() - timedelta(days=body.days)
        liquid = select(Snapshot.mint).where(Snapshot.ts > since, Snapshot.liquidity >= t.min_liquidity).distinct().limit(1500)
        rows = await s.execute(
            select(Snapshot.mint, Snapshot.ts, Snapshot.price, Snapshot.liquidity, Snapshot.market_cap, Snapshot.volume_1h, Snapshot.score)
            .where(Snapshot.ts > since, Snapshot.mint.in_(liquid))
            .order_by(Snapshot.mint, Snapshot.ts)
            .limit(400_000)
        )
        series: dict[str, list[backtest.Bar]] = {}
        for mint, ts, *x in rows:
            series.setdefault(mint, []).append(backtest.Bar(ts.timestamp(), *x))
    import asyncio

    return await asyncio.to_thread(backtest.run, series, t, sol)


# Subscription


@router.get("/plans")
async def plans() -> dict[str, Any]:
    async with session() as s:
        rows = await active_plans(s)
    return {
        "plans": [
            {
                "code": p.code,
                "name": p.name,
                "price_cents": p.price_cents,
                "currency": p.currency,
                "period_days": p.period_days,
                "limits": p.limits,
                "features": [{"id": f, "label": FEATURES.get(f, f)} for f in p.features],
            }
            for p in rows
        ],
        "online_payment": payments.configured(),
    }


@router.post("/activate")
async def activate(me: Me, code: Annotated[str, Body(embed=True, max_length=80)]) -> dict[str, Any]:
    error: AppError | None = None
    async with session() as s:
        try:
            await licensing.activate(s, me.customer, code)
        except AppError as e:
            error = e  # keeps the audit entry about the refused key
    if error:
        raise error
    async with session() as s:
        return await subscription_view(s, me.id)


@router.post("/checkout")
async def checkout(me: Me, plan: Annotated[str, Body(max_length=20)], promo: Annotated[str | None, Body(max_length=32)] = None) -> dict[str, str]:
    async with session() as s:
        return {"url": await payments.checkout(s, me.customer, plan, promo)}
