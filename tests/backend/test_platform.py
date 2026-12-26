"""Alerts, push, access control, jobs and the HTTP API."""

import asyncio
import json

import httpx
import pytest
from pywebpush import WebPushException

from apex import clock
from apex.alerts.service import AlertRequest, AlertService
from apex.api.system import safe_cell
from apex.config import Settings
from apex.events import EventBus
from apex.main import create_app
from apex.market.service import UnknownAsset
from apex.models import Provenance, Quote
from apex.news.service import NewsService
from apex.push import PushService
from apex.scanner.service import ScannerService
from apex.scheduler import Scheduler

ENDPOINT = {"endpoint": "https://web.push.apple.com/abc", "keys": {"p256dh": "BNc", "auth": "xyz"}}


class Sent(list):
    def __call__(self, **kw):
        self.append(kw)


@pytest.fixture
def sent():
    return Sent()


@pytest.fixture
def push(db, tmp_path, sent):
    return PushService(db, tmp_path, sent)


@pytest.fixture
def alerts(db, market, cache, providers, push):
    news = NewsService(db, cache, providers.clients["rss"], providers.clients["gdelt"], True)
    return AlertService(db, market, news, ScannerService(db, market), EventBus(), push)


@pytest.fixture
def price(market, monkeypatch):
    """Sets the price every quote returns."""
    class Price:
        value, change, status = 100.0, 0.0, "live"
    p = Price()

    async def quote(asset_id):
        return Quote(asset_id=asset_id, symbol="BTC", name="Bitcoin", kind="crypto", price=p.value, change_pct=p.change,
                     provenance=Provenance(source="Test", fetched_at=clock.now(), as_of=clock.now(), status=p.status, synthetic=True))
    monkeypatch.setattr(market, "quote", quote)
    return p


def alert(**kw):
    return AlertRequest(**{"kind": "price_above", "asset_id": "crypto:bitcoin", "threshold": 110, **kw})


# --- alerts ---------------------------------------------------------------------------------------------
async def test_fires_once_when_the_price_crosses(alerts, price, db):
    await alerts.create(alert())
    assert await alerts.check() == 0
    price.value = 111
    assert await alerts.check() == 1
    assert await alerts.check() == 0
    e = alerts.history()
    assert e["unread"] == 1 and "111 USD (limit 110)" in e["events"][0]["body"] and e["events"][0]["title"].startswith("[Simulated data]")
    assert alerts.list()[0]["enabled"] == 0, "a one-time alert switches itself off"
    alerts.mark_read()
    assert alerts.history()["unread"] == 0


async def test_already_true_waits_for_a_new_crossing(alerts, price):
    price.value = 120
    made = await alerts.create(alert(repeat=True))
    assert made["already_true"] and await alerts.check() == 0
    price.value = 100
    await alerts.check()
    price.value = 120
    assert await alerts.check() == 1


async def test_cooldown_delays_a_repeat(alerts, price):
    await alerts.create(alert(repeat=True, cooldown_s=3600))
    price.value = 120
    assert await alerts.check() == 1
    price.value = 100
    await alerts.check()
    price.value = 120
    assert await alerts.check() == 0
    clock.travel(3700)
    assert await alerts.check() == 1


async def test_stale_prices_never_fire(alerts, price):
    await alerts.create(alert())
    price.value, price.status = 500, "stale"
    assert await alerts.check() == 0
    price.status = "live"
    assert await alerts.check() == 1


async def test_change_and_volatility_and_volume(alerts, price, db):
    await alerts.create(alert(kind="change_24h", threshold=5))
    price.change = -6
    assert await alerts.check() == 1
    assert "-6.00%" in alerts.history()["events"][0]["body"]
    for kind in ("volume_ratio", "volatility"):
        a = await alerts.create(alert(kind=kind, threshold=0.0001))
        assert a["already_true"]


