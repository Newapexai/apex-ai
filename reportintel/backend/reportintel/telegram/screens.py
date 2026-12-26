"""Texts of the bot. Pure functions: data in, text and buttons out."""

from typing import Any

from ..clock import now
from ..models import Order, Plan, Position, Token, TradingProfile
from ..providers.rpc import LAMPORTS
from ..trading.engine import esc
from ..trading.positions import gain
from ..trading.settings import TradingSettings

Screen = tuple[str, list[Any]]
HOME = [("« Menu", "menu")]

RISK = (
    "⚠️ <b>Please read this first</b>\n\nReportIntel analyses Solana tokens and can trade with real money when you allow it.\n\n"
    "• Meme coins are extremely risky. You can lose everything you put in.\n• Scores and probabilities are estimates. They are often wrong, and nobody can promise a profit.\n"
    "• Every trade costs network fees, pool fees and price impact. A stop-loss can sell far below its limit when a price collapses.\n"
    "• Automatic trading uses a separate trading wallet. Its key is held by ReportIntel's signing service, within limits that you sign. Put in only what you can lose.\n"
    "• We never ask for your recovery phrase. Anyone who does is a thief.\n• This is not financial advice."
)

MENU = [
    [("🔍 AI Scanner", "scan"), ("🔥 Trending Tokens", "trending")],
    [("🆕 New Tokens", "new"), ("🎯 AI Opportunities", "opps")],
    [("🤖 Auto Trading", "auto"), ("📊 Analyze Token", "analyze")],
    [("👛 My Wallet", "wallet"), ("💰 My Portfolio", "portfolio")],
    [("📈 Active Positions", "positions"), ("📜 Trade History", "history")],
    [("⭐ Watchlist", "watch"), ("🔔 Notifications", "alerts")],
    [("💎 My Subscription", "sub"), ("⚙️ Settings", "settings")],
    [("🖥 Dashboard", "dash:/")],
]

HELP = (
    "<b>ReportIntel commands</b>\n\n/scan – best analysed tokens\n/trending – what is traded most now\n/newpairs – newest pools\n/opportunities – high score, moderate risk\n"
    "/analyze &lt;address or symbol&gt;\n/buy &lt;address&gt; &lt;SOL&gt; – preview first, then confirm\n/sell – sell a position or a part\n/sellall – sell everything\n"
    "/autotrade – automatic trading\n/positions, /history, /balance, /wallet\n/watchlist, /alerts\n/activate &lt;key&gt;, /subscription\n/settings, /dashboard\n\n"
    "🛑 The emergency stop is under /autotrade.\nYou can also just send a token address."
)


def usd(x: float | None) -> str:
    if x is None:
        return "unknown"
    for limit, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= limit:
            return f"${x / limit:.2f}{unit}"
    return f"${x:.2f}" if abs(x) >= 1 or x == 0 else f"${x:.4g}" if abs(x) >= 1e-4 else f"${x:.3e}" if abs(x) < 1e-12 else f"${x:.12f}".rstrip("0")


def pct(x: float | None, sign: bool = True) -> str:
    return "unknown" if x is None else f"{x:+.1f}%" if sign else f"{x:.0f}%"


def age(minutes: float | None) -> str:
    return (
        "unknown"
        if minutes is None
        else f"{minutes:.0f} min"
        if minutes < 90
        else f"{minutes / 60:.0f} h"
        if minutes < 2880
        else f"{minutes / 1440:.0f} days"
    )


def _age(t: Token) -> float | None:
    return None if t.pool_created_at is None else (now() - t.pool_created_at).total_seconds() / 60


def token_list(title: str, rows: list[Token], empty: str, back: str) -> Screen:
    if not rows:
        return f"<b>{title}</b>\n\n{empty}", [[("🔄 Refresh", back)], HOME]
    lines, buttons = [f"<b>{title}</b>"], []
    for i, t in enumerate(rows[:10], 1):
        m, risk = t.market, (t.security or {}).get("level")
        score = f"{t.score:.0f}/100" if t.score is not None else "not analysed"
        lines.append(
            f"\n<b>{i}. ${esc(t.symbol)}</b>  {score}\nPrice {usd(m.get('price'))}  1h {pct(m.get('change_1h'))}\nCap {usd(m.get('market_cap'))}  Liquidity {usd(m.get('liquidity'))}"
            + f"\nRisk: {risk or 'not checked yet'}  Age: {age(_age(t))}"
            + ("  📣 advertised" if m.get("promoted") else "")
        )
        buttons.append((f"{i}. ${t.symbol[:12]}", f"t:{t.mint}"))
    seen = min(t.last_seen for t in rows[:10])
    lines.append(f"\n<i>Oldest figure: {max(0, (now() - seen).total_seconds() / 60):.0f} min ago</i>")
    return "\n".join(lines), [*[buttons[i : i + 2] for i in range(0, len(buttons), 2)], [("🔄 Refresh", back)], HOME]


