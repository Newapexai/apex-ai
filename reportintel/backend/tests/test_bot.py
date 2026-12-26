import re

import pytest
from sqlalchemy import select
from test_trading import trader  # noqa: F401
from world import SOL

from reportintel import worker
from reportintel.cache import redis
from reportintel.core import Core
from reportintel.db import session
from reportintel.licensing import service as licensing
from reportintel.market import service as market
from reportintel.models import Notification, Plan, Position
from reportintel.telegram.api import Telegram
from reportintel.telegram.bot import COMMANDS, Bot


@pytest.fixture
async def chat(world, engine, signer_client):
    core = Core(world.transport, signer_client)
    core.engine = engine
    tg = Telegram(world.transport)
    bot, ids = Bot(core, tg), iter(range(1, 10_000))

    class Chat:
        bot_ = bot

        async def say(self, text, user=1001, kind="private"):
            world.telegram.clear()
            await bot.handle({"update_id": next(ids), "message": {"message_id": next(ids), "from": {"id": user, "username": "u", "first_name": "U"}, "chat": {"id": user, "type": kind}, "text": text}})
            return "\n".join(world.messages())

        async def press(self, data, user=1001):
            world.telegram.clear()
            await bot.handle({"update_id": next(ids), "callback_query": {"id": "1", "from": {"id": user, "username": "u"}, "data": data, "message": {"message_id": 5, "chat": {"id": user, "type": "private"}}}})
            return "\n".join(world.messages())

        def buttons(self):
            return [b for _, p in world.telegram for r in (p.get("reply_markup") or {}).get("inline_keyboard", []) for b in r]
    return Chat()


async def code(plan="PRO"):
    async with session() as s:
        return (await licensing.generate(s, await s.get_one(Plan, plan), 30, "test"))[1]


async def test_first_contact_risk_notice_activation(world, chat):
    assert "Please read this first" in await chat.say("/start")
    assert "Please read this first" in await chat.say("/scan")
    assert "Welcome to ReportIntel" in await chat.press("accept")
    assert "active subscription" in await chat.say("/scan")
    assert "No subscription" in await chat.say("/subscription")
    await chat.say("/activate")
    k = await code()
    out = await chat.say(k)
    assert "Subscription activated" in out and "Plan: PRO" in out
    assert any(m == "deleteMessage" for m, _ in world.telegram)                # the key disappears from the chat
    out = await chat.say("/subscription")
    assert "SUBSCRIPTION ACTIVE" in out and "Status: Active" in out
    assert {"Renew Subscription", "View Features"} <= {re.sub(r"^\W+", "", b["text"]) for b in chat.buttons()}
    assert "not valid" in await chat.say("/activate RI-PRO-00000-00000-00000-00000-00000")


async def test_groups_are_ignored(world, chat):
    assert await chat.say("/balance", kind="group") == ""


