import numpy as np
import pytest

from apex.backtest.engine import run
from apex.backtest.service import BacktestRequest, BacktestService
from apex.backtest.strategy import INDICATORS, PRESETS, Strategy, signals
from apex.clock import now

DAY = 86400


def make(opens, highs=None, lows=None, closes=None, volume=1000.0):
    o = np.array(opens, float)
    c = o.copy() if closes is None else np.array(closes, float)
    return {"ts": np.arange(o.size) * DAY, "open": o, "high": np.maximum(o, c) if highs is None else np.array(highs, float),
            "low": np.minimum(o, c) if lows is None else np.array(lows, float), "close": c, "volume": np.full(o.size, volume)}


def walk(n=600, seed=5):
    r = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(r.normal(0.0005, 0.025, n)))
    o = np.r_[100, c[:-1]] * (1 + r.normal(0, 0.004, n))
    return {"ts": np.arange(n) * DAY, "open": o, "high": np.maximum(o, c) * (1 + r.uniform(0, .01, n)), "low": np.minimum(o, c) * (1 - r.uniform(0, .01, n)),
            "close": c, "volume": r.uniform(1e3, 1e4, n)}


def price_rule(op, level):
    return {"left": {"kind": "price", "field": "close"}, "op": op, "right": {"kind": "value", "value": level}}


def strat(entry, exit=None, **kw):
    return Strategy(entry={"match": "all", "conditions": [entry]}, exit={"match": "any", "conditions": [exit] if exit else []}, **kw)


def go(series, strategy, cash=1000.0, fee=0, slip=0, pct=100, slots=1, start=0):
    return run(series if "ts" not in series else {"a": series}, strategy, start, cash, fee, slip, pct, slots, 365)


def test_trade_by_hand_fills_at_the_next_open():
    b = make([10, 10, 12, 13, 20, 18], closes=[10, 11, 13, 19, 20, 18])
    out = go(b, strat(price_rule("above", 10.5), price_rule("above", 18.5)), fee=100, slip=100)
    t = out["trades"][0]
    # signal at the close of bar 1 -> bought at the open of bar 2 (12) with 1% slippage and 1% fee
    assert (t["signal_ts"], t["entry_ts"], t["entry_price"]) == (1 * DAY, 2 * DAY, pytest.approx(12.12))
    assert t["quantity"] == pytest.approx(1000 / (12.12 * 1.01))
    # exit signal at the close of bar 3 -> sold at the open of bar 4 (20)
    assert t["exit_ts"] == 4 * DAY and t["exit_price"] == pytest.approx(19.8)
    assert t["pnl"] == pytest.approx(19.8 * t["quantity"] * .99 - 1000)


def test_stop_target_gap_and_ambiguous_bar():
    enter = price_rule("above", 0)
    stopped = go(make([10, 10, 10], [10, 10, 10], [10, 10, 8], [10, 10, 9]), strat(enter, stop_loss_pct=10))["trades"][0]
    assert stopped["reason"] == "stop loss" and stopped["exit_price"] == pytest.approx(9)
    gap = go(make([10, 10, 7], [10, 10, 7.5], [10, 10, 6], [10, 10, 7]), strat(enter, stop_loss_pct=10))["trades"][0]
    assert gap["exit_price"] == pytest.approx(7), "a gap through the stop fills at the open, not at the stop"
    target = go(make([10, 10, 10], [10, 10, 12], [10, 10, 10], [10, 10, 11]), strat(enter, take_profit_pct=10))["trades"][0]
    assert target["reason"] == "take profit" and target["exit_price"] == pytest.approx(11)
    both = go(make([10, 10, 10], [10, 10, 12], [10, 10, 8], [10, 10, 11]), strat(enter, stop_loss_pct=10, take_profit_pct=10))["trades"][0]
    assert both["reason"] == "stop loss", "the unfavourable case is assumed"


def test_trailing_stop_uses_the_peak_of_earlier_bars():
    b = make([10, 10, 14, 15], [10, 10, 20, 15], [10, 10, 14, 15], [10, 10, 19, 15])
    t = go(b, strat(price_rule("above", 0), trailing_stop_pct=25))["trades"][0]
    assert t["exit_ts"] == 3 * DAY and t["exit_price"] == pytest.approx(15)  # peak 20 -> stop 15, not hit inside the peak bar itself


