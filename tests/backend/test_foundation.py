import asyncio
import json
import sqlite3

import httpx
import pytest

from apex import clock
from apex.config import Settings
from apex.db import Database
from apex.net.cache import Cache, DataUnavailable, Source
from apex.net.client import BadResponse, ProviderClient, ProviderSpec, ProviderUnavailable, RateLimited


# --- configuration ---------------------------------------------------------------------------------------
def test_live_and_simulated_use_different_databases(tmp_path):
    live = Settings(_env_file=None, data_dir=tmp_path)
    sim = Settings(_env_file=None, data_dir=tmp_path, data_mode="simulated")
    assert live.data_mode == "live"
    assert live.db_path != sim.db_path


def test_keys_do_not_leak_and_blank_means_unset():
    s = Settings(_env_file=None, coingecko_key="super-secret", coincap_key="")
    assert "super-secret" not in repr(s) and "super-secret" not in s.model_dump_json()
    assert s.coincap_key is None


def test_invalid_mode_is_refused():
    with pytest.raises(ValueError, match="data_mode"):
        Settings(_env_file=None, data_mode="demo")


# --- database --------------------------------------------------------------------------------------------
def test_data_survives_restart(tmp_path):
    path = tmp_path / "a.db"
    first = Database(path)
    first.set_setting("x", {"a": [1, 2]})
    first.close()
    second = Database(path)
    assert second.get_setting("x") == {"a": [1, 2]}
    second.close()


def test_transaction_rolls_back_as_a_whole(db):
    with pytest.raises(RuntimeError), db.transaction():
        db.set_setting("a", 1)
        with db.transaction():
            db.set_setting("b", 2)
        raise RuntimeError
    assert db.get_setting("a") is None and db.get_setting("b") is None
    with db.transaction():
        db.set_setting("a", 3)
    assert db.get_setting("a") == 3


def test_backup_is_a_complete_database(db, tmp_path):
    db.set_setting("k", "v")
    target = db.backup(tmp_path / "copy" / "b.db")
    copy = sqlite3.connect(target)
    assert json.loads(copy.execute("SELECT value FROM settings WHERE key='k'").fetchone()[0]) == "v"
    assert copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    copy.close()


# --- provider client ------------------------------------------------------------------------------------
def make_client(handler, fake_time, db=None, **spec):
    defaults = dict(name="t", label="Test", base_url="https://t.example", per_minute=600)
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ProviderClient(ProviderSpec(**{**defaults, **spec}), http, db, sleep=fake_time.sleep, monotonic=fake_time.monotonic)


async def test_retries_then_succeeds(fake_time):
    answers = iter([httpx.Response(503), httpx.Response(200, json={"ok": 1})])
    client = make_client(lambda r: next(answers), fake_time)
    assert await client.get_json("/x") == {"ok": 1}
    assert client.health()["state"] == "ok"


async def test_429_pauses_for_retry_after(fake_time):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, headers={"retry-after": "120"})

    client = make_client(handler, fake_time)
    with pytest.raises(RateLimited):
        await client.get_json("/x")
    fake_time.t += 119
    with pytest.raises(ProviderUnavailable):
        await client.get_json("/x")
    assert len(calls) == 1
    fake_time.t += 2
    with pytest.raises(RateLimited):
        await client.get_json("/x")
    assert len(calls) == 2


async def test_circuit_opens_after_three_failures_and_recovers(fake_time):
    state = {"up": False, "calls": 0}

    def handler(request):
        state["calls"] += 1
        return httpx.Response(200, json={}) if state["up"] else httpx.Response(500)

    client = make_client(handler, fake_time)
    for _ in range(3):
        with pytest.raises(ProviderUnavailable):
            await client.get_json("/x", retries=0)
    assert client.circuit_open
    with pytest.raises(ProviderUnavailable, match="paused"):
        await client.get_json("/x", retries=0)
    assert state["calls"] == 3
    fake_time.t += 31
    state["up"] = True
    assert await client.get_json("/x") == {}
    assert not client.circuit_open