def analysis(t: Token, advanced: bool, watched: bool, can_trade: bool) -> Screen:
    m, a, sec = t.market, t.analysis or {}, t.security
    out = [
        f"📊 <b>${esc(t.symbol)}</b> · {esc(t.name)}\n<code>{t.mint}</code>\n",
        f"Price: {usd(m.get('price'))}\nMarket cap: {usd(m.get('market_cap'))} · FDV: {usd(m.get('fdv'))}\nLiquidity: {usd(m.get('liquidity'))}\n"
        f"Volume 1h / 24h: {usd(m.get('volume_1h'))} / {usd(m.get('volume_24h'))}\nChange 5m / 1h / 24h: {pct(m.get('change_5m'))} / {pct(m.get('change_1h'))} / {pct(m.get('change_24h'))}\n"
        f"Purchases / sales 1h: {m.get('buys_1h') if m.get('buys_1h') is not None else 'unknown'} / {m.get('sells_1h') if m.get('sells_1h') is not None else 'unknown'}\n"
        f"Holders: {m['holders'] if m.get('holders') is not None else 'unknown'} · Age: {age(_age(t))}\n",
    ]
    if a:
        out.append(f"🎯 <b>AI score: {a['score']:.0f}/100</b> (confidence {a['confidence']:.0%})")
        if advanced:
            s = a.get("scenarios") or {}
            out.append(
                f"Next hour: {a['p_up']:.0%} rise ≥5%, {a['p_down']:.0%} fall ≥5%\nUsual range: {usd(s.get('down'))} to {usd(s.get('up'))}\nExtreme range: {usd(s.get('strong_down'))} to {usd(s.get('strong_up'))}"
            )
            out.append(
                "<i>"
                + (
                    "Fixed statistical formula, not yet a trained model"
                    if a["model"].startswith("formula")
                    else "Model trained on resolved predictions"
                )
                + "</i>"
            )
        if a.get("signals"):
            out.append("\n<b>Signals</b>\n" + "\n".join("• " + esc(x) for x in a["signals"][:4]))
    if sec:
        out.append(f"\n🛡 <b>Risk: {sec['level']} ({sec['risk']}/100)</b>")
        icon = {"ok": "✅", "warn": "⚠️", "danger": "⛔", "unknown": "❔"}
        checks = sec["checks"] if advanced else [c for c in sec["checks"] if c["status"] in ("danger", "warn")][:3]
        out += [f"{icon[c['status']]} {esc(c['label'])}: {esc(c['detail'])}" for c in checks]
    if not advanced:
        out.append("\n<i>Probabilities, scenarios and the full security report are part of the Pro plan.</i>")
    out.append("\n<i>An estimate, not advice.</i>")
    rows: list[Any] = [[("⭐ Remove" if watched else "⭐ Watch token", f"{'unw' if watched else 'w'}:{t.mint}"), ("🔄 Refresh", f"t:{t.mint}")]]
    if can_trade:
        rows.append([(f"🛒 Buy {x} SOL", f"b{x}:{t.mint}") for x in ("0.05", "0.1", "0.25")])
    return "\n".join(out), [
        *rows,
        [("Solscan", f"https://solscan.io/token/{t.mint}"), ("DexScreener", f"https://dexscreener.com/solana/{t.mint}")],
        HOME,
    ]


def preview(p: dict[str, Any]) -> Screen:
    text = (
        f"🛒 <b>Buy ${esc(p['symbol'])}</b>\n\nYou pay: <b>{p['sol']:g} SOL</b>\nYou get about: {p['tokens']:,.6g} tokens\nAt least: {p['min_tokens']:,.6g} (slippage up to {p['slippage_pct']:g}%)\n"
        f"Price impact: {'unknown' if p['impact_pct'] is None else format(p['impact_pct'], '.2f') + '%'}\nPriority fee: at most {p['max_priority_sol']:g} SOL\nRoute: {esc(', '.join(p['route']))}\nRisk: {p['risk']}/100"
    )
    if p["blockers"]:
        text += (
            "\n\n⛔ <b>Critical warning</b>\n" + "\n".join("• " + esc(b) for b in p["blockers"]) + "\nYou may not be able to sell this token again."
        )
        return text, [[("⛔ Buy in spite of this", f"okd:{p['id']}")], [("Cancel", "menu")]]
    return text + "\n\nValid for 90 seconds.", [[("✅ Buy now", f"ok:{p['id']}"), ("Cancel", "menu")]]