async def test_news_alert_ignores_old_stories(alerts, db):
    await alerts.create(alert(kind="news", keyword="Bitcoin", asset_id=None, threshold=None))
    clock.travel(5)

    def story(i, title, age):
        db.execute("INSERT INTO news VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (i, f"https://x.test/{i}", title, "", "Wire", "crypto", clock.now() - age, clock.now(), "[]", "[]", json.dumps({"level": "high", "reason": "x"}), i))
    story("a", "Bitcoin story from last week", 7 * 86400)
    assert await alerts.check() == 0
    clock.travel(10)
    story("b", "Bitcoin network upgrade goes live", 60)
    assert await alerts.check() == 1 and "upgrade" in alerts.history()["events"][0]["body"]


async def test_scanner_alert_reports_each_run_once(alerts):
    await alerts.create(alert(kind="scanner_score", asset_id=None, threshold=1, repeat=True, cooldown_s=60))
    clock.travel(1)
    await alerts.scanner.run()
    assert await alerts.check() == 1
    clock.travel(120)
    assert await alerts.check() == 0


@pytest.mark.parametrize("bad", [{"threshold": None}, {"asset_id": None}, {"kind": "news", "asset_id": None, "keyword": "  "}, {"threshold": -1}, {"asset_id": "nonsense"}])
def test_incomplete_alerts_are_refused(bad):
    with pytest.raises((ValueError, UnknownAsset)):
        alert(**bad)


# --- push -----------------------------------------------------------------------------------------------
async def test_push_reaches_only_known_services(push, sent):
    for url in ("https://evil.example/x", "http://web.push.apple.com/x", "https://web.push.apple.com.evil.example/x", "https://web.push.apple.com:8443/x", "https://127.0.0.1/x", ""):
        with pytest.raises(ValueError):
            push.subscribe({**ENDPOINT, "endpoint": url})
    push.subscribe(ENDPOINT)
    assert await push.send("Title", "Body", "https://evil.example") == 1
    assert json.loads(sent[0]["data"]) == {"title": "Title", "body": "Body", "link": "/"}
    assert len(push.public_key()) == 87 and push.public_key() == push.public_key()


async def test_a_gone_subscription_is_removed(db, tmp_path):
    class R:
        status_code = 410

    def gone(**_):
        raise WebPushException("gone", response=R())
    p = PushService(db, tmp_path, gone)
    p.subscribe(ENDPOINT)
    assert await p.send("a", "b") == 0 and p.count() == 0


# --- jobs -----------------------------------------------------------------------------------------------
async def test_a_failing_job_does_not_stop_the_others():
    s, ran = Scheduler(), []

    async def bad():
        raise RuntimeError("no network")

    async def slow():
        await asyncio.sleep(5)

    async def good():
        ran.append(1)
    s.add("bad", "Bad", bad, 0.01)
    s.add("slow", "Slow", slow, 0.01, timeout=0.02)
    s.add("good", "Good", good, 0.01)
    s.start()
    await asyncio.sleep(0.15)
    await s.stop()
    status = {j["name"]: j for j in s.status()}
    assert len(ran) > 2 and status["bad"]["failures"] > 1 and "no network" in status["bad"]["last_error"] and "longer than" in status["slow"]["last_error"]


async def test_a_shorter_interval_applies_at_once():
    s, ran, every = Scheduler(), [], {"v": 100.0}

    async def job():
        ran.append(1)
    s.add("j", "J", job, lambda: every["v"])
    s.start()
    await asyncio.sleep(0.03)
    every["v"] = 0.01
    s.intervals_changed()
    await asyncio.sleep(0.2)
    await s.stop()
    assert len(ran) > 2


# --- API ------------------------------------------------------------------------------------------------
@pytest.fixture
async def app(tmp_path, sim, fake_time):
    front = tmp_path / "dist"
    (front / "assets").mkdir(parents=True)
    (front / "index.html").write_text("<title>APEX AI</title>")
    (front / "assets" / "app.js").write_text("1")
    (tmp_path / "secret.txt").write_text("secret")
    app = create_app(Settings(_env_file=None, data_dir=tmp_path / "data", data_mode="simulated", background_jobs=False, frontend_dir=front,
                              allowed_hosts="pc.tailnet.ts.net"), sim.transport(), sleep=fake_time.sleep, monotonic=fake_time.monotonic)
    async with app.router.lifespan_context(app):
        yield app


def client(app, ip="127.0.0.1", host="127.0.0.1:8787", scheme="http", **kw):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(ip, 5555)), base_url=f"{scheme}://{host}", **kw)


