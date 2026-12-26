import pytest

from apex import clock
from apex.clock import now
from apex.memes.engine import assess
from apex.memes.service import MemeService
from apex.models import DexPair, HolderInfo


def pair(**kw):
    base = dict(network="solana", dex="x", pair_address="p" * 20, base_address="a" * 20, base_symbol="TEST", base_name="Test", quote_symbol="SOL",
                price=0.01, liquidity=900_000, market_cap=9e6, volume_24h=1.5e6, volume_1h=60_000, change_1h=2, change_6h=3, change_24h=8,
                buys_24h=2000, sells_24h=1800, created_at=now() - 90 * 86400, url="https://dexscreener.com/x", websites=["https://x.com"])
    return DexPair(**{**base, **kw})


def keys(result):
    return {f["key"] for f in result["flags"]}


def test_established_token_has_no_flags_but_is_never_called_safe():
    result = assess(pair(), holders=HolderInfo(top10_pct=20))
    assert result["flags"] == [] and result["risk"] == 25 and result["risk_level"] == "elevated"
    assert any("Contract safety" in u for u in result["unknown"])


@pytest.mark.parametrize("change,flag", [
    (dict(buys_24h=400, sells_24h=2), "no_sells"), (dict(liquidity=9_000), "thin"), (dict(liquidity=60_000, market_cap=1e6), "low"),
    (dict(volume_24h=60e6), "wash"), (dict(volume_24h=20e6, buys_24h=9000, sells_24h=8990), "wash"), (dict(created_at=now() - 7200), "new"),
    (dict(created_at=now() - 3 * 86400), "young"), (dict(market_cap=9e8), "overvalued"), (dict(change_24h=-80), "crash"), (dict(change_1h=90), "spike"),
    (dict(base_symbol="PEPE"), "copycat"), (dict(base_name="Dogecoin"), "copycat"), (dict(websites=[]), "no_links"), (dict(boosts=10), "promoted"),
    (dict(buys_24h=900, sells_24h=100), "one_sided")])
def test_each_flag(change, flag):
    result = assess(pair(**change))
    assert flag in keys(result) and all(f["evidence"] for f in result["flags"]) and result["risk"] > 25


def test_holder_concentration_and_liquidity_drop():
    assert "concentrated" in keys(assess(pair(), holders=HolderInfo(top10_pct=72)))
    history = [{"ts": now() - 7200, "price": 1, "liquidity": 2e6, "volume_24h": 1}]
    result = assess(pair(), history)
    assert "liquidity_drop" in keys(result) and "from $2,000,000" in next(f for f in result["flags"] if f["key"] == "liquidity_drop")["evidence"]


def test_popularity_does_not_lower_risk():
    calm, hot = assess(pair()), assess(pair(volume_24h=30e6, volume_1h=9e6))
    assert hot["activity"] > calm["activity"] and hot["risk"] >= calm["risk"]


def test_missing_data_is_listed():
    result = assess(pair(liquidity=None, buys_24h=None, sells_24h=None, created_at=None))
    assert {"Liquidity", "Pool age", "Number of buys and sells"} <= set(result["unknown"]) and result["data_quality"] == "poor"


async def test_discovery_merges_sources_and_flags_the_bad_ones(db, cache, market, providers):
    service = MemeService(db, cache, market, providers, synthetic=True)
    found = await service.discover()
    tokens = {t["pair"]["base_symbol"]: t for t in found["tokens"]}
    assert "no_sells" in keys(tokens["SIMTRAP"]) and "wash" in keys(tokens["SIMWASH"]) and "copycat" in keys(tokens["PEPE"])
    assert tokens["SIMPUMP"]["promoted"] and len(tokens["SIMMOON"]["found_by"]) >= 1 and found["synthetic"]
    detail = await service.detail(tokens["SIMWHALE"]["pair"]["key"])
    assert "concentrated" in keys(detail) and detail["holders_provenance"].source == "GeckoTerminal"
    clock.travel(600)
    await service.discover()
    assert db.one("SELECT COUNT(*) n FROM dex_snapshots WHERE pair_key=?", (tokens["SIMRUG"]["pair"]["key"],))["n"] == 2


async def test_one_source_down(db, cache, market, providers, sim):
    sim.faults["api.dexscreener.com"] = "down"
    found = await MemeService(db, cache, market, providers).discover()
    assert found["tokens"] and [s["name"] for s in found["sources"] if s["error"]] == ["DexScreener"]
