"""Connecting Phantom, creating the trading wallet, and the authorisation the customer signs."""

import json
import secrets
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from solders.pubkey import Pubkey
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import audit, identity
from .cache import cached, redis
from .clock import now
from .crypt import sha256
from .db import session
from .errors import AppError, NotAllowed
from .licensing import service as licensing
from .models import Customer, Position, Token, Wallet
from .providers.hub import Hub
from .providers.rpc import LAMPORTS, WSOL
from .signer.mandate import Mandate, expiry, verify
from .trading.engine import profile, wallet_of
from .trading.settings import TradingSettings
from .trading.signer_client import SignerClient

CHALLENGE_TTL = 600


async def _challenge(kind: str, customer_id: uuid.UUID, body: dict[str, Any]) -> None:
    await redis().set(f"sign:{kind}:{customer_id}", json.dumps(body), ex=CHALLENGE_TTL)


async def _take(kind: str, customer_id: uuid.UUID) -> dict[str, Any]:
    raw = await redis().getdel(f"sign:{kind}:{customer_id}")
    if not raw:
        raise AppError("This request has expired. Please start again.")
    return json.loads(raw)


def connect_text(owner: str, nonce: str) -> str:
    return (
        f"Connect this wallet to ReportIntel.\n\nOwner: {owner}\nNonce: {nonce}\n\n"
        "This proves that the wallet is yours. It moves no funds and allows no trades."
    )


async def begin_connect(customer: Customer, address: str) -> str:
    try:
        if not Pubkey.from_string(address).is_on_curve():
            raise ValueError
    except ValueError as e:
        raise AppError("This is not a wallet address.") from e
    text = connect_text(address, secrets.token_hex(16))
    await _challenge("connect", customer.id, {"address": address, "text": text})
    return text


async def finish_connect(customer: Customer, signature: str) -> Wallet:
    c = await _take("connect", customer.id)
    if not verify(c["address"], c["text"], signature):
        raise AppError("The signature does not belong to this wallet.")
    try:
        async with session() as s:
            old = await wallet_of(s, customer.id, "external")
            if old and old.address == c["address"]:
                return old
            if old:
                old.disconnected_at = now()
                await s.flush()
            w = Wallet(customer_id=customer.id, address=c["address"], kind="external")
            s.add(w)
            audit.record(s, "customer", "wallet.connected", customer.id, address=w.address)
            return w
    except IntegrityError as e:
        raise AppError("This wallet is already connected to another account.") from e


async def disconnect(customer: Customer) -> None:
    async with session() as s:
        w = await wallet_of(s, customer.id, "external")
        if w is None:
            raise AppError("No wallet is connected.")
        w.disconnected_at = now()
        audit.record(s, "customer", "wallet.disconnected", customer.id, address=w.address)


async def begin_trading_wallet(customer: Customer) -> str:
    async with session() as s:
        (await licensing.access(s, customer.id)).need("auto_trading")
        if not identity.risk_ok(customer):
            raise NotAllowed("Please read and accept the risk notice in the bot first (/start).")
        owner = await wallet_of(s, customer.id, "external")
        if owner is None:
            raise AppError("Please connect Phantom first. Withdrawals will go only to that wallet.")
        if await wallet_of(s, customer.id, "trading"):
            raise AppError("You already have a trading wallet.")
    text = (
        f"Create my ReportIntel trading wallet.\n\nOwner: {owner.address}\nNonce: {secrets.token_hex(16)}\n\n"
        "Withdrawals from it can go only to the owner address. This address cannot be changed later."
    )
    await _challenge("create", customer.id, {"owner": owner.address, "text": text})
    return text


async def finish_trading_wallet(signer: SignerClient, customer: Customer, signature: str) -> Wallet:
    c = await _take("create", customer.id)
    if not verify(c["owner"], c["text"], signature):
        raise AppError("The signature does not belong to this wallet.")
    address = (await signer.call("/create", owner=c["owner"], message=c["text"], signature=signature))["address"]
    try:
        async with session() as s:
            w = Wallet(customer_id=customer.id, address=address, kind="trading", owner_address=c["owner"])
            s.add(w)
            audit.record(s, "customer", "trading_wallet.created", customer.id, address=address, owner=c["owner"])
            return w
    except IntegrityError as e:
        raise AppError("You already have a trading wallet.") from e


async def begin_mandate(customer: Customer, days: int) -> dict[str, Any]:
    """The authorisation always contains the limits that are set at this moment."""
    if not 1 <= days <= 90:
        raise AppError("The authorisation can be valid for 1 to 90 days.")
    async with session() as s:
        (await licensing.access(s, customer.id)).need("auto_trading")
        w = await wallet_of(s, customer.id, "trading")
        if w is None or not w.owner_address:
            raise AppError("Please create the trading wallet first.")
        t = TradingSettings(**(await profile(s, customer.id)).params)
    m = Mandate(
        owner=w.owner_address,
        wallet=w.address,
        max_trade_lamports=round(t.max_trade_sol * LAMPORTS),
        max_day_lamports=round(t.max_daily_sol * LAMPORTS),
        max_slippage_bps=t.max_slippage_bps,
        expires=expiry(days),
        nonce=secrets.token_hex(16),
    )
    await _challenge("mandate", customer.id, m.model_dump())
    return {"text": m.text(), "owner": m.owner}