@pytest.fixture
async def api(app):
    async with client(app) as c:
        yield c


@pytest.mark.parametrize("path", [
    "health", "status", "settings", "crypto", "crypto/global", "crypto/trending", "crypto/sentiment", "crypto/bitcoin/detail", "stocks", "stocks/etfs", "stocks/indices",
    "movers", "movers?kind=stock", "volatility", "search?q=sol", "assets/crypto:bitcoin", "assets/crypto:bitcoin/candles?interval=1h", "assets/stock:AAPL/candles",
    "assets/index:^GSPC/candles", "assets/crypto:bitcoin/analysis", "correlation?assets=crypto:bitcoin,etf:SPY", "scanner", "scanner/config", "memes", "news", "news/feeds",
    "paper", "paper/performance", "paper/history", "paper/config", "backtests/catalogue", "backtests", "lab", "lab/predictions", "watchlists", "alerts",
    "analyst/status", "analyst/conversations", "access/me", "access/devices", "push", "export/fills", "export/predictions?format=json", "openapi.json"])
async def test_every_reading_endpoint_answers(api, path):
    r = await api.get(f"/api/{path}")
    assert r.status_code == 200, r.text
    assert "NaN" not in r.text and "Infinity" not in r.text


async def test_outages_are_errors_not_empty_data(api, sim):
    sim.faults["*"] = "down"
    for path in ("crypto", "stocks", "crypto/global", "assets/crypto:bitcoin"):
        r = await api.get(f"/api/{path}")
        assert r.status_code == 503 and r.json()["reasons"], r.text


async def test_errors_are_readable(api):
    assert (await api.get("/api/assets/crypto:nope")).status_code == 404
    assert (await api.get("/api/nothing")).status_code == 404
    r = await api.post("/api/paper/orders", json={"asset_id": "crypto:bitcoin", "side": "sell", "type": "market", "quantity": "1"})
    assert r.status_code == 400 and r.json()["error"]
    r = await api.post("/api/alerts", json={"kind": "price_above", "asset_id": "crypto:bitcoin"})
    assert r.status_code == 422 and r.json()["error"] == "Enter a value"
    assert (await api.put("/api/settings/intervals", json={"market": 1})).status_code == 422


async def test_paper_trade_through_the_api(api):
    r = await api.post("/api/paper/orders", json={"asset_id": "crypto:bitcoin", "side": "buy", "type": "market", "quantity": "0.1", "strategy": "=HYPERLINK(1)"})
    assert r.status_code == 201, r.text
    p = (await api.get("/api/paper")).json()
    assert p["positions"][0]["symbol"] == "BTC" and p["simulated"] and p["synthetic"]
    csv = (await api.get("/api/export/fills")).text
    assert "'=HYPERLINK(1)" in csv and "BTC" in csv
    assert (await api.post("/api/paper/reset", json={"starting_cash": 5000})).json()["equity"] == 5000


def test_spreadsheet_formulas_are_defused():
    assert [safe_cell(x) for x in ("=1+1", "+1", "@x", "-cmd", "-5.2", "BTC", -3, None)] == ["'=1+1", "'+1", "'@x", "'-cmd", "-5.2", "BTC", -3, None]


async def test_watchlists_through_the_api(api):
    lists = (await api.post("/api/watchlists", json={"name": "Chips"})).json()
    wid = next(w["id"] for w in lists if w["name"] == "Chips")
    for a in ("stock:NVDA", "stock:AMD"):
        assert (await api.put(f"/api/watchlists/{wid}/items/{a}")).status_code == 200
    lists = (await api.put(f"/api/watchlists/{wid}/order", json={"asset_ids": ["stock:AMD", "stock:NVDA"]})).json()
    assert [i["symbol"] for w in lists if w["id"] == wid for i in w["items"]] == ["AMD", "NVDA"]
    assert (await api.put(f"/api/watchlists/{wid}/items/stock:NOPE123")).status_code == 503, "no provider lists it, so it is not added"
    assert (await api.delete("/api/watchlists/1")).status_code == 404, "favourites stay"
    assert all(w["id"] != wid for w in (await api.delete(f"/api/watchlists/{wid}")).json())
    quotes = (await api.get("/api/quotes?ids=crypto:bitcoin,stock:NOPE123")).json()
    assert quotes["crypto:bitcoin"]["price"] and quotes["stock:NOPE123"]["error"]


