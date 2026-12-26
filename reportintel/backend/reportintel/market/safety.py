"""Security report for one token, from the blockchain where possible. A check without data is "unknown", never "ok"."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field
from solders.pubkey import Pubkey

from ..cache import cached
from ..clock import now
from ..errors import AppError
from ..providers.hub import Hub
from ..providers.models import TokenMarket
from ..providers.rpc import LAMPORTS, WSOL

Status = Literal["ok", "warn", "danger", "unknown"]


class Check(BaseModel):
    id: str
    label: str
    status: Status
    detail: str
    critical: bool = False  # reason enough never to buy automatically


class Safety(BaseModel):
    risk: int  # 0 to 100
    level: str  # lower, medium, high, extreme. There is no "safe".
    checks: list[Check]
    blockers: list[str]
    top10_pct: float | None = None
    unknown: int = 0
    checked_at: datetime = Field(default_factory=now)


class Holders(BaseModel):
    top10_pct: float  # share of the ten largest wallets, without pools and other program accounts
    program_pct: float
    largest_pct: float
    equal_sized: int
    owners: list[str]


def _controlled_by_program(owner: str) -> bool:
    """Pools, vaults and lockers are program addresses. Those lie off the curve, so nobody has a key for them."""
    return not Pubkey.from_string(owner).is_on_curve()


async def holders(hub: Hub, mint: str, supply: int) -> Holders:
    top = await hub.rpc.largest_accounts(mint)
    accounts = await hub.rpc.accounts([a["address"] for a in top])
    per_owner: dict[str, int] = {}
    for a in accounts:
        if a:
            info = a["data"]["parsed"]["info"]
            per_owner[info["owner"]] = per_owner.get(info["owner"], 0) + int(info["tokenAmount"]["amount"])
    people = sorted(((v, k) for k, v in per_owner.items() if not _controlled_by_program(k)), reverse=True)
    sizes = [v for v, _ in people if v > supply * 0.003]
    equal = max((sum(1 for y in sizes if abs(y - x) <= x * 0.005) for x in sizes), default=0)
    total = max(supply, 1)
    return Holders(
        top10_pct=100 * sum(v for v, _ in people[:10]) / total,
        largest_pct=100 * (people[0][0] if people else 0) / total,
        program_pct=100 * sum(v for k, v in per_owner.items() if _controlled_by_program(k)) / total,
        equal_sized=equal,
        owners=[k for _, k in people],
    )


def mint_checks(account: dict[str, Any] | None) -> list[Check]:
    if account is None or not isinstance(account.get("data"), dict):
        return [Check(id="mint", label="Mint account", status="unknown", detail="The blockchain did not deliver the token's account.")]
    info = account["data"]["parsed"]["info"]
    out = []
    a = info.get("mintAuthority")
    out.append(
        Check(
            id="mint_authority",
            label="Mint authority",
            status="danger" if a else "ok",
            critical=bool(a),
            detail="Somebody can create any number of new tokens." if a else "Nobody can create new tokens.",
        )
    )
    a = info.get("freezeAuthority")
    out.append(
        Check(
            id="freeze_authority",
            label="Freeze authority",
            status="danger" if a else "ok",
            critical=bool(a),
            detail="Somebody can freeze wallets, which makes selling impossible." if a else "Nobody can freeze wallets.",
        )
    )
    risky = []
    for e in info.get("extensions") or []:
        name, state = e.get("extension"), e.get("state") or {}
        fee = ((state.get("newerTransferFee") or {}).get("transferFeeBasisPoints") or 0) if name == "transferFeeConfig" else 0
        if name == "permanentDelegate" and state.get("delegate"):
            risky.append("somebody can take tokens out of every wallet")
        elif name == "transferHook" and state.get("programId"):
            risky.append("a foreign program can block transfers")
        elif name == "defaultAccountState" and state.get("accountState") == "frozen":
            risky.append("new wallets start frozen")
        elif name == "nonTransferable":
            risky.append("the token cannot be transferred")
        elif name == "pausableConfig":
            risky.append("trading can be paused")
        elif fee:
            risky.append(f"every transfer costs {fee / 100:.2f}%")
    out.append(
        Check(
            id="permissions",
            label="Token permissions",
            status="danger" if risky else "ok",
            critical=bool(risky),
            detail=("Special powers: " + "; ".join(risky) + ".") if risky else "No special powers in the token program.",
        )
    )
    return out


def market_checks(m: TokenMarket) -> list[Check]:
    out = []
    liq = m.liquidity
    if liq is None:
        out.append(Check(id="liquidity", label="Liquidity", status="unknown", detail="No provider reports the liquidity."))
    else:
        ratio = liq / m.market_cap if m.market_cap else None
        bad, thin = liq < 5_000, liq < 20_000 or (ratio is not None and ratio < 0.02)
        out.append(
            Check(
                id="liquidity",
                label="Liquidity",
                status="danger" if bad else "warn" if thin else "ok",
                critical=bad,
                detail=f"${liq:,.0f} in the pool" + (f", {ratio:.1%} of the market capitalisation." if ratio else "."),
            )
        )
    if m.pool_created_at is None:
        out.append(Check(id="age", label="Age", status="unknown", detail="It is not known since when this token has been traded."))
    else:
        minutes = max(0.0, (now() - m.pool_created_at).total_seconds() / 60)
        text = f"{minutes:.0f} minutes" if minutes < 120 else f"{minutes / 60:.0f} hours" if minutes < 2880 else f"{minutes / 1440:.0f} days"
        young = "danger" if minutes < 60 else "warn" if minutes < 1440 else "ok"
        out.append(
            Check(
                id="age",
                label="Age",
                status=young,
                detail=f"Traded for {text}." + ("" if young == "ok" else " There is hardly any history to judge it by."),
            )
        )
    if m.liquidity_change_1h is not None and m.liquidity_change_1h < -20:
        out.append(
            Check(
                id="liquidity_drain",
                label="Liquidity movement",
                status="danger",
                critical=m.liquidity_change_1h < -50,
                detail=f"Liquidity fell by {-m.liquidity_change_1h:.0f}% within an hour.",
            )
        )
    signs = []
    if m.volume_1h and liq and m.volume_1h / liq > 15:
        signs.append(f"the hourly volume is {m.volume_1h / liq:.0f} times the liquidity")
    trades, traders = (m.buys_1h or 0) + (m.sells_1h or 0), m.traders_1h or ((m.buyers_1h or 0) + (m.sellers_1h or 0)) or None
    if trades > 100 and traders and trades / traders > 8:
        signs.append(f"{trades / traders:.0f} trades per wallet")
    if m.organic_volume_share_1h is not None and (m.volume_1h or 0) > 20_000 and m.organic_volume_share_1h < 0.05:
        signs.append("hardly any volume from ordinary wallets")
    known = traders is not None or m.organic_volume_share_1h is not None
    out.append(
        Check(
            id="wash",
            label="Wash trading",
            status=("danger" if len(signs) > 1 else "warn") if signs else "ok" if known else "unknown",
            detail=("Signs: " + "; ".join(signs) + ".")
            if signs
            else "No signs in the available figures."
            if known
            else "The number of trading wallets is not known.",
        )
    )
    if m.flagged_suspicious:
        out.append(Check(id="flagged", label="Provider warning", status="danger", critical=True, detail="Jupiter marks this token as suspicious."))
    if m.dev_pct is not None:
        out.append(
            Check(
                id="developer",
                label="Developer wallet",
                status="danger" if m.dev_pct > 15 else "warn" if m.dev_pct > 5 else "ok",
                detail=f"The developer holds {m.dev_pct:.1f}%.",
            )
        )
    else:
        out.append(Check(id="developer", label="Developer wallet", status="unknown", detail="The developer's wallet could not be identified."))
    return out


def holder_checks(h: Holders | None, m: TokenMarket, flagged: set[str]) -> list[Check]:
    if h is None and m.top_holders_pct is None:
        return [Check(id="holders", label="Concentration", status="unknown", detail="The distribution of holders is not known.")]
    top = h.top10_pct if h else m.top_holders_pct or 0.0
    out = [
        Check(
            id="holders",
            label="Concentration",
            status="danger" if top > 50 else "warn" if top > 25 else "ok",
            critical=top > 80,
            detail=f"The largest wallets hold {top:.0f}% of all tokens" + (", pools not counted." if h else " according to Jupiter."),
        )
    ]
    if h:
        out.append(
            Check(
                id="cluster",
                label="Wallet clusters",
                status="warn" if h.equal_sized >= 4 else "ok",
                detail=f"{h.equal_sized} large wallets hold almost the same amount."
                if h.equal_sized >= 4
                else "No group of large wallets with equal amounts.",
            )
        )
        bad = flagged & set(h.owners)
        if flagged:
            out.append(
                Check(
                    id="malicious",
                    label="Known bad wallets",
                    status="danger" if bad else "ok",
                    critical=bool(bad),
                    detail=f"{len(bad)} large holders are on the platform's block list." if bad else "No large holder is on the block list.",
                )
            )
    return out


async def sell_check(hub: Hub, m: TokenMarket) -> Check:
    """Asks for a real price to sell about 0.2 SOL worth of the token. A token that cannot be sold has no route or a very bad price."""
    label = "Can be sold"
    if not m.price or m.decimals is None:
        return Check(id="sell", label=label, status="unknown", detail="Price or decimals are missing.")
    try:
        sol = (await hub.jupiter.prices([WSOL])).get(WSOL)
        if not sol:
            raise AppError("no SOL price")
        raw = int(0.2 * sol / m.price * 10**m.decimals)
        out, _ = await hub.jupiter.quote(m.mint, WSOL, raw)
    except AppError as e:
        no_route = "HTTP 400" in e.message or "HTTP 404" in e.message
        return Check(
            id="sell",
            label=label,
            status="danger" if no_route else "unknown",
            critical=no_route,
            detail="There is no way to sell this token now." if no_route else "The test price could not be fetched.",
        )
    share = out / (0.2 * LAMPORTS)
    if share < 0.6:
        return Check(id="sell", label=label, status="danger", critical=True, detail=f"A small sale would bring only {share:.0%} of the market price.")
    return Check(id="sell", label=label, status="warn" if share < 0.9 else "ok", detail=f"A small sale would bring {share:.0%} of the market price.")


LOWEST = 10  # a token that passes every check can still lose everything
_POINTS: dict[str, int] = {"ok": 0, "unknown": 6, "warn": 14, "danger": 32}


ESSENTIAL = ("mint_authority", "freeze_authority", "permissions", "sell")


def unproven(checks: list[Check]) -> list[str]:
    """Essential checks without a result, including those that are missing altogether."""
    known = {c.id for c in checks if c.status != "unknown"}
    return [x for x in ESSENTIAL if x not in known]


def summarise(checks: list[Check], top10: float | None = None) -> Safety:
    blockers = [c.detail for c in checks if c.critical and c.status == "danger"]
    risk = min(100, max(LOWEST, sum(_POINTS[c.status] for c in checks)))
    if any(c.status == "danger" for c in checks):
        risk = max(risk, 50)  # one serious finding outweighs any number of passed checks
    if unproven(checks):
        risk = max(risk, 60)  # not being able to check the essentials is itself a high risk
    if blockers:
        risk = max(risk, 85)
    level = "extreme" if risk >= 75 else "high" if risk >= 50 else "medium" if risk >= 25 else "lower"
    return Safety(risk=risk, level=level, checks=checks, blockers=blockers, top10_pct=top10, unknown=sum(c.status == "unknown" for c in checks))


async def assess(hub: Hub, m: TokenMarket, flagged: set[str]) -> Safety:
    account, chain, h = None, True, None
    try:
        account = await hub.rpc.account(m.mint)
    except AppError:
        chain = False
    checks = mint_checks(account)
    if not chain and m.mint_authority_disabled is not None and m.freeze_authority_disabled is not None:
        # Second source when no RPC endpoint answers. Special permissions stay unknown then.
        checks = [
            Check(
                id=i,
                label=n,
                status="ok" if off else "danger",
                critical=not off,
                detail=("Switched off" if off else "Active") + " according to Jupiter.",
            )
            for i, n, off in (
                ("mint_authority", "Mint authority", m.mint_authority_disabled),
                ("freeze_authority", "Freeze authority", m.freeze_authority_disabled),
            )
        ]
        checks.append(Check(id="permissions", label="Token permissions", status="unknown", detail="The blockchain could not be read."))
    if account and isinstance(account.get("data"), dict):
        supply = int(account["data"]["parsed"]["info"]["supply"])

        async def load() -> dict[str, Any]:
            return (await holders(hub, m.mint, supply)).model_dump()

        try:
            h = Holders(**await cached(f"holders:{m.mint}", 600, load))
        except (AppError, KeyError, TypeError, ValueError):
            h = None
    checks += holder_checks(h, m, flagged) + market_checks(m) + [await sell_check(hub, m)]
    return summarise(checks, h.top10_pct if h else m.top_holders_pct)
