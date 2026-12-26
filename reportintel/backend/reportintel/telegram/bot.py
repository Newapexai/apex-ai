"""The bot: receives updates, checks who sent them, calls the core and answers with a screen."""

import asyncio
import logging
import re
import uuid
from collections import defaultdict
from typing import Any
from urllib.parse import quote

from .. import audit, identity, wallets
from ..cache import rate_limit, redis
from ..clock import now
from ..config import settings
from ..core import Core, subscription_view
from ..db import session
from ..errors import AppError
from ..licensing import payments
from ..licensing import service as licensing
from ..licensing.plans import FEATURES, active_plans
from ..market.service import valid_mint
from ..models import Customer, Position, Token, WatchItem
from ..notifications import ALWAYS, KINDS
from ..providers.rpc import LAMPORTS
from ..trading.engine import esc, wallet_of
from ..trading.settings import PRESETS
from ..wallets import exceeds_mandate
from . import screens as ui
from .api import Telegram, TelegramError

log = logging.getLogger("reportintel.bot")
COMMANDS = {
    "start": "Start and menu",
    "dashboard": "Open the web dashboard",
    "activate": "Enter an activation key",
    "subscription": "My subscription",
    "wallet": "My wallets",
    "balance": "Balances",
    "scan": "AI scanner",
    "trending": "Trending tokens",
    "newpairs": "New tokens",
    "opportunities": "AI opportunities",
    "analyze": "Analyse a token",
    "autotrade": "Automatic trading",
    "positions": "Active positions",
    "buy": "Buy a token",
    "sell": "Sell a position",
    "sellall": "Sell everything",
    "history": "Trade history",
    "watchlist": "My watchlist",
    "alerts": "Notifications",
    "settings": "Settings",
    "help": "Help",
}
ALIAS = {
    "start": "menu",
    "dashboard": "dash",
    "subscription": "sub",
    "newpairs": "new",
    "opportunities": "opps",
    "autotrade": "auto",
    "watchlist": "watch",
    "sell": "positions",
    "balance": "wallet",
    "portfolio": "portfolio",
}
ASK = {
    "activate": "🔑 Please send your activation key.\nIt looks like RI-PRO-XXXXX-XXXXX-XXXXX-XXXXX-XXXXX.",
    "analyze": "📊 Send a token address or a symbol.",
    "buy": "🛒 Send the token address and the amount, for example:\n<code>/buy ADDRESS 0.05</code>",
}


DESCRIPTION = (
    "ReportIntel watches the Solana market for you.\n\n"
    "• Scanner for new and trending tokens\n• AI analysis and risk check\n• Buying, selling, stop-loss and take-profit within limits you sign yourself\n"
    "• Alerts\n\nNew tokens often lose all their value. Never send anybody your recovery phrase. We never ask for it.\n\nPress START to begin."
)