async def test_backtest_and_lab_through_the_api(api):
    presets = (await api.get("/api/backtests/catalogue")).json()["presets"]
    r = await api.post("/api/backtests", json={"assets": ["crypto:bitcoin"], "start": clock.now() - 700 * 86400, "strategy": presets[0]["strategy"]})
    assert r.status_code == 200, r.text
    assert (await api.get("/api/backtests")).json()[0]["id"] == r.json()["id"]
    r = await api.post("/api/lab/forecast", json={"asset_id": "crypto:bitcoin", "horizon": "24h"})
    assert r.status_code == 201 and r.json()["ai_error"]


async def test_ask_streams_lines(api, sim):
    sim.ollama = True
    r = await api.post("/api/analyst/ask", json={"question": "How risky is it?", "asset_id": "crypto:solana"})
    events = [json.loads(x) for x in r.text.splitlines()]
    assert events[0]["type"] == "report" and events[-1]["type"] == "done"
    c = events[0]["conversation_id"]
    assert len((await api.get(f"/api/analyst/conversations/{c}")).json()["messages"]) == 2
    assert (await api.delete(f"/api/analyst/conversations/{c}")).json()["deleted"]


async def test_settings_are_kept(api):
    await api.put("/api/settings/ui", json={"tone": "black", "direction": "blue-orange", "density": "comfortable"})
    await api.put("/api/settings/intervals", json={"news": 900})
    await api.put("/api/settings/layout/mobile", json={"widgets": [{"id": "portfolio", "size": "l"}]})
    s = (await api.get("/api/settings")).json()
    assert s["ui"]["tone"] == "black" and s["intervals"]["news"]["value"] == 900 and s["layouts"]["mobile"][0]["id"] == "portfolio" and "desktop" not in s["layouts"]
    r = await api.put("/api/news/feeds", json={"off": [], "extra": [{"name": "x", "url": "file:///etc/passwd", "category": "crypto"}]})
    assert r.status_code == 422


async def test_backup_is_a_complete_database(api, tmp_path):
    import sqlite3
    await api.post("/api/watchlists", json={"name": "Saved"})
    r = await api.get("/api/backup")
    (tmp_path / "b.db").write_bytes(r.content)
    with sqlite3.connect(tmp_path / "b.db") as db:
        assert db.execute("SELECT COUNT(*) FROM watchlists WHERE name='Saved'").fetchone()[0] == 1


async def test_provider_check(api, sim):
    assert (await api.post("/api/providers/binance/test")).json()["ok"]
    sim.faults["api.kraken.com"] = "changed"
    r = (await api.post("/api/providers/kraken/test")).json()
    assert not r["ok"] and r["message"]


async def test_no_secret_leaves_the_server(tmp_path, sim):
    app = create_app(Settings(_env_file=None, data_dir=tmp_path, data_mode="simulated", background_jobs=False, coingecko_api_key="TOPSECRET", alphavantage_api_key="TOPSECRET"), sim.transport())
    async with client(app) as c:
        await c.get("/api/crypto")
        for path in ("status", "settings", "openapi.json"):
            assert "TOPSECRET" not in (await c.get(f"/api/{path}")).text


# --- frontend files -------------------------------------------------------------------------------------
async def test_the_interface_is_served_but_nothing_else(api):
    assert "APEX AI" in (await api.get("/")).text and "APEX AI" in (await api.get("/asset/crypto:bitcoin")).text
    r = await api.get("/assets/app.js")
    assert "immutable" in r.headers["cache-control"]
    for path in ("/..%2fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt", "//etc/passwd"):
        assert "secret" not in (await api.get(path)).text and "root:" not in (await api.get(path)).text


# --- access control -------------------------------------------------------------------------------------
LAN = "192.168.1.50"