async def finish_mandate(signer: SignerClient, customer: Customer, signature: str) -> datetime:
    m = Mandate(**await _take("mandate", customer.id))
    await signer.call("/authorise", mandate=m.model_dump(), signature=signature)
    until = datetime.fromtimestamp(m.expires, UTC)
    async with session() as s:
        p = await profile(s, customer.id, for_update=True)
        p.mandate, p.mandate_expires = m.model_dump(), until
        audit.record(s, "customer", "mandate.signed", customer.id, **m.model_dump())
    return until


async def revoke_mandate(signer: SignerClient, customer: Customer) -> None:
    async with session() as s:
        w = await wallet_of(s, customer.id, "trading")
        p = await profile(s, customer.id, for_update=True)
        p.auto_enabled, p.mandate, p.mandate_expires = False, None, None
        audit.record(s, "customer", "mandate.revoked", customer.id)
    if w:
        await signer.call("/revoke", value=w.address)


def exceeds_mandate(t: TradingSettings, mandate: dict[str, Any] | None) -> bool:
    """True when the settings allow more than was signed, so a new signature is needed for them to take effect."""
    return bool(mandate) and (
        round(t.max_trade_sol * LAMPORTS) > mandate["max_trade_lamports"]
        or round(t.max_daily_sol * LAMPORTS) > mandate["max_day_lamports"]
        or t.max_slippage_bps > mandate["max_slippage_bps"]
    )


async def withdraw(signer: SignerClient, hub: Hub, customer: Customer, asset: str, amount: int | None) -> dict[str, Any]:
    """Always possible: without a subscription, during a stop, after the authorisation has ended."""
    async with session() as s:
        w = await wallet_of(s, customer.id, "trading")
        if w is None:
            raise AppError("You have no trading wallet.")
    r = await signer.call("/withdraw", address=w.address, asset=asset, amount=amount)
    async with session() as s:
        audit.record(s, "customer", "withdrawal", customer.id, asset=asset, amount=str(r["amount"]), to=r["to"], signature=r["signature"])
    from .trading.confirm import send_and_confirm

    ok = await send_and_confirm(hub, r["tx"], r["signature"], r["last_valid_height"])
    if not ok:
        raise AppError("The network did not confirm the withdrawal. The funds are still in the trading wallet. Please try again.", 503)
    return {k: r[k] for k in ("signature", "amount", "to")}


async def _names(hub: Hub, mints: list[str]) -> list[list[str | None]]:
    return [[m.mint, m.symbol, m.name, m.image] for m in await hub.jupiter.tokens(mints)]


async def holdings(hub: Hub, address: str) -> dict[str, Any]:
    """Real balances from the blockchain with market prices. A token without a price is listed without a value."""
    sol, tokens = await hub.rpc.balance(address), [t for t in await hub.rpc.token_accounts(address) if t["raw"] > 0]
    prices: dict[str, float] = {}
    known: dict[str, Any] = {}
    try:
        prices = await hub.jupiter.prices([WSOL, *(t["mint"] for t in tokens)][:200])
        async with session() as s:
            known = {x.mint: x for x in (await s.execute(select(Token).where(Token.mint.in_([t["mint"] for t in tokens])))).scalars()}
        if new := [t["mint"] for t in tokens if t["mint"] not in known][:100]:
            key = "names:" + sha256(",".join(sorted(new)))
            found = await cached(key, 3600, lambda: _names(hub, new))
            known |= {mint: SimpleNamespace(symbol=a, name=b, image=c) for mint, a, b, c in found}
    except AppError:
        pass
    rows = []
    for t in tokens:
        n, p, m = t["raw"] / 10 ** t["decimals"], prices.get(t["mint"]), known.get(t["mint"])
        rows.append(
            {
                "mint": t["mint"],
                "raw": str(t["raw"]),
                "decimals": t["decimals"],
                "amount": n,
                "price": p,
                "value": None if p is None else n * p,
                "symbol": m.symbol if m else None,
                "name": m.name if m else None,
                "image": m.image if m else None,
            }
        )
    rows.sort(key=lambda r: r["value"] or 0, reverse=True)
    sp = prices.get(WSOL)
    return {
        "address": address,
        "lamports": sol,
        "sol": sol / LAMPORTS,
        "sol_price": sp,
        "tokens": rows,
        "unpriced": sum(r["value"] is None for r in rows),
        "total": None if sp is None else sol / LAMPORTS * sp + sum(r["value"] or 0 for r in rows),
        "at": now().isoformat(),
    }


async def activity(hub: Hub, address: str) -> list[dict[str, Any]]:
    return [
        {"signature": x["signature"], "slot": x["slot"], "ok": x.get("err") is None, "time": x.get("blockTime")}
        for x in await hub.rpc.signatures(address)
    ]


async def positions_in(customer_id: uuid.UUID) -> list[Position]:
    async with session() as s:
        return list(
            (await s.execute(select(Position).where(Position.customer_id == customer_id).order_by(Position.opened_at.desc()).limit(200))).scalars()
        )
