"""python -m reportintel check

Asks every outside service real questions and says what works. It spends nothing and signs nothing: the swap at the end is built for a stranger's
public address, inspected with the signer's own rules and simulated on the blockchain, never sent."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from .config import settings
from .core import Core
from .providers.jupiter import SwapPlan
from .providers.models import TokenMarket
from .providers.rpc import TOKEN_2022, TOKEN_PROGRAM, WSOL
from .signer.inspect import JUPITER, inspect
from .signer.service import OwnRpc, Signer
from .trading.chain import read_fill
from .trading.settings import preset

USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
BONK = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
SOL = 10**9


class Missing(Exception):
    """Not an error: this service is optional or not configured."""


def shape(rows: list[TokenMarket], *must: str) -> str:
    """Shows which fields a provider really fills. A field that is empty everywhere usually means that the provider renamed it."""
    if not rows:
        raise ValueError("no tokens in the answer")
    filled = {f: sum(getattr(r, f) is not None for r in rows) for f in must}
    if empty := [f for f, n in filled.items() if n == 0]:
        raise ValueError(f"{len(rows)} tokens, but never a value for: {', '.join(empty)}")
    return f"{len(rows)} tokens; " + ", ".join(f"{f} {n * 100 // len(rows)}%" for f, n in filled.items())


async def run() -> int:
    s, core, failed = settings(), Core(), 0
    hub, state = core.hub, dict[str, Any]()

    async def step(name: str, job: Callable[[], Awaitable[str]]) -> None:
        nonlocal failed
        t = time.monotonic()
        try:
            mark, text = "OK     ", await asyncio.wait_for(job(), 60)
        except Missing as e:
            mark, text = "skipped", str(e)
        except Exception as e:
            failed += 1
            mark, text = "FAILED ", f"{type(e).__name__}: {str(getattr(e, 'message', None) or e)[:300]}"
        print(f"{mark} {name:<34} {time.monotonic() - t:5.1f}s  {text}", flush=True)

    async def rpc() -> str:
        blockhash, height = await hub.rpc.latest_blockhash()
        genesis = await hub.rpc.call("getGenesisHash")
        if genesis != "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d":
            raise ValueError(f"this is not mainnet (genesis {genesis})")
        return f"mainnet, block height {height}, newest blockhash {blockhash[:8]}…"

    async def mint() -> str:
        a = await hub.rpc.accounts([USDC, BONK])
        if any(x is None or x["owner"] not in (TOKEN_PROGRAM, TOKEN_2022) for x in a):
            raise ValueError("known mint accounts could not be read")
        return "mint accounts readable"

    async def accounts() -> str:
        """Without this request nobody can sell a whole position or withdraw a token."""
        return f"{len(await hub.rpc.token_accounts('9WzDXwBbmkg8ZTbNMqUxvQRAyrZzDsGYdLVL9zYtAWWM'))} token accounts of a known wallet"

    async def holders() -> str:
        return f"{len(await hub.rpc.largest_accounts(BONK))} largest holders"

    async def recent() -> str:
        return shape(await hub.jupiter.recent(), "price", "liquidity", "decimals", "holders")

    async def trending() -> str:
        rows = await hub.jupiter.trending()
        return shape(
            rows, "price", "market_cap", "liquidity", "holders", "volume_1h", "change_1h", "buys_1h", "sells_1h", "traders_1h", "top_holders_pct"
        )

    async def prices() -> str:
        p = await hub.jupiter.prices([WSOL, BONK])
        if len(p) != 2 or not 1 < p[WSOL] < 100_000:
            raise ValueError(f"implausible prices {p}")
        return f"SOL ${p[WSOL]:.2f}"

    async def quote() -> str:
        out, impact = await hub.jupiter.quote(WSOL, USDC, SOL // 10)
        if not out or impact is None:
            raise ValueError(f"out {out}, impact {impact}")
        return f"0.1 SOL = {out / 1e6:.2f} USDC, price impact {impact:.3f}%"

    async def dex() -> str:
        return shape(await hub.dexscreener.tokens([BONK, USDC]), "price", "liquidity", "volume_24h", "buys_1h", "pool") + (
            f"; {len(await hub.dexscreener.promoted())} promoted"
        )

    async def gecko() -> str:
        rows = await hub.gecko.trending()
        text = shape(rows, "price", "liquidity", "volume_24h", "pool")
        pool = next(r.pool for r in rows if r.pool)
        return f"{text}; {len(await hub.gecko.candles(pool, '5m'))} candles"

    async def birdeye() -> str:
        if hub.birdeye is None:
            raise Missing("no key")
        m = await hub.birdeye.token(BONK)
        return shape([m] if m else [], "price")

    async def telegram() -> str:
        if not s.telegram_token:
            raise Missing("RI_TELEGRAM_TOKEN is empty")
        async with httpx.AsyncClient(timeout=20) as c:
            r = (await c.get(f"{s.telegram_url}/bot{s.telegram_token}/getMe")).json()
        if not r.get("ok"):
            raise ValueError("Telegram refuses the token")
        if r["result"]["username"].lower() != s.telegram_bot_username.lower():
            raise ValueError(f"RI_TELEGRAM_BOT_USERNAME should be {r['result']['username']}")
        return "@" + r["result"]["username"]

    async def stripe() -> str:
        if not s.stripe_secret_key:
            raise Missing("RI_STRIPE_SECRET_KEY is empty")
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(f"{s.stripe_url}/v1/balance", auth=(s.stripe_secret_key, ""))
        if r.status_code != 200:
            raise ValueError(f"Stripe answers {r.status_code}")
        return "live" if r.json().get("livemode") else "test mode"

    async def signer() -> str:
        if not await core.signer.healthy():
            raise Missing(f"no answer from {s.signer_url}")
        return "answers"

    async def fill() -> str:
        """Reads a real swap of somebody and finds an address with enough SOL for the simulation."""
        read, holders_ = 0, state.setdefault("holders", [])
        for row in [x for x in await hub.rpc.signatures(JUPITER, 40) if not x.get("err")][:15]:
            tx = await hub.rpc.transaction(row["signature"])
            if not tx:
                continue
            first = tx["transaction"]["message"]["accountKeys"][0]
            who = first["pubkey"] if isinstance(first, dict) else first
            read_fill(tx, who, USDC)
            read += 1
            account = await hub.rpc.account(who)
            if not account or account["owner"] != "1" * 32 or account["lamports"] < SOL // 20:
                continue
            state.setdefault("who", who)
            for b in tx["meta"].get("postTokenBalances") or []:
                if b.get("owner") == who and b["mint"] not in (WSOL, USDC) and int(b["uiTokenAmount"]["amount"]) > 1000:
                    holders_.append((who, b["mint"]))
            if len(holders_) >= 3:
                break
        if "who" in state:
            return f"{read} real swaps read"
        raise ValueError(f"{read} swaps read, but no address with enough SOL among them")

    def swap(side: str, mint_: str) -> Callable[[], Awaitable[str]]:
        async def job() -> str:
            if "who" not in state:
                raise Missing("no address for the simulation")
            t, who, mint, amount = preset("balanced"), state["who"], mint_, SOL // 100
            if side == "sell":
                for who, mint in state["holders"]:
                    amount = max((a["raw"] for a in await hub.rpc.token_accounts(who) if a["mint"] == mint), default=0)
                    if amount > 1000:
                        break
                else:
                    raise Missing("found nobody who holds a token now; run it again")
            p = await core.engine.prepare(side, mint, amount, t, who, None, close=side == "sell")
            plan: SwapPlan = p.plan
            _, fee = inspect(p.tx, who, side, amount, plan.min_out, int(t.max_slippage_bps))
            own = Signer("x" * 32, ":memory:", OwnRpc(s.rpc_list))
            await own._simulate(p.tx, who, side, mint, p.token_program, amount, plan.min_out, int(t.max_slippage_bps), fee)
            return f"built, accepted by the signer's rules and simulated on mainnet; route {' + '.join(plan.route)}, priority fee {fee} lamports"

        return job

    print("Real requests to every service. Nothing is signed, sent or paid.\n")
    await step("Solana RPC", rpc)
    await step("Solana RPC: mint accounts", mint)
    await step("Solana RPC: tokens of a wallet", accounts)
    await step("Solana RPC: holders (optional)", holders)
    await step("Jupiter: new tokens", recent)
    await step("Jupiter: trending tokens", trending)
    await step("Jupiter: prices", prices)
    await step("Jupiter: quote", quote)
    await step("DexScreener", dex)
    await step("GeckoTerminal", gecko)
    await step("Birdeye (optional)", birdeye)
    await step("Reading real transactions", fill)
    await step("Purchase of BONK, simulated", swap("buy", BONK))
    await step("Purchase of USDC, simulated", swap("buy", USDC))
    await step("Sale, simulated", swap("sell", ""))
    await step("Telegram", telegram)
    await step("Stripe (optional)", stripe)
    await step("Signer", signer)
    await core.close()
    print("\nEverything that was checked works." if not failed else f"\n{failed} checks failed.")
    return 1 if failed else 0
