"""Meme coin scoring. Activity and risk are separate: being popular never makes a token safer.

Every flag names its evidence and threshold. Missing data is reported as unknown and never counts as good news.
"""

from collections.abc import Iterable
from typing import Any

from ..clock import now
from ..market import universe
from ..models import DexPair, HolderInfo

# flag: (label, risk points)
FLAGS = {
    "no_sells": ("Possible honeypot", 45), "liquidity_drop": ("Liquidity is leaving", 40), "wash": ("Suspicious trading", 25),
    "copycat": ("Copycat name", 30), "thin": ("Very little liquidity", 28), "low": ("Low liquidity", 14),
    "concentrated": ("Few holders own most of it", 30), "new": ("Brand new", 22), "young": ("Less than a week old", 10),
    "overvalued": ("Value far above liquidity", 16), "spike": ("Extreme price move", 14), "crash": ("Price collapsed", 25),
    "promoted": ("Paid promotion", 8), "no_links": ("No website or social links", 8), "one_sided": ("One-sided trading", 10),
}
KNOWN = {s for s, c in universe.SYMBOL_TO_COIN.items()}
KNOWN_NAMES = {n.lower() for _, n in universe.CRYPTO.values()}


def _pct(a: float, b: float) -> float:
    return (a / b - 1) * 100


def risk_flags(pair: DexPair, history: list[dict[str, Any]] | None = None, holders: HolderInfo | None = None,
               promoted: str | None = None, official: Iterable[str] = ()) -> tuple[list[dict[str, Any]], list[str]]:
    flags: list[dict[str, Any]] = []
    unknown: list[str] = []

    def add(key: str, text: str) -> None:
        label, points = FLAGS[key]
        flags.append({"key": key, "label": label, "points": points, "evidence": text})

    buys, sells = pair.buys_24h, pair.sells_24h
    if buys is None or sells is None:
        unknown.append("Number of buys and sells")
    else:
        if buys >= 50 and sells <= max(2, buys * 0.02):
            add("no_sells", f"{buys} buys but only {sells} sells in 24 h. Holders may be unable to sell.")
        elif buys + sells >= 100 and (sells < buys * 0.35 or buys < sells * 0.35):
            add("one_sided", f"{buys} buys against {sells} sells in 24 h")

    liq = pair.liquidity
    if liq is None:
        unknown.append("Liquidity")
    else:
        if liq < 25_000:
            add("thin", f"${liq:,.0f} in the pool (below $25,000). A small sale can move the price a lot.")
        elif liq < 100_000:
            add("low", f"${liq:,.0f} in the pool (below $100,000)")
        if pair.volume_24h is not None and liq > 0:
            turnover = pair.volume_24h / liq
            trades = (buys or 0) + (sells or 0)
            balanced = trades > 500 and abs((buys or 0) - (sells or 0)) < trades * 0.01
            if turnover > 50 or (turnover > 15 and balanced):
                add("wash", f"24 h volume is {turnover:.0f} times the liquidity" + (" with almost equal buys and sells" if balanced else "")
                    + ". This pattern is typical of wash trading.")
        cap = pair.market_cap or pair.fdv
        if cap and liq / cap < 0.02:
            add("overvalued", f"Liquidity is {liq / cap * 100:.1f}% of the ${cap:,.0f} valuation (below 2%). Most holders could not exit near this price.")

    old = [h for h in history or [] if h["liquidity"]]
    if liq is not None and old:
        peak = max(old, key=lambda h: h["liquidity"])
        fall = _pct(liq, peak["liquidity"])
        if fall < -30:
            hours = max((now() - peak["ts"]) / 3600, 0.1)
            add("liquidity_drop", f"Liquidity fell {abs(fall):.0f}% in {hours:.1f} h, from ${peak['liquidity']:,.0f} to ${liq:,.0f}")

    if pair.created_at is None:
        unknown.append("Pool age")
    else:
        hours = (now() - pair.created_at) / 3600
        if hours < 24:
            add("new", f"Pool created {hours:.0f} h ago. There is no track record.")
        elif hours < 168:
            add("young", f"Pool created {hours / 24:.0f} days ago")

    symbol = pair.base_symbol.upper().lstrip("$")
    if pair.base_address not in official and (symbol in KNOWN or pair.base_name.lower().strip() in KNOWN_NAMES):
        add("copycat", f"Uses the name of the established coin {symbol}, but it is a different token at a different address")

    moves = [m for m in (pair.change_1h, pair.change_24h) if m is not None]
    if not moves:
        unknown.append("Price changes")
    elif min(moves) < -60:
        add("crash", f"Price fell {abs(min(moves)):.0f}% within 24 h")
    elif (pair.change_1h or 0) > 60 or (pair.change_24h or 0) > 200:
        add("spike", f"Price rose {max(moves):.0f}% within 24 h. Such moves often reverse.")

    if holders and holders.top10_pct is not None:
        if holders.top10_pct > 50:
            add("concentrated", f"The 10 largest wallets hold {holders.top10_pct:.0f}% of the supply (above 50%; can include exchanges and pools)")
    else:
        unknown.append("Holder concentration")
    if promoted or pair.boosts:
        add("promoted", "Somebody paid to boost this token on DexScreener. Visibility is bought, not earned."
            if promoted == "boost" or pair.boosts else "Somebody paid for a DexScreener profile for this token")
    if pair.url and "dexscreener" in pair.url:
        if not pair.websites and not pair.socials:
            add("no_links", "No website or social account is listed")
    else:
        unknown.append("Website and social links")
    unknown.append("Contract safety (mint, freeze and tax rules are not checked)")
    return sorted(flags, key=lambda f: -f["points"]), unknown