def position_list(rows: list[Position]) -> Screen:
    if not rows:
        return "📈 <b>Active positions</b>\n\nYou have no open positions.", [HOME]
    out, buttons = ["📈 <b>Active positions</b>"], []
    for p in rows[:15]:
        g = gain(p, p.value_lamports) if p.value_lamports is not None else None
        held = float(p.tokens / p.bought_tokens) if p.bought_tokens else 0
        out.append(
            f"\n<b>${esc(p.symbol)}</b>  {pct(g) if g is not None else 'no price yet'}\nCost {p.cost_lamports * held / LAMPORTS:.4f} SOL · worth "
            f"{'unknown' if p.value_lamports is None else f'{p.value_lamports / LAMPORTS:.4f} SOL'}" + (f" · {held:.0%} left" if held < 0.999 else "")
        )
        buttons.append([(f"${p.symbol[:10]} details", f"p:{p.id}")])
    return "\n".join(out), [*buttons, [("🔄 Refresh", "positions"), ("🧯 Sell all", "sellall")], HOME]


def exits_text(e: dict[str, Any]) -> str:
    out = [
        f"Take-profit: {', '.join(f'+{s["gain_pct"]:g}% → sell {s["sell_pct"]:g}%' for s in e['take_profit']) or 'none'}",
        f"Stop-loss: {'none' if e['stop_loss_pct'] is None else f'-{e["stop_loss_pct"]:g}%'}",
    ]
    if e["trailing_pct"] is not None:
        out.append(f"Trailing: {e['trailing_pct']:g}% below the peak, from +{e['trailing_start_pct']:g}%")
    if e["max_hold_min"] is not None:
        out.append(f"Longest time: {e['max_hold_min'] / 60:g} h")
    if e["ai_exit_below"] is not None:
        out.append(f"AI exit: score below {e['ai_exit_below']:g}")
    if e["liquidity_drop_pct"] is not None:
        out.append(f"Liquidity exit: fall of {e['liquidity_drop_pct']:g}%")
    return "\n".join(out + [f"Exit on a critical security warning: {'yes' if e['exit_on_danger'] else 'no'}"])


def position(p: Position) -> Screen:
    g = gain(p, p.value_lamports) if p.value_lamports is not None else None
    text = (
        f"📈 <b>${esc(p.symbol)}</b>\n<code>{p.mint}</code>\n\nNow: {pct(g) if g is not None else 'no price yet'} · best {p.peak_gain_pct:+.1f}%\nPaid: {p.cost_lamports / LAMPORTS:.4f} SOL · received: "
        f"{p.proceeds_lamports / LAMPORTS:.4f} SOL\nOpen since: {p.opened_at:%d %b %H:%M} UTC\n\n<b>Exit rules</b>\n{exits_text(p.exits)}\n\n<i>Values at the market price, before price impact.</i>"
    )
    return text, [
        [(f"Sell {x}%", f"s{x}:{p.id}") for x in (25, 50, 100)],
        [("📊 Analysis", f"t:{p.mint}"), ("🔄 Refresh", f"p:{p.id}")],
        [("« Positions", "positions")],
    ]


def history(rows: list[Order]) -> Screen:
    if not rows:
        return "📜 <b>Trade history</b>\n\nNo trades yet.", [HOME]
    icon = {"confirmed": "✅", "failed": "❌", "expired": "⌛", "rejected": "🚫"}
    out = ["📜 <b>Trade history</b>"]
    for o in rows[:12]:
        amount = f"{(o.filled_lamports or 0) / LAMPORTS:.4f} SOL" if o.status == "confirmed" else esc(o.error or o.status)
        link = f' <a href="https://solscan.io/tx/{o.signature}">tx</a>' if o.signature else ""
        out.append(
            f"\n{icon.get(o.status, '⏳')} {o.created_at:%d %b %H:%M} {'Bought' if o.side == 'buy' else 'Sold'} <b>${esc(o.symbol)}</b>: {amount}{link}"
        )
    return "\n".join(out), [HOME]


