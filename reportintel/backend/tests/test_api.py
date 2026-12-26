import json
from base64 import b64decode, b64encode

import httpx
import pyotp
import pytest
from solders.keypair import Keypair
from solders.transaction import VersionedTransaction
from sqlalchemy import select
from test_licensing import completed, signed
from test_trading import trader  # noqa: F401
from world import SOL

from reportintel import identity
from reportintel.api.app import create_app
from reportintel.config import Settings, settings
from reportintel.core import Core
from reportintel.db import session
from reportintel.log import scrub
from reportintel.market import service as market
from reportintel.models import Customer, Notification
from reportintel.trading import positions

ORIGIN = {"origin": "https://app.test"}


@pytest.fixture
async def app(world, engine, signer_client):
    core = Core(world.transport, signer_client)
    core.engine = engine
    a = create_app(core)
    a.state.core = core
    return a


@pytest.fixture
def browser(app):
    async def make(c=None, headers=ORIGIN):
        b = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://app.test", headers=headers)
        if c:
            link = await identity.login_link(c, "/wallet")
            r = await b.post("/api/login", json={"token": link.split("#")[1]})
            assert r.status_code == 200 and r.json() == {"path": "/wallet"}, r.text
        return b
    return make


async def test_login_link_works_once_and_the_cookie_is_protected(browser, customer):
    c = await customer()
    link = await identity.login_link(c)
    b = await browser()
    assert (await b.get("/api/me")).status_code == 401
    r = await b.post("/api/login", json={"token": link.split("#")[1]})
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("__Host-ri=") and all(x in cookie for x in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"))
    assert (await b.get("/api/me")).json()["subscription"]["plan"] == "PRO"
    again = await browser()
    assert (await again.post("/api/login", json={"token": link.split("#")[1]})).status_code == 401
    other = await browser(c)
    assert (await b.post("/api/logout", json={"everywhere": True})).status_code == 200
    assert (await other.get("/api/me")).status_code == 401


async def test_foreign_pages_and_large_bodies_are_refused(browser, customer):
    c = await customer()
    b = await browser(c)
    for origin in ("https://evil.test", "null", ""):
        assert (await b.post("/api/trading/emergency", json={"on": True}, headers={"origin": origin})).status_code == 403
    assert (await b.post("/api/activate", content=b"x" * 300_000)).status_code == 413
    r = await b.get("/api/plans")
    assert r.headers["x-frame-options"] == "DENY" and r.headers["cache-control"] == "no-store"


async def test_plans_limit_what_can_be_used(world, app, browser, customer):
    for i in range(20):
        world.token(f"T{i}")
    await market.scan(app.state.core.hub)
    none, starter, pro, elite = [await browser(await customer(i, p)) for i, p in ((1, None), (2, "STARTER"), (3, "PRO"), (4, "ELITE"))]
    mint = next(iter(world.market))
    assert (await none.get("/api/market/scanner")).status_code == 403
    assert len((await starter.get("/api/market/scanner")).json()["rows"]) == 15 and len((await pro.get("/api/market/scanner")).json()["rows"]) == 20
    assert (await starter.get("/api/market/scanner?min_liquidity=1")).status_code == 403
    assert (await pro.get("/api/market/scanner?min_liquidity=99999999")).json()["rows"] == []
    assert (await pro.get("/api/market/scanner?min_liquidity=abc")).status_code == 400 and (await pro.get("/api/market/scanner?evil=1")).status_code == 400
    s, p = [(await b.get(f"/api/token/{mint}")).json() for b in (starter, pro)]
    assert "p_up" not in s["analysis"] and "scenarios" not in s["analysis"] and p["analysis"]["p_up"] > 0 and len(p["security"]["checks"]) > 6
    for b, path, want in ((starter, "/api/predictions", 403), (pro, "/api/predictions", 200), (pro, "/api/report.csv", 403), (elite, "/api/report.csv", 200), (starter, "/api/performance", 403)):
        assert (await b.get(path)).status_code == want, path
    assert (await pro.post("/api/backtest", json={})).status_code == 403
    r = await elite.post("/api/backtest", json={"preset": "aggressive", "days": 2})
    assert r.status_code == 200 and "nothing certain" in r.json()["note"]
    advanced = {"changes": {"exits": {"ai_exit_below": 40}}}
    assert (await pro.put("/api/trading", json=advanced)).status_code == 403 and (await elite.put("/api/trading", json=advanced)).status_code == 200
    for bad in ({"max_trade_sol": -1}, {"max_slippage_bps": 9000}, {"unknown": 1}, {"exits": {"take_profit": [{"gain_pct": 50, "sell_pct": 50}, {"gain_pct": 20, "sell_pct": 50}]}}):
        assert (await elite.put("/api/trading", json={"changes": bad})).status_code == 400, bad


async def test_whole_path_in_the_browser(world, app, browser, customer):
    c, phantom = await customer(), Keypair()
    b, me = await browser(c), str(phantom.pubkey())

    async def ask(path, **body):
        r = await b.post(path, json=body)
        assert r.status_code == 200, (path, r.text)
        return r.json()

    def sign(text):
        return str(phantom.sign_message(text.encode()))
    await ask("/api/wallets/connect/confirm", signature=sign((await ask("/api/wallets/connect", address=me))["text"]))
    wallet = (await ask("/api/wallets/trading/confirm", signature=sign((await ask("/api/wallets/trading"))["text"])))["address"]
    m = await ask("/api/mandate", days=30)
    assert "Maximum per purchase: 0.05 SOL" in m["text"] and me in m["text"]
    await ask("/api/mandate/confirm", signature=sign(m["text"]))
    assert (await b.post("/api/mandate/confirm", json={"signature": sign(m["text"])})).status_code == 400
    world.chain.fund(wallet, SOL)
    await ask("/api/trading/auto", on=True)
    mint = world.token("WEB")
    p = await ask("/api/trade/preview", mint=mint, sol=0.05)
    o = (await ask("/api/trade/buy", id=p["id"]))["order"]
    assert o["status"] == "confirmed" and o["signature"] in world.chain.txs
    w = (await b.get("/api/wallets")).json()
    assert w["trading"]["tokens"][0]["symbol"] == "WEB" and w["trading"]["sol"] < 1 and w["external"]["sol"] == 0 and w["trading"]["owner"] == me
    pos = (await b.get("/api/positions")).json()[0]
    r = await b.put(f"/api/positions/{pos['id']}/exits", json={"stop_loss_pct": 10, "take_profit": [{"gain_pct": 25, "sell_pct": 100}]})
    assert r.json()["exits"]["stop_loss_pct"] == 10
    await positions.monitor(app.state.core.engine)
    o = (await ask("/api/trade/sell", position=pos["id"], pct=100, key="12345678"))["order"]
    assert o["status"] == "confirmed" and (await b.get("/api/positions")).json() == []
    assert (await b.get("/api/performance")).json()["closed"] == 1 and len((await b.get("/api/history")).json()) == 2
    r = await ask("/api/withdraw", asset="SOL")
    assert r["to"] == me and world.chain.lamports(me) == int(r["amount"])
    # The same customer trades with the own wallet: the platform prepares, Phantom signs.
    t = await ask("/api/trade/phantom", side="buy", mint=mint, amount=str(SOL // 10))
    tx = VersionedTransaction(VersionedTransaction.from_bytes(b64decode(t["transaction"])).message, [phantom])
    sig = world.chain.send(b64encode(bytes(tx)).decode())
    assert (await ask(f"/api/trade/phantom/{t['id']}", signature=sig))["order"]["status"] == "confirmed"
    assert (await b.get("/api/positions")).json()[0]["in_own_wallet"] is True


async def test_customers_cannot_reach_each_other(world, browser, trader):  # noqa: F811
    a, _, _ = await trader(1001)
    b_, _, _ = await trader(1002)
    x, y = await browser(a), await browser(b_)
    mint = world.token()
    p = (await x.post("/api/trade/preview", json={"mint": mint, "sol": 0.05})).json()
    assert (await y.post("/api/trade/buy", json={"id": p["id"]})).status_code == 400
    await x.post("/api/trade/buy", json={"id": p["id"]})
    pos = (await x.get("/api/positions")).json()[0]["id"]
    assert (await y.get("/api/positions")).json() == [] and (await y.get("/api/history")).json() == []
    assert (await y.post("/api/trade/sell", json={"position": pos, "pct": 100, "key": "12345678"})).status_code == 404
    assert (await y.put(f"/api/positions/{pos}/exits", json={})).status_code == 404
    rule = (await x.post("/api/rules", json={"mint": mint, "metric": "price", "above": True, "value": 9})).json()["id"]
    await y.delete(f"/api/rules/{rule}")
    assert len((await x.get("/api/watchlist")).json()["rules"]) == 1


async def test_administration(world, app, browser, customer, signer):
    c, boss = await customer(1, None), await customer(999, None)
    user, a = await browser(c), await browser(boss)
    for path in ("overview", "customers", "keys", "plans", "payments", "logs", "promos", "flagged", "totp"):
        assert (await user.get(f"/api/admin/{path}")).status_code == 403, path
    assert (await a.get("/api/admin/overview")).status_code == 403                       # a second factor is needed
    uri = (await a.post("/api/admin/totp/setup")).json()["uri"]
    assert (await a.post("/api/admin/totp/setup")).status_code == 403 and (await user.post("/api/admin/totp/setup")).status_code == 403
    code = pyotp.parse_uri(uri).now()
    assert (await a.post("/api/admin/totp/verify", json={"code": "000000" if code != "000000" else "111111"})).status_code == 401
    assert (await a.post("/api/admin/totp/verify", json={"code": code})).status_code == 200
    assert (await a.get("/api/admin/overview")).status_code == 200
    second = await browser(boss)
    assert (await second.post("/api/admin/totp/verify", json={"code": code})).status_code == 401     # a code works once
    codes = (await a.post("/api/admin/keys", json={"plan": "ELITE", "days": 14, "count": 3, "promo": True})).json()["codes"]
    assert (await user.post("/api/activate", json={"code": codes[0]})).json()["plan"] == "ELITE"
    rows = (await a.get("/api/admin/keys")).json()
    assert len(rows) == 3 and codes[0] not in json.dumps(rows) and {r["source"] for r in rows} == {"promo"}
    used = next(r for r in rows if r["status"] == "active")
    assert used["customer_id"] == str(c.id)
    assert (await a.post(f"/api/admin/keys/{used['id']}/revoke", json={"reason": "test"})).json()["status"] == "revoked"
    assert (await user.get("/api/market/scanner")).status_code == 403
    plan = {"name": "Pro", "price_cents": 1999, "period_days": 30, "features": ["scanner"], "limits": {"scan_rows": 5}, "active": True}
    assert (await a.put("/api/admin/plans/PRO", json=plan)).status_code == 200 and (await a.put("/api/admin/plans/PRO", json={**plan, "features": ["money"]})).status_code == 400
    assert next(p for p in (await user.get("/api/plans")).json()["plans"] if p["code"] == "PRO")["price_cents"] == 1999
    assert (await a.post("/api/admin/halt", json={"on": True})).json() == {"halt": True, "signer": True} and signer.halted()
    o = (await a.get("/api/admin/overview")).json()
    assert o["halt"] and o["customers"] == 2 and o["mrr"] == [] and o["services"]["signer"]
    assert (await a.post(f"/api/admin/customers/{c.id}/suspend", json={"on": True})).status_code == 200 and (await user.get("/api/me")).json()["subscription"]["status"] == "suspended"
    assert (await a.post(f"/api/admin/customers/{boss.id}/suspend", json={"on": True})).status_code == 404
    text = (await a.get("/api/admin/logs")).text
    assert "key.generated" in text and codes[1] not in text


async def test_a_suspension_never_locks_in_money(world, app, browser, trader):  # noqa: F811
    c, phantom, wallet = await trader()
    mint = world.token()
    b = await browser(c)
    p = (await b.post("/api/trade/preview", json={"mint": mint, "sol": 0.05})).json()
    assert (await b.post("/api/trade/buy", json={"id": p["id"]})).json()["order"]["status"] == "confirmed"
    async with session() as s:
        (await s.get_one(Customer, c.id)).suspended = True
    assert (await b.post("/api/trade/preview", json={"mint": mint, "sol": 0.05})).status_code == 403
    assert (await b.get("/api/market/new")).status_code == 403 and (await b.post("/api/checkout", json={"plan": "PRO"})).status_code == 403
    again = await browser(c)                                                              # signing in stays possible
    pos = (await again.get("/api/positions")).json()[0]["id"]
    assert (await again.post("/api/trade/sell", json={"position": pos, "pct": 100, "key": "12345678"})).json()["order"]["status"] == "confirmed"
    before = world.chain.lamports(str(phantom.pubkey()))
    r = await again.post("/api/withdraw", json={"asset": "SOL"})
    assert r.status_code == 200 and world.chain.lamports(str(phantom.pubkey())) > before and world.chain.tokens(wallet, mint) == 0


async def test_paid_through_the_webhook(world, browser, customer):
    c = await customer(1, None)
    b, outside = await browser(c), await browser(headers={})
    url = (await b.post("/api/checkout", json={"plan": "ELITE"})).json()["url"]
    sid = url.rsplit("/", 1)[1]
    world.stripe[sid]["payment_status"] = "paid"
    body, header = signed(completed(sid))
    assert (await outside.post("/api/stripe/webhook", content=body, headers={"stripe-signature": header + "0"})).status_code == 400
    assert (await outside.post("/api/stripe/webhook", content=body, headers={"stripe-signature": header})).json() == {"result": "activated"}
    assert (await b.get("/api/me")).json()["subscription"]["plan"] == "ELITE"
    async with session() as s:
        assert "Payment confirmed" in (await s.execute(select(Notification.text))).scalar_one()


async def test_signer_accepts_only_signed_requests(signer):
    from reportintel.signer.app import create_app as signer_app
    from reportintel.signer.app import mac
    b = httpx.AsyncClient(transport=httpx.ASGITransport(app=signer_app(signer, "s" * 40)), base_url="https://signer.test")
    assert (await b.post("/halt", json={"value": "on"})).status_code == 401
    import time
    body, ts = b'{"value": "on"}', str(int(time.time()))
    h = {"x-ri-time": ts, "x-ri-nonce": "n1", "x-ri-mac": mac("s" * 40, ts, "n1", "/halt", body), "content-type": "application/json"}
    assert (await b.post("/revoke", content=body, headers=h)).status_code == 401              # signed for another path
    assert (await b.post("/halt", content=body, headers=h)).status_code == 200
    assert (await b.post("/halt", content=body, headers=h)).status_code == 401                # the same request again
    assert signer.halted() and (await b.get("/health")).json()["halted"]


def test_production_needs_real_secrets(monkeypatch):
    for k in ("RI_KEY_PEPPER", "RI_DATA_KEY", "RI_SIGNER_SECRET"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ValueError, match="RI_KEY_PEPPER"):
        Settings(env="production")
    with pytest.raises(ValueError, match="must differ"):
        Settings(env="production", key_pepper="a" * 40, data_key="a" * 40, signer_secret="a" * 40)
    with pytest.raises(ValueError, match="https"):
        Settings(env="production", key_pepper="a" * 40, data_key="b" * 40, signer_secret="c" * 40, public_url="http://x")
    assert settings().env == "dev"


def test_logs_hide_secrets():
    for x in ("https://api.telegram.org/bot123456:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw/x", "sk_live_abc123", "RI-PRO-ABCDE-ABCDE-ABCDE-ABCDE-ABCDE", "?api-key=1234-abc"):
        assert "[secret]" in scrub(x)
