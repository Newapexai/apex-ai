"""Market scanner: finds tokens in several sources, keeps their figures up to date, and analyses the most interesting ones."""

import asyncio
import logging
import re
from collections import Counter, defaultdict
from collections.abc import Awaitable, Iterable
from datetime import timedelta
from typing import Any

from solders.pubkey import Pubkey
from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..ai import explain, features, ledger, model
from ..ai.score import score
from ..cache import publish, redis
from ..clock import now
from ..db import session
from ..errors import AppError, NotFound, Unavailable
from ..models import AlertRule, Flag, Position, Prediction, Snapshot, Token, WatchItem
from ..providers.hub import Hub
from ..providers.models import TokenMarket
from ..providers.rpc import USDC, WSOL
from . import safety
from .safety import Safety

log = logging.getLogger("reportintel.market")
IGNORED = {WSOL, USDC, "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}  # money, not candidates
SECURITY_FRESH = timedelta(minutes=12)
DEEP_PER_SCAN = 10


def valid_mint(text: str) -> bool:
    try:
        Pubkey.from_string(text)
        return True
    except ValueError:
        return False


async def _try(name: str, job: Awaitable[Any], default: Any) -> Any:
    """One source may fail without taking the scan with it. The failure is counted by the client and shown to administrators."""
    try:
        return await job
    except AppError as e:
        log.warning("source skipped", extra={"ctx": {"source": name, "error": e.message}})
        return default


async def discover(hub: Hub) -> tuple[dict[str, TokenMarket], list[str]]:
    """All sources at once. Returns the tokens and the mints that trend, in order."""
    recent, trending, new_pools, gecko, promoted = await asyncio.gather(
        _try("jupiter recent", hub.jupiter.recent(), []),
        _try("jupiter trending", hub.jupiter.trending(), []),
        _try("geckoterminal new", hub.gecko.new_pools(), []),
        _try("geckoterminal trending", hub.gecko.trending(), []),
        _try("dexscreener promoted", hub.dexscreener.promoted(), []),
    )
    found: dict[str, TokenMarket] = {}
    for m in [*trending, *recent, *gecko, *new_pools]:
        if m.mint not in IGNORED:
            found[m.mint] = found[m.mint].merge(m) if m.mint in found else m
    for mint in promoted[:40]:
        if mint in found:
            found[mint].promoted = True
        elif valid_mint(mint) and mint not in IGNORED:
            found[mint] = TokenMarket(mint=mint, promoted=True)
    order = list(dict.fromkeys(m.mint for m in [*trending, *gecko] if m.mint in found))
    return found, order


async def enrich(hub: Hub, found: dict[str, TokenMarket], refresh: Iterable[str] = ()) -> dict[str, TokenMarket]:
    """Fresh prices for everything found and for tokens somebody holds or watches."""
    mints = list(dict.fromkeys([*found, *refresh]))
    dex = {m.mint: m for m in await _try("dexscreener", hub.dexscreener.tokens(mints), [])}
    thin = [m for m in mints if m not in found or found[m].holders is None][:100]
    jup = {m.mint: m for m in (await _try("jupiter tokens", hub.jupiter.tokens(thin), []) if thin else [])}
    out = {}
    for mint in mints:
        parts = [p for p in (found.get(mint), jup.get(mint), dex.get(mint)) if p]
        if parts:
            m = parts[0]
            for p in parts[1:]:
                m = m.merge(p)
            out[mint] = m
    return out


async def store(found: dict[str, TokenMarket]) -> None:
    async with session() as s:
        for m in sorted(found.values(), key=lambda x: x.mint):  # fixed order, so that two writers cannot block each other
            if m.price is None:
                continue
            row = {
                "symbol": m.symbol,
                "name": m.name,
                "decimals": m.decimals,
                "image": m.image,
                "launchpad": m.launchpad,
                "sources": m.sources,
                "pool_created_at": m.pool_created_at,
                "last_seen": now(),
                "market": m.model_dump(mode="json"),
            }
            q = insert(Token).values(mint=m.mint, first_seen=now(), **row)
            keep = {k: v for k, v in row.items() if v is not None and v != "?"}
            await s.execute(q.on_conflict_do_update(index_elements=["mint"], set_=keep))
            s.add(
                Snapshot(
                    mint=m.mint, ts=now(), price=m.price, liquidity=m.liquidity, market_cap=m.market_cap, volume_1h=m.volume_1h, holders=m.holders
                )
            )


async def wanted(s: AsyncSession) -> list[str]:
    """Tokens that must stay fresh even when no list mentions them any more."""
    t = now()
    qs = [
        select(Position.mint).where(Position.status == "open"),
        select(AlertRule.mint).where(AlertRule.active),
        select(Prediction.mint).where(Prediction.due_at.between(t - timedelta(minutes=2), t + timedelta(minutes=2))),
        select(Token.mint).where(Token.score.is_not(None), Token.last_seen > t - timedelta(hours=2)).order_by(Token.score.desc()).limit(60),
        select(WatchItem.mint).distinct().limit(300),
    ]
    out: list[str] = []
    for q in qs:
        out += (await s.execute(q)).scalars()
    return list(dict.fromkeys(out))[:400]


async def flagged_wallets(s: AsyncSession) -> set[str]:
    f = await s.get(Flag, "flagged_wallets")
    return set(f.value.get("addresses", [])) if f else set()


async def analyse(m: TokenMarket, report: Safety | None, breadth: float | None, predict: bool) -> dict[str, Any]:
    async with session() as s:
        rows = (
            await s.execute(
                select(Snapshot.ts, Snapshot.price).where(Snapshot.mint == m.mint, Snapshot.ts > now() - timedelta(hours=6)).order_by(Snapshot.ts)
            )
        ).all()
        track = await ledger.track_record(s)
        trained = await ledger.active_model(s)
    vol, measured = features.hourly_volatility(m, [(t.timestamp(), p) for t, p in rows])
    f = features.build(m, report, vol, breadth)
    first = score(m, f, report, None)
    result = score(m, f, report, ledger.hit_rate(track, first.value))
    prob = model.predict(trained.params, f, trained.name) if trained else model.formula(f, result.value)
    sig, rsk = explain.signals(m, f), explain.risks(m, report, vol)
    a = {
        "score": result.value,
        "parts": result.parts,
        "confidence": result.confidence,
        "capped_by": result.capped_by,
        "p_up": prob.up,
        "p_down": prob.down,
        "model": prob.model,
        "volatility": round(vol, 4),
        "volatility_measured": measured,
        "horizon_min": model.HORIZON_MIN,
        "scenarios": features.scenarios(m.price, vol, model.HORIZON_MIN) if m.price else None,
        "signals": sig,
        "risks": rsk,
        "summary": explain.summary(result, sig, rsk, prob.up, prob.down, prob.model),
        "at": now().isoformat(),
    }
    async with session() as s:
        t = await s.get(Token, m.mint, with_for_update=True)
        if t:
            t.score, t.analysis, t.analysis_at = result.value, a, now()
            # The recorded price gets the score that was computed from it. Backtests use both.
            last = select(func.max(Snapshot.id)).where(Snapshot.mint == m.mint, Snapshot.ts > now() - timedelta(minutes=2)).scalar_subquery()
            await s.execute(update(Snapshot).where(Snapshot.id == last).values(score=result.value))
            if report:
                t.security, t.security_at = report.model_dump(mode="json"), report.checked_at
        if predict and report and m.price and t:
            await ledger.add(s, m.mint, m.symbol, m.price, m.liquidity, result.value, prob, vol, result.confidence, f)
    return a


def fresh_security(t: Token) -> Safety | None:
    return Safety(**t.security) if t.security and t.security_at and t.security_at > now() - SECURITY_FRESH else None


async def scan(hub: Hub) -> dict[str, Any]:
    found, trending = await discover(hub)
    async with session() as s:
        refresh, flagged = await wanted(s), await flagged_wallets(s)
        held = set((await s.execute(select(Position.mint).where(Position.status == "open"))).scalars())
    market = await enrich(hub, found, refresh)
    if not market:
        raise Unavailable("No market data source answered. The last data stay visible with their time.")
    await store(market)
    changes = [market[x].change_1h for x in trending if x in market and market[x].change_1h is not None]
    breadth = sum(c > 0 for c in changes) / len(changes) if len(changes) >= 10 else None  # type: ignore[operator]
    async with session() as s:
        tokens = {t.mint: t for t in (await s.execute(select(Token).where(Token.mint.in_(market)))).scalars()}
    rough = {}
    for mint, m in market.items():
        if m.price is not None and mint in tokens:
            f = features.build(m, None, features.hourly_volatility(m)[0], breadth)
            rough[mint] = score(m, f, None, None).value
    stale = [x for x in rough if fresh_security(tokens[x]) is None and (market[x].liquidity or 0) >= 5_000]
    deep = sorted(stale, key=lambda x: (x not in held, -rough[x]))[:DEEP_PER_SCAN]
    reports = await asyncio.gather(*(_try("security", safety.assess(hub, market[x], flagged), None) for x in deep))
    done = 0
    for mint in {*deep, *(x for x in rough if fresh_security(tokens[x]))}:
        report = reports[deep.index(mint)] if mint in deep else fresh_security(tokens[mint])
        await analyse(market[mint], report, breadth, predict=True)
        done += 1
    await redis().set("trending", ",".join(trending[:100]), ex=3600)
    result = {"at": now().isoformat(), "found": len(found), "updated": len(market), "analysed": done, "breadth": breadth}
    await redis().hset("scan", mapping={k: "" if v is None else str(v) for k, v in result.items()})
    await publish("market", {"type": "scan", **result})
    return result


async def analyse_now(hub: Hub, mint: str) -> Token:
    """Full analysis on request, for any Solana token."""
    if not valid_mint(mint):
        raise AppError("This is not a Solana token address.")
    market = await enrich(hub, {}, [mint])
    if mint not in market or market[mint].liquidity is None:
        extra = [await _try("geckoterminal", hub.gecko.token(mint), None)]
        if hub.birdeye:
            extra.append(await _try("birdeye", hub.birdeye.token(mint), None))
        for e in filter(None, extra):
            market[mint] = market[mint].merge(e) if mint in market else e
    if mint not in market or market[mint].price is None:
        raise NotFound("No provider knows a market for this address.")
    await store(market)
    async with session() as s:
        t, flagged = await s.get_one(Token, mint), await flagged_wallets(s)
        breadth = await redis().hget("scan", "breadth")
    report = fresh_security(t) or await safety.assess(hub, market[mint], flagged)
    await analyse(market[mint], report, float(breadth) if breadth else None, predict=False)
    async with session() as s:
        return await s.get_one(Token, mint)


async def find(hub: Hub, query: str) -> list[TokenMarket]:
    """By symbol or name. Several tokens can have the same symbol, so the customer chooses."""
    return sorted(await hub.jupiter.search(query), key=lambda m: m.liquidity or 0, reverse=True)[:8]


async def resolve_predictions(hub: Hub) -> int:
    async with session() as s:
        rows = await ledger.due(s)
    if not rows:
        return 0
    mints = list({p.mint for p in rows})
    try:
        prices = {m.mint: m for m in await hub.dexscreener.tokens(mints)}
        answered = True
    except AppError:
        prices, answered = {}, False
    async with session() as s:
        n = 0
        for p in rows:
            m = prices.get(p.mint)
            n += await ledger.resolve(s, p, m.price if m else None, m.liquidity if m else None, answered) is not None
    return n


_STOP = {"the", "and", "coin", "token", "solana", "sol", "official", "pump", "fun", "inu", "for", "you", "meme", "usd", "wrapped", "with", "from"}


async def narratives(s: AsyncSession, hours: int = 24) -> list[dict[str, Any]]:
    """Words that several new tokens share, with the volume behind them. An observation, not a recommendation."""
    rows = (
        await s.execute(
            select(Token.name, Token.market, Token.mint)
            .where(or_(Token.first_seen > now() - timedelta(hours=hours), Token.score > 60), Token.last_seen > now() - timedelta(hours=hours))
            .limit(3000)
        )
    ).all()
    count: Counter[str] = Counter()
    volume: dict[str, float] = defaultdict(float)
    for name, market, _ in rows:
        for w in set(re.findall(r"[a-z]{3,}", name.lower())) - _STOP:
            count[w] += 1
            volume[w] += market.get("volume_1h") or 0
    top = sorted((w for w, n in count.items() if n >= 3), key=lambda w: volume[w] * count[w] ** 0.5, reverse=True)[:12]
    return [{"word": w, "tokens": count[w], "volume_1h": round(volume[w])} for w in top]


async def cleanup(s: AsyncSession) -> None:
    """Snapshots older than 45 days, and tokens nobody needs. Predictions stay for ever."""
    from sqlalchemy import delete

    await s.execute(delete(Snapshot).where(Snapshot.ts < now() - timedelta(days=45)))
