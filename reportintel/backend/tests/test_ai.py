from datetime import timedelta

import numpy as np
import pytest
from cryptography.exceptions import InvalidTag
from sqlalchemy import select, text

from reportintel import crypt
from reportintel.ai import backtest, explain, features, ledger, model
from reportintel.ai.backtest import Bar
from reportintel.ai.score import score
from reportintel.clock import now
from reportintel.db import session
from reportintel.market import service as market
from reportintel.market.safety import Check, summarise
from reportintel.models import Outcome, Prediction
from reportintel.providers.models import TokenMarket
from reportintel.trading.entry import Budget, refusals, size
from reportintel.trading.exits import State, decide
from reportintel.trading.settings import ExitRules, TradingSettings, preset

GOOD = summarise([Check(id=i, label=i, status="ok", detail="fine") for i in ("sell", "mint_authority", "freeze_authority", "permissions")])


def token(**k):
    d = {"mint": "m" * 44, "price": 1.0, "liquidity": 200_000, "market_cap": 2e6, "volume_5m": 12_000, "volume_1h": 90_000, "volume_6h": 300_000, "change_5m": 2, "change_1h": 15,
         "change_6h": 30, "buyers_1h": 600, "sellers_1h": 400, "holders": 3000, "holders_change_1h": 3, "pool_created_at": now() - timedelta(days=2)}
    return TokenMarket(**{**d, **k})


def scored(m, safety=GOOD, breadth=0.6):
    f = features.build(m, safety, 0.1, breadth)
    return score(m, f, safety, None), f


def test_score_reacts_in_the_right_direction():
    base = scored(token())[0].value
    assert 60 < base <= 100
    for worse in ({"change_1h": -30}, {"volume_5m": 1000}, {"liquidity": 8000}, {"buyers_1h": 300, "sellers_1h": 700}, {"holders_change_1h": -10}, {"change_1h": 600}):
        assert scored(token(**worse))[0].value < base, worse


def test_missing_data_lowers_confidence_and_is_not_invented():
    full, f = scored(token())
    part, g = scored(token(holders=None, holders_change_1h=None, buyers_1h=None, sellers_1h=None))
    assert g["holders"] is None and g["buy_share"] is None and part.parts["holders"] is None and part.confidence < full.confidence
    bare = score(token(), features.build(token(), None, 0.1, None), None, None)
    assert bare.value <= 65 and bare.capped_by
    danger = summarise([Check(id="x", label="x", status="danger", detail="can freeze", critical=True)])
    assert scored(token(), danger)[0].value <= 30


def test_formula_is_a_probability():
    for vol in (0.005, 0.1, 3):
        for s in (0, 50, 100):
            p = model.formula({"volatility": vol, "risk": 0.2}, s)
            assert 0 <= p.up <= 1 and 0 <= p.down <= 1 and p.up + p.down <= 1.0001
    assert model.formula({"volatility": 0.1, "risk": 0.1}, 90).up > model.formula({"volatility": 0.1, "risk": 0.9}, 30).up


def rows(n, signal, seed=1):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        x = {k: float(rng.normal()) for k in features.NAMES} | {"holders": None if i % 7 == 0 else 1.0}
        z = signal * x["mom_1h"] + rng.normal()
        out.append({"ts": i * 120.0, "features": x, "result": "up" if z > 0.8 else ("gone" if i % 50 == 0 else "down") if z < -0.8 else "flat", "p_up": 0.33, "p_down": 0.33})
    return out


def test_a_model_is_accepted_only_with_proof():
    assert model.walk_forward(rows(100, 3))[0] is None
    params, report = model.walk_forward(rows(1500, 0))
    assert params is None and not report["accepted"]                             # pure chance teaches nothing
    params, report = model.walk_forward(rows(1500, 2))
    assert report["accepted"] and report["log_loss"] < report["log_loss_base"] and report["tested"] == 1000
    up = model.predict(params, {k: 0.0 for k in features.NAMES} | {"mom_1h": 2.5}, "m")
    down = model.predict(params, {k: None for k in features.NAMES} | {"mom_1h": -2.5}, "m")
    assert up.up > 0.7 and down.down > 0.7