async def test_a_new_device_sees_nothing_until_paired(app, api):
    async with client(app, LAN, "pc.tailnet.ts.net", "https") as phone:
        assert (await phone.get("/")).status_code == 200
        assert (await phone.get("/api/access/me")).json() == {"local": False, "paired": False, "device": None}
        for path in ("status", "paper", "crypto", "backup", "export/fills", "openapi.json"):
            assert (await phone.get(f"/api/{path}")).status_code == 401
        assert (await phone.post("/api/access/pair", json={"code": "AAAA-AAAA"})).status_code == 403
        code = (await api.post("/api/access/code")).json()["code"]
        r = await phone.post("/api/access/pair", json={"code": code.lower(), "name": "iPhone"})
        cookie = r.headers["set-cookie"].lower()
        assert r.status_code == 200 and "httponly" in cookie and "samesite=strict" in cookie and "secure" in cookie
        assert (await phone.get("/api/paper")).status_code == 200
        assert (await phone.get("/api/backup")).status_code == 403 and (await phone.post("/api/access/code")).status_code == 403
        async with client(app, LAN, "pc.tailnet.ts.net", "https") as thief:
            assert (await thief.post("/api/access/pair", json={"code": code})).status_code == 403, "a code works once"
        device = (await api.get("/api/access/devices")).json()[0]
        assert device["name"] == "iPhone" and "token_hash" not in device
        await api.delete(f"/api/access/devices/{device['id']}")
        assert (await phone.get("/api/paper")).status_code == 401


async def test_removing_a_device_ends_its_live_stream(app, api):
    async with client(app, LAN, "pc.tailnet.ts.net", "https") as phone:
        code = (await api.post("/api/access/code")).json()["code"]
        await phone.post("/api/access/pair", json={"code": code, "name": "iPhone"})
        listening = asyncio.create_task(phone.get("/api/events"))
        await asyncio.sleep(0.05)
        app.state.services.events.publish("news", {"new": 1})
        await asyncio.sleep(0.05)
        assert not listening.done()
        await api.delete(f"/api/access/devices/{(await api.get('/api/access/devices')).json()[0]['id']}")
        text = (await asyncio.wait_for(listening, 5)).text
        assert '"topic": "news"' in text and '"topic": "devices"' not in text


async def test_codes_expire_and_cannot_be_guessed(app, api):
    async with client(app, LAN, "pc.tailnet.ts.net") as phone:
        code = (await api.post("/api/access/code")).json()["code"]
        clock.travel(700)
        assert (await phone.post("/api/access/pair", json={"code": code})).status_code == 403
        clock.travel(0)
        code = (await api.post("/api/access/code")).json()["code"]
        for _ in range(5):
            assert (await phone.post("/api/access/pair", json={"code": "ZZZZ-ZZZZ"})).status_code == 403
        assert (await phone.post("/api/access/pair", json={"code": code})).status_code == 403


async def test_dns_rebinding_and_foreign_sites_are_refused(app, api):
    async with client(app, host="evil.example") as c:
        assert (await c.get("/api/paper")).status_code == 421
    for headers in ({"origin": "https://evil.example"}, {"origin": "null"}, {"sec-fetch-site": "cross-site"}):
        assert (await api.post("/api/paper/reset", json={}, headers=headers)).status_code == 403
    assert (await api.post("/api/paper/reset", json={}, headers={"origin": "http://127.0.0.1:8787"})).status_code == 200


async def test_a_reverse_proxy_is_not_mistaken_for_this_pc(app):
    async with client(app, host="pc.tailnet.ts.net") as c:
        assert (await c.get("/api/paper")).status_code == 401
    for header in ("x-forwarded-for", "forwarded", "x-real-ip"):
        async with client(app, headers={header: "100.1.2.3"}) as c:
            assert (await c.get("/api/paper")).status_code == 401
    async with client(app, LAN, "127.0.0.1:8787") as c:
        assert (await c.get("/api/paper")).status_code == 401, "a forged Host header from the network"


async def test_security_headers(api):
    r = await api.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"] and "unsafe-inline" not in r.headers["content-security-policy"].split("script-src")[1].split(";")[0]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert (await api.get("/api/paper")).headers["cache-control"] == "no-store"