def signals(pair: DexPair, history: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """What is happening now, without judging whether it is good."""
    out: list[dict[str, Any]] = []

    def add(key: str, label: str, points: float, text: str, direction: str = "neutral") -> None:
        out.append({"key": key, "label": label, "points": round(points, 1), "evidence": text, "direction": direction})

    v1, v24 = pair.volume_1h, pair.volume_24h
    if v1 is not None and v24 and v24 > 1000:
        pace = v1 / (v24 / 24)
        if pace > 1.8:
            add("volume", "Volume rising", min(30, 10 * pace), f"The last hour traded {pace:.1f} times the daily average pace", "up")
    if v24 and v24 > 1e6:
        add("active", "Heavily traded", min(25, 8 * (v24 / 1e6) ** 0.5), f"${v24 / 1e6:.1f}M traded in 24 h")
    for change, label, limit in ((pair.change_1h, "1 h", 10), (pair.change_24h, "24 h", 30)):
        if change is not None and abs(change) > limit:
            add(f"move_{label[:-2]}h", "Unusual price move", min(25, abs(change) / limit * 8), f"{change:+.0f}% in {label}", "up" if change > 0 else "down")
    if pair.change_1h is not None and pair.change_6h is not None and pair.change_1h * pair.change_6h < 0 and min(
            abs(pair.change_1h), abs(pair.change_6h)) > 8:
        add("swing", "Abnormal volatility", 15, f"{pair.change_6h:+.0f}% in 6 h, then {pair.change_1h:+.0f}% in the last hour")
    if pair.created_at and now() - pair.created_at < 86400:
        add("listing", "New listing", 15, f"First traded {(now() - pair.created_at) / 3600:.0f} h ago")
    old = [h for h in history or [] if h["liquidity"]]
    if old and pair.liquidity:
        change = _pct(pair.liquidity, old[0]["liquidity"])
        if abs(change) > 15:
            add("liquidity", "Liquidity change", min(20, abs(change) / 3), f"Liquidity {change:+.0f}% since first seen", "up" if change > 0 else "down")
    return sorted(out, key=lambda s: -s["points"])


def assess(pair: DexPair, history: list[dict[str, Any]] | None = None, holders: HolderInfo | None = None,
           promoted: str | None = None, official: Iterable[str] = ()) -> dict[str, Any]:
    flags, unknown = risk_flags(pair, history, holders, promoted, official)
    found = signals(pair, history)
    # Risk starts at 25: every token of this kind is speculative even without a single flag.
    risk = min(100, 25 + sum(f["points"] for f in flags))
    level = "extreme" if risk >= 75 else "high" if risk >= 50 else "elevated"
    checks = 8
    missing = len(unknown) - 1
    return {"pair": pair.model_dump(), "risk": risk, "risk_level": level, "flags": flags,
            "activity": round(min(100, sum(s["points"] for s in found)), 1), "signals": found, "unknown": unknown,
            "data_quality": "good" if missing <= 1 else "partial" if missing <= 3 else "poor", "checks": checks,
            "promoted": bool(promoted or pair.boosts), "holders": holders.model_dump() if holders else None}