def test_walk_forward_never_trains_on_the_future(monkeypatch):
    seen = []
    fit = model._fit
    monkeypatch.setattr(model, "_fit", lambda x, y: seen.append(len(y)) or fit(x, y))
    model.walk_forward(rows(1200, 0))
    edges = np.linspace(400, 1200, 6, dtype=int)
    assert seen == [e - 29 for e in edges[:5]]                                    # 60 minutes of embargo, one row every two minutes


async def test_predictions_are_permanent_and_chained(world, engine):
    mint = world.token()
    await market.scan(engine.hub)
    async with session() as s:
        p = (await s.execute(select(Prediction))).scalar_one()
        assert p.mint == mint and p.model == "formula-1" and await ledger.verify_chain(s) is None
    await market.scan(engine.hub)                                                # one open prediction per token
    from sqlalchemy.exc import DBAPIError
    for q in ("UPDATE predictions SET p_up=1", "DELETE FROM predictions", "TRUNCATE predictions CASCADE"):
        with pytest.raises(DBAPIError, match="append-only"):
            async with session() as s:
                await s.execute(text(q))
    async with session() as s:                                                   # somebody with full rights changes a row
        await s.execute(text("SET LOCAL session_replication_role = replica"))
        await s.execute(text("UPDATE predictions SET p_up=0.99"))
    async with session() as s:
        assert await ledger.verify_chain(s) == p.id


@pytest.mark.parametrize("minutes,factor,down,want", [(61, 1.2, False, "up"), (61, 0.9, False, "down"), (61, 1.01, False, "flat"), (61, None, False, "gone"), (61, 1.2, True, None), (90, 1.2, False, "unknown")])
async def test_outcomes(world, engine, monkeypatch, minutes, factor, down, want):
    mint = world.token()
    await market.scan(engine.hub)
    later = now() + timedelta(minutes=minutes)
    monkeypatch.setattr(ledger, "now", lambda: later)
    if factor is None:
        world.market[mint]["price"] = None
    else:
        world.market[mint]["price"] *= factor
    if down:
        world.down.add("dex.test")
    await market.resolve_predictions(engine.hub)
    async with session() as s:
        assert (await s.execute(select(Outcome.result))).scalar_one_or_none() == want


def bars(prices, score=90):
    return [Bar(i * 60, p, 1e6, 5e6, 1e5, score if i == 0 else 0) for i, p in enumerate(prices)]


def test_backtest_fills_at_the_next_snapshot():
    t = TradingSettings(**{**preset("conservative").model_dump(), "min_score": 80, "exits": {"take_profit": [{"gain_pct": 40, "sell_pct": 100}], "stop_loss_pct": 20}})
    r = backtest.run({"a": bars([1, 2, 2, 2])}, t, 100)
    assert r["trades"] == 1 and -2 < r["last"][0]["return_pct"] < 0                # the jump right after the signal is not a profit
    r = backtest.run({"a": bars([1, 1, 1.6, 1.2, 1.2])}, t, 100)
    assert 15 < r["last"][0]["return_pct"] < 20                                    # take-profit seen at 1.6, filled at 1.2
    assert backtest.run({"a": bars([1, 1, 1], score=50)}, t, 100)["trades"] == 0 and not r["reliable"]


def test_backtest_has_no_gain_without_movement():
    t = preset("aggressive")
    r = backtest.run({str(i): bars([1.0] * 30) for i in range(5)}, t, 100)
    assert r["trades"] == 5 and r["result_sol"] < 0                                # only costs