def test_max_bars():
    t = go(make([10] * 10), strat(price_rule("above", 0), max_bars=3))["trades"][0]
    assert t["bars"] == 3 and (t["exit_ts"] - t["entry_ts"]) == 3 * DAY


@pytest.mark.parametrize("preset", PRESETS, ids=lambda p: p["key"])
def test_no_look_ahead(preset):
    """Hiding the future must not change anything that already happened."""
    strategy = Strategy(**preset["strategy"])
    full = {"a": walk(), "b": walk(seed=9)}
    whole = go(full, strategy, slots=2, pct=50, fee=10, slip=5, start=210 * DAY)
    assert len(whole["trades"]) >= 3
    for cut in (300, 417, 555):
        part = go({k: {f: x[:cut] for f, x in b.items()} for k, b in full.items()}, strategy, slots=2, pct=50, fee=10, slip=5, start=210 * DAY)
        done = [t for t in part["trades"] if t["reason"] != "end of test"]
        assert done == [t for t in whole["trades"] if t["exit_ts"] < cut * DAY and t["reason"] != "end of test"][:len(done)]
        assert part["equity"][:-1] == pytest.approx(whole["equity"][:cut - 211])


@pytest.mark.parametrize("name", INDICATORS)
def test_every_offered_indicator_is_causal(name):
    b = walk()
    params = {p[0]: p[1] for p in INDICATORS[name]["params"]}
    full, part = INDICATORS[name]["fn"](b, params), INDICATORS[name]["fn"]({k: v[:300] for k, v in b.items()}, params)
    for output in INDICATORS[name]["outputs"]:
        np.testing.assert_allclose(full[output][:300], part[output], rtol=1e-9)


def test_cash_is_conserved_and_never_negative():
    out = go({k: walk(seed=i) for i, k in enumerate("abcde")}, Strategy(**PRESETS[4]["strategy"]), slots=3, pct=40, fee=10, slip=5)
    assert out["equity"][-1] == pytest.approx(1000 + sum(t["pnl"] for t in out["trades"]))
    assert min(out["equity"]) > 0


def test_benchmark_by_hand():
    out = go({"a": make([10, 20, 30]), "b": make([10, 10, 10])}, strat(price_rule("above", 999), max_bars=1))
    assert out["benchmark"] == pytest.approx([1000, 1500, 2000]) and out["metrics"]["total_return"] == 0 and out["metrics"]["win_rate"] is None


def test_crossing_needs_a_change_of_side():
    s = strat({"left": {"kind": "price"}, "op": "crosses_above", "right": {"kind": "value", "value": 5}}, max_bars=1)
    assert signals(s.entry, make([6, 7, 4, 5, 6, 7])).tolist() == [False, False, False, False, True, False]


def test_validation_messages():
    with pytest.raises(ValueError, match="way to exit"):
        strat(price_rule("above", 1))
    with pytest.raises(ValueError, match="between 2 and 100"):
        strat({"left": {"kind": "indicator", "name": "rsi", "params": {"period": 1}}, "op": "above", "right": {"kind": "value", "value": 5}}, max_bars=1)
    with pytest.raises(ValueError, match="shorter than slow"):
        strat({"left": {"kind": "indicator", "name": "macd", "params": {"fast": 30}}, "op": "above", "right": {"kind": "value", "value": 5}}, max_bars=1)
    with pytest.raises(ValueError, match="30 bars"):
        BacktestRequest(strategy=PRESETS[0]["strategy"], assets=["crypto:bitcoin"], start=now() - 5 * DAY)


async def test_service_with_mixed_assets(db, market):
    service = BacktestService(db, market)
    out = await service.run(BacktestRequest(strategy=PRESETS[4]["strategy"], assets=["crypto:bitcoin", "stock:AAPL"], start=now() - 700 * DAY,
                                            max_positions=2, position_pct=50))
    r = out["result"]
    assert r["metrics"]["trades"] > 10 and r["synthetic"] and {s["source"] for s in r["sources"]} == {"Binance", "Yahoo Finance"}
    assert r["curve"][0]["ts"] >= now() - 702 * DAY and any("survivorship" in w for w in r["warnings"])
    assert service.list()[0]["id"] == out["id"] and service.get(out["id"])["result"]["metrics"] == r["metrics"] and service.delete(out["id"])