def auto(p: TradingProfile, t: TradingSettings, wallet: str | None, needs_signature: bool) -> Screen:
    if p.emergency_stop:
        state = "🛑 Emergency stop is active"
    else:
        state = "🟢 On" if p.auto_enabled else "⚪ Off"
    signed = "not signed" if not p.mandate_expires else f"until {p.mandate_expires:%d %b %Y}" if p.mandate_expires > now() else "expired"
    text = (
        f"🤖 <b>Auto Trading</b>: {state}\n\nTrading wallet: {f'<code>{wallet}</code>' if wallet else 'none yet'}\nAuthorisation: {signed}\nPreset: {p.preset}\n\n"
        f"<b>Purchases</b>\nAt most {t.max_trade_sol:g} SOL each, {t.max_daily_sol:g} SOL in 24 h, {t.max_exposure_sol:g} SOL in total\nPositions: up to {t.max_positions}\n"
        f"Score from {t.min_score:g}, risk up to {t.max_risk}\nLiquidity from {usd(t.min_liquidity)}, market cap from {usd(t.min_market_cap)}, hourly volume from {usd(t.min_volume_1h)}\n"
        f"Age from {age(t.min_age_min)}, slippage up to {t.max_slippage_bps / 100:g}%\n\n<b>Exits</b>\n{exits_text(t.exits.model_dump())}"
    )
    if needs_signature:
        text += "\n\n⚠️ Your settings allow more than you signed. Sign the new limits on the wallet page."
    rows: list[Any] = []
    if not wallet or signed in ("not signed", "expired") or needs_signature:
        rows.append([("✍️ Set up wallet and authorisation", "dash:/wallet")])
    rows.append(
        [("🛑 End emergency stop", "resume")]
        if p.emergency_stop
        else [("⏸ Switch off", "autooff") if p.auto_enabled else ("▶️ Switch on", "autoon"), ("🛑 Emergency stop", "stop")]
    )
    return text, [*rows, [(n.capitalize(), f"preset:{n}") for n in ("conservative", "balanced", "aggressive")], [("⚙️ Change values", "values")], HOME]


VALUES = {
    "max_trade_sol": "SOL per trade",
    "max_daily_sol": "SOL in 24 hours",
    "max_exposure_sol": "SOL in positions",
    "max_positions": "Open positions",
    "min_liquidity": "Min. liquidity $",
    "min_market_cap": "Min. market cap $",
    "min_volume_1h": "Min. hourly volume $",
    "max_slippage_bps": "Slippage %",
    "min_score": "Min. AI score",
    "max_risk": "Max. risk",
    "min_age_min": "Min. age (min)",
    "x.stop_loss_pct": "Stop-loss %",
    "x.trailing_pct": "Trailing %",
    "x.max_hold_min": "Max. time (min)",
}


def values(t: TradingSettings) -> Screen:
    d = t.model_dump()

    def show(k: str) -> str:
        v = d["exits"][k[2:]] if k.startswith("x.") else d[k]
        return "off" if v is None else f"{v / 100:g}" if k == "max_slippage_bps" else f"{v:g}"

    b = [(f"{n}: {show(k)}", f"set:{k}") for k, n in VALUES.items()]
    return "⚙️ <b>Trading values</b>\nPress a value to change it. Take-profit steps, exclusions and further conditions are in the dashboard.", [
        *[b[i : i + 2] for i in range(0, len(b), 2)],
        [("🖥 All settings", "dash:/settings")],
        [("« Auto Trading", "auto")],
    ]


def subscription(v: dict[str, Any]) -> Screen:
    if v["status"] == "none":
        return "💎 <b>No subscription</b>\n\nEnter an activation key or choose a plan.", [
            [("🔑 Enter activation key", "activate")],
            [("🛍 Plans", "plans")],
            HOME,
        ]
    when = f"{now().fromisoformat(v['expires_at']):%d %B %Y}"
    title = {"active": "SUBSCRIPTION ACTIVE", "expired": "SUBSCRIPTION EXPIRED", "revoked": "SUBSCRIPTION ENDED", "suspended": "ACCOUNT SUSPENDED"}[
        v["status"]
    ]
    text = f"💎 <b>{title}</b>\n\nPlan: {v['plan']}\nStatus: {v['status'].capitalize()}\n{'Expires' if v['status'] == 'active' else 'Ended'}: {when}"
    if v["status"] != "active":
        text += (
            "\n\nNew purchases are paused. You can still sell positions and withdraw your funds, and the exit rules of open positions keep working."
        )
    return text, [[("🔁 Renew Subscription", "plans"), ("✨ View Features", "features")], [("🔑 Enter activation key", "activate")], HOME]


def plans(rows: list[Plan], features: dict[str, str], pay: bool) -> Screen:
    out, buttons = ["🛍 <b>Plans</b>"], []
    for p in rows:
        price = f"{p.price_cents / 100:.2f} {p.currency}"
        out.append(f"\n<b>{esc(p.name)}</b> – {price} for {p.period_days} days\n" + "\n".join(f"• {features.get(f, f)}" for f in p.features))
        if pay:
            buttons.append([(f"Buy {p.name} ({price})", f"pay:{p.code}")])
    out.append(
        "\nOne payment for one period, no automatic renewal, no share of your profits."
        if pay
        else "\nOnline payment is not set up yet. Please ask support for an activation key."
    )
    return "\n".join(out), [*buttons, [("🔑 Enter activation key", "activate")], [("« Subscription", "sub")]]