def test_exit_rules():
    r = ExitRules(take_profit=[{"gain_pct": 50, "sell_pct": 50}, {"gain_pct": 100, "sell_pct": 100}], stop_loss_pct=20, trailing_pct=25, trailing_start_pct=30, max_hold_min=60, ai_exit_below=40)
    d = lambda **k: decide(r, State(**{"gain_pct": 0, "peak_gain_pct": 0, "held_min": 5, **k}))                                                    # noqa: E731
    assert d() is None and d(gain_pct=-19.9) is None
    assert d(gain_pct=-20).reason.startswith("Stop-loss") and d(gain_pct=-20).urgent
    assert (d(gain_pct=55, peak_gain_pct=55).step, d(gain_pct=55, peak_gain_pct=55).sell_pct) == (0, 50)
    assert d(gain_pct=55, peak_gain_pct=55, done_steps=(0,)) is None and d(gain_pct=120, peak_gain_pct=120, done_steps=(0,)).step == 1
    assert "Trailing" in d(gain_pct=49, peak_gain_pct=100, done_steps=(0,)).reason and d(gain_pct=51, peak_gain_pct=100, done_steps=(0,)) is None
    assert "AI score" in d(score=30).reason and "Held" in d(held_min=61).reason
    assert "Security" in d(gain_pct=500, peak_gain_pct=500, blockers=("mint",)).reason and "Liquidity" in d(liquidity=50, entry_liquidity=100).reason


def test_entry_needs_every_figure():
    t = TradingSettings(**{**preset("balanced").model_dump(), "min_p_up": 20})
    assert refusals(t, token(), GOOD, 80, 0.3) == []
    for change in ({"liquidity": None}, {"liquidity": 100}, {"market_cap": None}, {"volume_1h": 5}, {"pool_created_at": None}, {"pool_created_at": now()}, {"buyers_1h": 10, "sellers_1h": 90},
                   {"change_1h": 400}, {"change_1h": None}, {"promoted": True}):
        assert refusals(t, token(**change), GOOD, 80, 0.3), change
    assert refusals(t, token(), None, 80, 0.3) and refusals(t, token(), GOOD, None, 0.3) and refusals(t, token(), GOOD, 80, None) and refusals(t, token(), GOOD, 10, 0.3)
    unknown = summarise([Check(id="sell", label="s", status="unknown", detail="?")])
    assert any("no result" in x for x in refusals(t, token(), unknown, 80, 0.3))


def test_size_takes_the_smallest_limit():
    t, sol = preset("balanced"), 10**9                                            # 0.1 per trade, 0.4 per day, 0.6 in positions, 4 positions
    b = lambda **k: Budget(**{"balance": 10 * sol, "spent_24h": 0, "exposure": 0, "open_positions": 0, "plan_positions": 5, **k})                 # noqa: E731
    assert size(t, b(), 5) == (sol // 10, None) and size(t, b(), 0.05)[0] == sol // 20
    assert size(t, b(spent_24h=35 * sol // 100), 5)[0] == 5 * sol // 100 and size(t, b(exposure=57 * sol // 100), 5)[0] == 3 * sol // 100
    assert size(t, b(balance=4 * sol // 100), 5)[0] == 3 * sol // 100
    for k in ({"spent_24h": 4 * sol // 10}, {"open_positions": 4}, {"plan_positions": 0}, {"balance": sol // 100}):
        assert size(t, b(**k), 5)[0] == 0 and size(t, b(**k), 5)[1]


def test_language_model_answers_must_be_grounded():
    facts = "The score is 82 of 100. Liquidity $61,000, change +12.5%."
    assert explain.grounded("A score of 82 and 12.5% change.", facts)
    for bad in ("It will rise 300%.", "", "Score 82, guaranteed profit.", "82 " * 900):
        assert not explain.grounded(bad, facts)


def test_sealed_values_cannot_be_moved():
    x = crypt.seal("k" * 32, b"secret", "a")
    assert crypt.unseal("k" * 32, x, "a") == b"secret"
    for key, context in (("k" * 32, "b"), ("j" * 32, "a")):
        with pytest.raises(InvalidTag):
            crypt.unseal(key, x, context)