async def test_own_rate_limit_waits_briefly_then_refuses(fake_time):
    client = make_client(lambda r: httpx.Response(200, json=1), fake_time, per_minute=60)
    for _ in range(12):
        await client.get_json("/x")
    assert fake_time.slept, "should have waited for the budget"
    # A slow provider refuses at once when many callers are already waiting, so they can use a fallback.
    slow = make_client(lambda r: httpx.Response(200, json=1), fake_time, per_minute=4)

    async def real_sleep(seconds):
        await asyncio.sleep(0)
    slow._sleep = real_sleep
    results = await asyncio.gather(*(slow.get_json("/x") for _ in range(12)), return_exceptions=True)
    assert any(isinstance(r, RateLimited) for r in results) and sum(r == 1 for r in results) == 4


async def test_daily_budget_survives_restart(fake_time, db):
    for expected in (1, 2):
        client = make_client(lambda r: httpx.Response(200, json=1), fake_time, db, per_day=2)
        await client.get_json("/x")
        assert client.calls_today() == expected
    with pytest.raises(RateLimited, match="daily"):
        await make_client(lambda r: httpx.Response(200, json=1), fake_time, db, per_day=2).get_json("/x")


async def test_errors_never_contain_keys(fake_time):
    def handler(request):
        raise httpx.ConnectError(f"cannot reach {request.url}")

    client = make_client(handler, fake_time, params={"apikey": "s3cr3tkey"}, secrets=("s3cr3tkey",))
    with pytest.raises(ProviderUnavailable) as err:
        await client.get_json("/x")
    assert "s3cr3tkey" not in str(err.value) and "s3cr3tkey" not in json.dumps(client.health())


async def test_missing_key_and_non_json(fake_time):
    with pytest.raises(ProviderUnavailable, match="free API key"):
        await make_client(lambda r: httpx.Response(200), fake_time, needs_key=True).get_json("/x")
    with pytest.raises(BadResponse):
        await make_client(lambda r: httpx.Response(200, text="<html>"), fake_time).get_json("/x")


# --- cache ----------------------------------------------------------------------------------------------
def ok(value, calls=None):
    async def load():
        if calls is not None:
            calls.append(1)
        await asyncio.sleep(0)
        return value
    return load


def fail(message="down"):
    async def load():
        raise ProviderUnavailable(message)
    return load


async def test_falls_back_in_order_and_names_the_source(cache):
    got = await cache.fetch("k", 60, [Source("A", fail()), Source("B", ok([])), Source("C", ok([7]))], "thing")
    assert got.value == [7] and got.provenance.source == "C" and got.provenance.status == "live"
    assert got.provenance.synthetic


async def test_unexpected_format_moves_to_next_source(cache):
    async def broken():
        return {}["missing"]
    got = await cache.fetch("k", 60, [Source("A", broken), Source("B", ok(1))], "thing")
    assert got.provenance.source == "B"


async def test_stale_value_is_marked_and_expires(cache, db):
    await cache.fetch("k", 60, [Source("A", ok(5))], "thing")
    clock.travel(3600)
    fresh_process = Cache(db)
    got = await fresh_process.fetch("k", 60, [Source("A", fail("offline"))], "thing")
    assert got.value == 5 and got.provenance.status == "stale" and got.provenance.age_s >= 3600
    assert "offline" in got.provenance.note
    clock.travel(8 * 86400)
    with pytest.raises(DataUnavailable, match="offline"):
        await fresh_process.fetch("k", 60, [Source("A", fail("offline"))], "thing")


async def test_concurrent_requests_share_one_call(cache):
    calls = []
    results = await asyncio.gather(*(cache.fetch("k", 60, [Source("A", ok(1, calls))], "t") for _ in range(20)))
    assert len(calls) == 1 and all(r.value == 1 for r in results)


async def test_failure_is_not_retried_immediately(cache):
    calls = []

    async def load():
        calls.append(1)
        raise ProviderUnavailable("down")
    for _ in range(5):
        with pytest.raises(DataUnavailable):
            await cache.fetch("k", 60, [Source("A", load)], "t")
    assert len(calls) == 1