async def test_every_command_and_every_button_answers(world, chat, trader):  # noqa: F811
    """Walks through all buttons that can be reached. None may end in an error or in the fallback for unknown buttons."""
    c, _, _ = await trader(1001, "ELITE")
    for i in range(3):
        world.token(f"TOK{i}")
    await market.scan(chat.bot_.core.hub)
    mint = next(iter(world.market))
    await chat.bot_.core.engine.buy(c.id, mint, "t", "manual", "k1", SOL // 20)
    errors = "Something went wrong|Choose from the menu|do not know this"
    seen, todo = set(), []
    for command in COMMANDS:
        out = await chat.say("/" + command)
        assert out and not re.search(errors, out), command
        todo += [b["callback_data"] for b in chat.buttons() if "callback_data" in b]
    while todo:
        data = todo.pop()
        kind = re.sub(r"[0-9a-f-]{36}|[1-9A-HJ-NP-Za-km-z]{32,44}", "*", data)
        if kind in seen or kind.startswith(("ok:", "sok:")) or data in ("stop", "sellallok", "wdok"):
            continue
        seen.add(kind)
        await redis().delete(*[k async for k in redis().scan_iter("rl:*")] or ["-"])
        out = await chat.press(data)
        assert out and not re.search(errors, out), data
        todo += [b["callback_data"] for b in chat.buttons() if "callback_data" in b]
    assert {"scan", "trending", "new", "opps", "auto", "analyze", "wallet", "portfolio", "positions", "history", "watch", "alerts", "sub", "settings", "t:*", "p:*", "s50:*", "b0.1:*"} <= seen


async def test_buy_and_sell_from_the_chat(world, chat, trader):  # noqa: F811
    c, _, wallet = await trader()
    mint = world.token("MOON")
    out = await chat.say(mint)
    assert "AI score" in out and "$MOON" in out
    out = await chat.say(f"/buy {mint} 0.05")
    assert "You pay: 0.05 SOL" in out and world.chain.tokens(wallet, mint) == 0
    ok = next(b["callback_data"] for b in chat.buttons() if b["callback_data"].startswith("ok:"))
    assert "on its way" in await chat.press(ok)
    assert world.chain.tokens(wallet, mint) > 0
    held = world.chain.tokens(wallet, mint)
    assert "already carried out" in await chat.press(ok) and world.chain.tokens(wallet, mint) == held     # pressed twice, bought once
    async with session() as s:
        pos = (await s.execute(select(Position))).scalar_one()
        assert "Bought $MOON" in (await s.execute(select(Notification.text).where(Notification.kind == "trade"))).scalar_one()
    out = await chat.press(f"s50:{pos.id}")
    assert "Sell 50% of $MOON?" in out
    assert "on its way" in await chat.press(next(b["callback_data"] for b in chat.buttons() if b["callback_data"].startswith("sok:")))
    assert abs(world.chain.tokens(wallet, mint) - held / 2) <= 1
    await chat.say("/start", user=2002)
    await chat.press("accept", user=2002)
    assert "does not exist" in await chat.press(f"p:{pos.id}", user=2002)      # somebody else's position
    await chat.say(f"/buy {mint} 1")
    ok = next(b["callback_data"] for b in chat.buttons() if b["callback_data"].startswith("ok:"))
    assert "above the maximum per trade" in await chat.press(ok)


async def test_dangerous_token_needs_a_second_confirmation(world, chat, trader):  # noqa: F811
    await trader()
    mint = world.token("TRAP", freeze=True)
    out = await chat.say(f"/buy {mint} 0.05")
    assert "Critical warning" in out and "freeze" in out
    assert [b["callback_data"][:4] for b in chat.buttons()][0] == "okd:"


async def test_values_are_checked(chat, trader):  # noqa: F811
    await trader()
    await chat.press("set:max_trade_sol")
    out = await chat.say("0,2")
    assert "Saved" in out and "more than you signed" in out
    assert "sign the new limits" in await chat.press("autoon")
    await chat.press("set:max_trade_sol")
    assert "cannot be above the daily maximum" in await chat.say("900")
    await chat.press("set:max_trade_sol")
    assert "Please send a number" in await chat.say("much")
    await chat.press("set:x.stop_loss_pct")
    assert "Saved" in await chat.say("off") and "Stop-loss %: off" in str(chat.buttons())


async def test_messages_are_sent_once_and_blocked_chats_end(world, chat, customer):
    from reportintel import notifications
    c = await customer()
    assert await notifications.queue(c.id, "trade", "a", "one") and not await notifications.queue(c.id, "trade", "a", "one")
    world.telegram.clear()
    assert await worker.deliver(chat.bot_.tg) == 1 and await worker.deliver(chat.bot_.tg) == 0
    assert world.messages(1001) == ["one"]
    sent = [await notifications.queue(c.id, "opportunity", str(i), "x") for i in range(10)]
    assert sum(sent) == 6                                                     # at most six per hour


async def test_opportunity_message(world, chat, customer):
    await customer()
    mint = world.token("GEM", holders=20_000, buyers=1500, sellers=500, v1h=600_000, liquidity=600_000, mcap=3_000_000, change_1h=35)
    await market.scan(chat.bot_.core.hub)
    async with session() as s:
        t = await s.get(worker.Token, mint)
    assert t.score > 75, t.analysis
    assert await worker.opportunities() == 1 and await worker.opportunities() == 0
    world.telegram.clear()
    await worker.deliver(chat.bot_.tg)
    text = world.messages()[0]
    assert "AI OPPORTUNITY" in text and "Signals" in text and "$GEM" in text