class Bot:
    def __init__(self, core: Core, tg: Telegram):
        self.core, self.tg = core, tg
        self.locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.tasks: set[asyncio.Task[None]] = set()

    async def setup(self) -> None:
        await self.tg.call("deleteWebhook")
        await self.tg.call("setMyCommands", commands=[{"command": k, "description": v} for k, v in COMMANDS.items()])
        # Shown in the empty chat, before a new customer presses Start.
        await self.tg.call("setMyDescription", description=DESCRIPTION)
        await self.tg.call("setMyShortDescription", short_description="Solana scanner, AI analysis and trading within limits you sign yourself.")
        await self.tg.call("setChatMenuButton", menu_button={"type": "commands"})

    async def poll(self) -> None:
        """Long polling. The offset is stored, so a restart neither loses nor repeats an update."""
        while True:
            try:
                offset = int(await redis().get("tg:offset") or 0)
                for u in await self.tg.call("getUpdates", offset=offset, timeout=50, allowed_updates=["message", "callback_query"]):
                    await redis().set("tg:offset", u["update_id"] + 1)
                    self.spawn(u)
                await redis().set("beat:bot", 1, ex=180)
            except TelegramError as e:
                log.warning("polling failed: %s", e)
                await asyncio.sleep(5)

    def spawn(self, update: dict[str, Any]) -> None:
        task = asyncio.create_task(self.handle(update))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def handle(self, update: dict[str, Any]) -> None:
        q, m = update.get("callback_query"), update.get("message")
        src = q or m
        if not src or not src.get("from") or src["from"].get("is_bot"):
            return
        user, chat = src["from"], ((q or {}).get("message") or m or {}).get("chat") or {}
        if chat.get("type") != "private":
            return  # balances and keys do not belong in a group
        async with self.locks[user["id"]]:
            message = q["message"]["message_id"] if q else None
            if q:
                try:
                    await self.tg.call("answerCallbackQuery", callback_query_id=q["id"])
                except TelegramError:
                    pass  # too old to be answered, the action still counts
            try:
                await rate_limit(f"tg:{user['id']}", 40, 60, "Please slow down a little.")
                async with session() as s:
                    c = await identity.from_telegram(s, user["id"], user.get("username"), user.get("first_name"))
                if q:
                    screen = await self.press(c, chat["id"], str(q.get("data") or "menu"))
                else:
                    screen = await self.text(c, chat["id"], str((m or {}).get("text") or "")[:500], (m or {}).get("message_id"))
            except AppError as e:
                screen, message = (f"ℹ️ {esc(e.message)}", [ui.HOME]), None
            except Exception as e:
                await audit.report_error("bot", e)
                screen, message = (
                    (
                        "Something went wrong on our side. It was recorded. No trade was made by this step unless you receive a confirmation.",
                        [ui.HOME],
                    ),
                    None,
                )
            if screen:
                try:
                    await (self.tg.edit(chat["id"], message, *screen) if message else self.tg.send(chat["id"], *screen))
                except TelegramError as e:
                    log.warning("answer not delivered: %s", e)

    async def _expect(self, c: Customer, what: str) -> None:
        await redis().set(f"tg:await:{c.id}", what, ex=600)

    async def text(self, c: Customer, chat: int, text: str, message_id: int | None) -> ui.Screen | None:
        text = text.strip()
        if text.startswith("/"):
            await redis().delete(f"tg:await:{c.id}")
            name, *args = text[1:].split()
            name = name.split("@")[0].lower()
            if name not in COMMANDS and name not in ("portfolio", "menu"):
                return "I do not know this command. /help lists all of them.", [ui.HOME]
            if name == "activate" and args:
                return await self.activate(c, chat, " ".join(args), message_id)
            if name in ("analyze", "buy") and args and identity.risk_ok(c):
                return await (self.analyze(c, args[0]) if name == "analyze" else self.buy(c, args))
            return await self.press(c, chat, ALIAS.get(name, name))
        if not identity.risk_ok(c):
            return ui.RISK, [[("✅ I have read and understood this", "accept")]]
        waiting = await redis().getdel(f"tg:await:{c.id}") or ""
        if waiting == "activate" or re.match(r"(?i)^RI-[A-Z0-9]+-", text):
            return await self.activate(c, chat, text, message_id)
        if waiting.startswith("set:"):
            return await self.set_value(c, waiting[4:], text)
        if waiting == "buy":
            return await self.buy(c, text.split())
        if text and (waiting == "analyze" or valid_mint(text) or re.fullmatch(r"\$?[A-Za-z0-9]{2,12}", text)):
            return await self.analyze(c, text)
        return "Send a token address, or choose from the menu.", ui.MENU

    async def activate(self, c: Customer, chat: int, code: str, message_id: int | None) -> ui.Screen:
        if message_id:
            try:
                await self.tg.call("deleteMessage", chat_id=chat, message_id=message_id)  # the key does not stay in the chat
            except TelegramError:
                pass
        # The refusal is written to the audit log, so the transaction must not be rolled back by it.
        error, a = None, None
        async with session() as s:
            try:
                a = await licensing.activate(s, c, code)
            except AppError as e:
                error = e
        if error or a is None:
            raise error or AppError("Please try again.")
        extra = f"\n{a.carried_days:g} days of your previous period were added." if a.carried_days else ""
        return (
            f"✅ <b>{'Subscription renewed' if a.renewed else 'Subscription activated'}</b>\n\nPlan: {a.subscription.plan_code}\nExpires: {a.subscription.expires_at:%d %B %Y}{extra}",
            [[("💎 My Subscription", "sub")], ui.HOME],
        )

    async def analyze(self, c: Customer, query: str) -> ui.Screen:
        query = query.strip().lstrip("$")
        if valid_mint(query):
            return await self.token(c, query)
        async with session() as s:
            (await licensing.access(s, c.id)).need("analysis")
        found = await self.core_find(query)
        if not found:
            return f"No Solana token found for “{esc(query)}”. The address is the safest way.", [ui.HOME]
        lines = [f"<b>Tokens called “{esc(query)}”</b>\nAnyone can copy a name. Compare the address."]
        lines += [
            f"\n<b>${esc(m.symbol)}</b> {esc(m.name)}{' ✅ verified' if m.verified else ''}\nLiquidity {ui.usd(m.liquidity)} · <code>{m.mint}</code>"
            for m in found
        ]
        return "\n".join(lines), [*[[(f"${m.symbol[:12]} · {ui.usd(m.liquidity)}", f"t:{m.mint}")] for m in found], ui.HOME]

    async def core_find(self, query: str) -> list[Any]:
        from ..market.service import find

        return await find(self.core.hub, query)

    async def token(self, c: Customer, mint: str) -> ui.Screen:
        t = await self.core.analyse(c.id, mint)
        async with session() as s:
            a = await licensing.access(s, c.id)
            watched = await s.get(WatchItem, (c.id, mint)) is not None
            wallet = await wallet_of(s, c.id, "trading")
        return ui.analysis(t, a.has("advanced_analysis"), watched, a.has("auto_trading") and wallet is not None)

    async def buy(self, c: Customer, args: list[str]) -> ui.Screen:
        if len(args) != 2 or not valid_mint(args[0]) or not re.fullmatch(r"\d{1,5}([.,]\d{1,9})?", args[1]):
            return ASK["buy"], [ui.HOME]
        return ui.preview(await self.core.preview_buy(c.id, args[0], float(args[1].replace(",", "."))))

    async def set_value(self, c: Customer, key: str, text: str) -> ui.Screen:
        if key not in ui.VALUES:
            raise AppError("This value cannot be changed here.")
        off = text.lower() in ("off", "none", "-") and key in ("x.stop_loss_pct", "x.trailing_pct", "x.max_hold_min")
        if not off and not re.fullmatch(r"\d{1,12}([.,]\d{1,9})?", text):
            await self._expect(c, f"set:{key}")
            return "Please send a number" + (", or “off”." if key.startswith("x.") else "."), [[("Cancel", "values")]]
        v: Any = None if off else float(text.replace(",", "."))
        if key == "max_slippage_bps":
            v = round(v * 100)
        elif v is not None and key in ("max_positions", "max_risk", "min_age_min", "x.max_hold_min"):
            v = round(v)
        t, sign = await self.core.save_settings(c.id, {"exits": {key[2:]: v}} if key.startswith("x.") else {key: v})
        text_, rows = ui.values(t)
        return "✅ Saved.\n" + ("⚠️ This is more than you signed. Sign the new limits on the wallet page.\n" if sign else "") + text_, rows

    async def press(self, c: Customer, chat: int, data: str) -> ui.Screen | None:
        action, _, arg = data.partition(":")
        if action == "accept":
            async with session() as s:
                identity.accept_risk(s, await s.get_one(Customer, c.id))
            return "Welcome to <b>ReportIntel</b>. Choose what you want to do.", ui.MENU
        if action not in ("activate", "sub", "plans", "help") and not identity.risk_ok(c):
            return ui.RISK, [[("✅ I have read and understood this", "accept")]]
        if action.startswith("b") and action[1:].replace(".", "").isdigit():
            return ui.preview(await self.core.preview_buy(c.id, arg, float(action[1:])))
        if action[:1] == "s" and action[1:].isdigit():
            return await self.ask_sell(c, uuid.UUID(arg), int(action[1:]))
        handler = getattr(self, f"on_{action}", None)
        return await handler(c, chat, arg) if handler else ("Choose from the menu.", ui.MENU)

    # Screens, one method per button

    async def on_menu(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            v = await subscription_view(s, c.id)
        state = f"{v['name']}, {v['days_left']} days left" if v["status"] == "active" else "no active subscription"
        return f"<b>ReportIntel</b>\n{state}", ui.MENU

    async def on_help(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.HELP, [ui.HOME]

    async def _list(self, c: Customer, kind: str, title: str, empty: str, back: str) -> ui.Screen:
        return ui.token_list(title, await self.core.tokens(c.id, kind, limit=10), empty, back)

    async def on_scan(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return await self._list(
            c, "scanner", "🔍 AI Scanner", "No current market data. The scanner is starting, or the sources do not answer.", "scan"
        )

    async def on_trending(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return await self._list(c, "trending", "🔥 Trending Tokens", "No current trend list is available.", "trending")

    async def on_new(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return await self._list(c, "new", "🆕 New Tokens", "No new pools in the last scan.", "new")

    async def on_opps(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return await self._list(
            c,
            "opportunities",
            "🎯 AI Opportunities",
            "No token reaches a score of 65 with moderate risk right now. That is normal and often lasts for hours.",
            "opps",
        )

    async def on_analyze(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self._expect(c, "analyze")
        return ASK["analyze"], [ui.HOME]

    async def on_t(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return await self.token(c, arg)

    async def on_w(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.watch(c.id, arg, True)
        return await self.token(c, arg)

    async def on_unw(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.watch(c.id, arg, False)
        return await self.on_watch(c, chat, "")

    async def on_watch(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        rows = [t for _, t in await self.core.watchlist(c.id) if t]
        return ui.token_list("⭐ Watchlist", rows, "Your watchlist is empty. Analyse a token and press “Watch token”.", "watch")

    async def on_activate(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self._expect(c, "activate")
        return ASK["activate"], [[("« Subscription", "sub")]]

    async def on_sub(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            return ui.subscription(await subscription_view(s, c.id))

    async def on_features(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            v = await subscription_view(s, c.id)
        lim = v["limits"]
        lines = [("✅ " if f in v["features"] else "▫️ ") + n for f, n in FEATURES.items()]
        if lim:
            lines.append(
                f"\nWatchlist: {lim.get('watchlist', 0)} tokens · alert rules: {lim.get('alert_rules', 0)} · open positions: {lim.get('max_positions', 0)}"
            )
        return "✨ <b>Features</b>\n\n" + "\n".join(lines), [[("🛍 Plans", "plans")], [("« Subscription", "sub")]]

    async def on_plans(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            return ui.plans(await active_plans(s), FEATURES, payments.configured())

    async def on_pay(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            url = await payments.checkout(s, c, arg)
        return (
            "🧾 Your payment page is ready. Your subscription starts as soon as the payment provider confirms the payment; you get a message here.\n\nFor a promotional code use the dashboard.",
            [[("Pay securely with Stripe", url)], [("🖥 Use a promotional code", "dash:/subscription")], [("« Plans", "plans")]],
        )

    async def on_dash(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        url = await identity.login_link(c, arg if re.fullmatch(r"/[a-z/]*", arg or "") else "/")
        phantom = f"https://phantom.app/ul/browse/{quote(url, safe='')}?ref={quote(settings().public_url, safe='')}"
        buttons = [[("🖥 Open in the browser", url)], [("👻 Open in the Phantom app", phantom)], ui.HOME] if url.startswith("https://") else [ui.HOME]
        text = "🖥 <b>Your dashboard</b>\n\nThe link works once and for five minutes. Do not share it.\nOn a phone, choose Phantom when you want to connect a wallet or sign."
        if not url.startswith("https://"):
            text = (
                "🖥 <b>The dashboard is not online yet</b>\n\nIt needs a public web address, and this bot has none at the moment. "
                "Connecting Phantom and trading become available with it. Scanner, analysis and alerts work here in the chat.\n\n"
                f"For the operator: on the computer the bot runs on, and only there, this link works once and for five minutes.\n<code>{url}</code>"
            )
        return text, buttons

    async def on_wallet(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            ext, tr = await wallet_of(s, c.id, "external"), await wallet_of(s, c.id, "trading")
        out = ["👛 <b>My Wallet</b>"]
        for title, w in (("Phantom", ext), ("Trading wallet", tr)):
            if w is None:
                out.append(f"\n<b>{title}</b>: not {'connected' if title == 'Phantom' else 'created'}")
                continue
            h = await wallets.holdings(self.core.hub, w.address)
            out.append(
                f"\n<b>{title}</b>\n<code>{w.address}</code>\n{h['sol']:.4f} SOL · {len(h['tokens'])} tokens · total {ui.usd(h['total'])}"
                + (f" without {h['unpriced']} tokens that have no price" if h["unpriced"] else "")
            )
        rows: list[Any] = [[("🖥 Connect and manage", "dash:/wallet")]]
        if tr:
            out.append("\nTo fund automatic trading, send SOL to the trading wallet. Withdrawals go only to your own wallet.")
            rows.append([("💸 Withdraw all SOL", "wd")])
        out.append("\n<i>We never ask for a recovery phrase.</i>")
        return "\n".join(out), [*rows, [("🔄 Refresh", "wallet")], ui.HOME]

    async def on_wd(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            w = await wallet_of(s, c.id, "trading")
        if w is None:
            raise AppError("You have no trading wallet.")
        return (
            f"💸 Send all SOL from the trading wallet to your own wallet?\n\n<code>{w.owner_address}</code>\n\nTokens stay. Without SOL they cannot be sold automatically.",
            [[("✅ Withdraw", "wdok"), ("Cancel", "wallet")]],
        )

    async def on_wdok(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        r = await wallets.withdraw(self.core.signer, self.core.hub, c, "SOL", None)
        return (
            f'✅ {r["amount"] / LAMPORTS:.6f} SOL sent to\n<code>{r["to"]}</code>\n<a href="https://solscan.io/tx/{r["signature"]}">Transaction</a> confirmed',
            [ui.HOME],
        )

    async def on_portfolio(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            a = await licensing.access(s, c.id)
            ws = [w for k in ("external", "trading") if (w := await wallet_of(s, c.id, k))]
        a.need("portfolio")
        if not ws:
            return "💰 <b>My Portfolio</b>\n\nConnect a wallet first.", [[("🖥 Connect a wallet", "dash:/wallet")], ui.HOME]
        out, total, complete = ["💰 <b>My Portfolio</b>"], 0.0, True
        for w in ws:
            h = await wallets.holdings(self.core.hub, w.address)
            total, complete = total + (h["total"] or 0), complete and h["total"] is not None and not h["unpriced"]
            out.append(f"\n<b>{'Phantom' if w.kind == 'external' else 'Trading wallet'}</b>: {ui.usd(h['total'])}\nSOL: {h['sol']:.4f}")
            out += [f"${esc(t['symbol'] or t['mint'][:4] + '…')}: {t['amount']:,.4g} · {ui.usd(t['value'])}" for t in h["tokens"][:8]]
        out.insert(1, f"Total: <b>{ui.usd(total)}</b>" + ("" if complete else " (some values unknown)"))
        if a.has("portfolio_analytics"):
            p = await self.core.performance(c.id)
            if p["closed"]:
                out.append(f"\n<b>Closed positions</b>: {p['closed']}, result {p['realised_sol']:+.4f} SOL, {p['win_rate']:.0%} with a gain")
        return "\n".join(out), [[("📈 Positions", "positions"), ("🔄 Refresh", "portfolio")], ui.HOME]

    async def on_positions(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.position_list(await self.core.positions(c.id))

    async def _position(self, c: Customer, position_id: str) -> Position:
        async with session() as s:
            p = await s.get(Position, uuid.UUID(position_id))
        if p is None or p.customer_id != c.id:
            raise AppError("This position does not exist.")
        return p

    async def on_p(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.position(await self._position(c, arg))

    async def ask_sell(self, c: Customer, position_id: uuid.UUID, pct: int) -> ui.Screen:
        p = await self._position(c, str(position_id))
        amount = int(p.tokens * min(pct, 100) / 100)
        plan = await self.core.engine.quote("sell", p.mint, amount, (await self.core.trading(c.id))[1].max_slippage_bps, p.wallet)
        token = uuid.uuid4().hex[:8]
        await redis().set(f"sellask:{c.id}:{token}", f"{p.id}|{pct}", ex=90)
        return (
            f"Sell {pct}% of <b>${esc(p.symbol)}</b>?\n\nYou get about {plan.out / LAMPORTS:.5f} SOL, at least {plan.min_out / LAMPORTS:.5f} SOL, before network fees.\n"
            f"Price impact: {'unknown' if plan.price_impact_pct is None else f'{plan.price_impact_pct:.2f}%'}",
            [[("✅ Sell", f"sok:{token}"), ("Cancel", f"p:{p.id}")]],
        )

    async def on_sok(self, c: Customer, chat: int, arg: str) -> ui.Screen | None:
        raw = await redis().getdel(f"sellask:{c.id}:{arg}")
        if not raw:
            raise AppError("This question has expired. Please start the sale again.")
        pid, pct = raw.split("|")
        await self.tg.send(chat, "⏳ The sale is on its way. I report as soon as the blockchain has confirmed it.")
        await self.core.sell(c.id, uuid.UUID(pid), float(pct), arg)
        return None  # the result arrives as a notification

    async def on_ok(self, c: Customer, chat: int, arg: str, danger: bool = False) -> ui.Screen | None:
        await self.tg.send(chat, "⏳ The purchase is on its way. I report as soon as the blockchain has confirmed it.")
        if await self.core.confirm_buy(c.id, arg, danger) is None:
            raise AppError("This purchase was already carried out.")
        return None

    async def on_okd(self, c: Customer, chat: int, arg: str) -> ui.Screen | None:
        return await self.on_ok(c, chat, arg, True)

    async def on_buy(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self._expect(c, "buy")
        return ASK["buy"], [ui.HOME]

    async def on_sellall(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        n = len(await self.core.positions(c.id))
        return (
            (f"🧯 Sell all {n} open positions now, at the market price?", [[("✅ Sell all", "sellallok"), ("Cancel", "positions")]])
            if n
            else ui.position_list([])
        )

    async def on_sellallok(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.tg.send(chat, "⏳ Selling. This can take a few minutes.")
        return "🧯 <b>Sell all</b>\n\n" + "\n".join(esc(x) for x in await self.core.sell_all(c.id)), [[("📈 Positions", "positions")], ui.HOME]

    async def on_history(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.history(await self.core.history(c.id, 12))

    async def on_auto(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        async with session() as s:
            a, w = await licensing.access(s, c.id), await wallet_of(s, c.id, "trading")
        if w is None:
            a.need("auto_trading")
        p, t = await self.core.trading(c.id)
        return ui.auto(p, t, w.address if w else None, exceeds_mandate(t, p.mandate))

    async def on_autoon(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.set_auto(c, True)
        return await self.on_auto(c, chat, "")

    async def on_autooff(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.set_auto(c, False)
        return await self.on_auto(c, chat, "")

    async def on_stop(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.emergency(c.id, True)
        n = len(await self.core.positions(c.id))
        return (
            f"🛑 <b>Emergency stop is active.</b>\n\nNothing is bought or sold automatically any more, also no stop-loss. You have {n} open positions.",
            [[("🧯 Sell all", "sellall")], [("End emergency stop", "resume")], ui.HOME],
        )

    async def on_resume(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        await self.core.emergency(c.id, False)
        return await self.on_auto(c, chat, "")

    async def on_preset(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        if arg not in PRESETS:
            raise AppError("This preset does not exist.")
        await self.core.save_settings(c.id, {}, arg)
        return await self.on_auto(c, chat, "")

    async def on_values(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.values((await self.core.trading(c.id))[1])

    async def on_set(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        if arg not in ui.VALUES:
            raise AppError("This value cannot be changed here.")
        await self._expect(c, f"set:{arg}")
        return f"⚙️ <b>{ui.VALUES[arg]}</b>\nPlease send the new value." + (" “off” switches the rule off." if arg.startswith("x.") else ""), [
            [("Cancel", "values")]
        ]

    async def on_alerts(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        if arg in KINDS and arg not in ALWAYS:
            async with session() as s:
                row = await s.get_one(Customer, c.id, with_for_update=True)
                n = dict(row.prefs.get("notify") or {})
                n[arg] = not n.get(arg, True)
                row.prefs = {**row.prefs, "notify": n}
                c = row
        n = c.prefs.get("notify") or {}
        rules = await self.core.rules(c.id)
        out = ["🔔 <b>Notifications</b>\nPress to switch. Messages about trades, security and your subscription always arrive."]
        if rules:
            out.append(
                "\n<b>My rules</b>\n"
                + "\n".join(
                    f"{'🔔' if r.active else '✔️'} ${esc(r.symbol)}: {r.metric.replace('_', ' ')} {'above' if r.above else 'below'} {r.value:g}"
                    for r in rules[:15]
                )
            )
        return "\n".join(out), [
            *[[(f"{'✅' if n.get(k, True) else '▫️'} {v}", f"alerts:{k}")] for k, v in KINDS.items() if k not in ALWAYS],
            [("➕ Rules in the dashboard", "dash:/watchlist")],
            ui.HOME,
        ]

    async def on_settings(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return "⚙️ <b>Settings</b>", [
            [("🤖 Trading values", "values")],
            [("🔔 Notifications", "alerts")],
            [("👛 Wallets", "wallet"), ("💎 Subscription", "sub")],
            [("🖥 All settings", "dash:/settings")],
            [("⚠️ Risk notice", "risk"), ("❔ Help", "help")],
            ui.HOME,
        ]

    async def on_risk(self, c: Customer, chat: int, arg: str) -> ui.Screen:
        return ui.RISK + f"\n\nAccepted on {c.risk_accepted_at:%d %B %Y}.", [ui.HOME]


def opportunity(t: Token) -> ui.Screen:
    m, a, sec = t.market, t.analysis or {}, t.security or {}
    text = (
        f"🚨 <b>AI OPPORTUNITY</b>\n\nToken: <b>${esc(t.symbol)}</b>\nNetwork: Solana\nMarket cap: {ui.usd(m.get('market_cap'))}\nLiquidity: {ui.usd(m.get('liquidity'))}\nVolume 1h: {ui.usd(m.get('volume_1h'))}\n\n"
        f"AI score: <b>{a['score']:.0f}/100</b>\nRisk: {sec.get('level')} ({sec.get('risk')}/100)"
    )
    if a.get("signals"):
        text += "\n\n<b>Signals</b>\n" + "\n".join("• " + esc(x) for x in a["signals"][:4])
    if a.get("risks"):
        text += "\n\n<b>Risks</b>\n" + "\n".join("• " + esc(x) for x in a["risks"][:3])
    return text + f"\n\n<i>Data from {now():%H:%M} UTC. An estimate, not advice.</i>", [
        [("📊 Full Analysis", f"t:{t.mint}"), ("⭐ Watch Token", f"w:{t.mint}")]
    ]
