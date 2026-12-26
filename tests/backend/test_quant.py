"""Indicators are checked against published worked examples, hand calculations and naive re-implementations."""

import math

import numpy as np
import pytest

from apex.models import Candle
from apex.quant import indicators as ind
from apex.quant import levels, risk
from apex.quant.snapshot import snapshot

# Worked example published by StockCharts ChartSchool for the 14-period RSI.
CLOSES = [44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433, 46.0826, 45.8931, 46.0328,
          45.6140, 46.2820, 46.2820, 46.0028, 46.0328, 46.4116, 46.2222, 45.6439, 46.2122, 46.2521, 45.7137, 46.4515,
          45.7835, 45.3548, 44.0288, 44.1783, 44.2181, 44.5672, 43.4205, 42.6628, 43.1314]
RSI = [70.53, 66.32, 66.55, 69.41, 66.36, 57.97, 62.93, 63.26, 56.06, 62.38, 54.71, 50.42, 39.99, 41.46, 41.87, 45.46,
       37.30, 33.08, 37.77]

rng = np.random.default_rng(7)
WALK = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 400)))
HIGH, LOW = WALK * (1 + rng.uniform(0, 0.02, 400)), WALK * (1 - rng.uniform(0, 0.02, 400))
VOLUME = rng.uniform(1e3, 1e5, 400)


def test_rsi_matches_published_example():
    out = ind.rsi(CLOSES, 14)
    assert np.isnan(out[:14]).all()
    assert out[14:] == pytest.approx(RSI, abs=0.08)


def test_rsi_extremes():
    assert ind.rsi(np.arange(1, 40.0))[-1] == 100
    assert ind.rsi(np.arange(40.0, 1, -1))[-1] == 0
    assert ind.rsi(np.full(40, 5.0))[-1] == 50


def test_ema_matches_published_example():
    # StockCharts ChartSchool, 10-period EMA
    prices = [22.27, 22.19, 22.08, 22.17, 22.18, 22.13, 22.23, 22.43, 22.24, 22.29, 22.15, 22.39, 22.38, 22.61, 23.36]
    assert ind.ema(prices, 10)[9:] == pytest.approx([22.22, 22.21, 22.24, 22.27, 22.33, 22.52], abs=0.006)


def test_moving_average_and_bollinger_against_naive_loops():
    lower, mid, upper = ind.bollinger(WALK, 20, 2)
    for i in (19, 57, 399):
        window = WALK[i - 19:i + 1]
        mean = sum(window) / 20
        sd = math.sqrt(sum((x - mean) ** 2 for x in window) / 20)
        assert mid[i] == pytest.approx(mean)
        assert (lower[i], upper[i]) == pytest.approx((mean - 2 * sd, mean + 2 * sd))


def test_macd_definition():
    line, signal, hist = ind.macd(WALK)
    assert line[-1] == pytest.approx(ind.ema(WALK, 12)[-1] - ind.ema(WALK, 26)[-1])
    assert hist[-1] == pytest.approx(line[-1] - signal[-1])
    assert np.isnan(signal[:33]).all() and np.isfinite(signal[33:]).all()


def test_atr_by_hand():
    h, lo, c = [10, 12, 11, 15], [8, 9, 9, 13], [9, 11, 10, 14]
    # true ranges: 2, 3, 2, 5 -> first ATR(3) = 7/3, then (7/3 * 2 + 5) / 3
    assert ind.true_range(h, lo, c) == pytest.approx([2, 3, 2, 5])
    assert ind.atr(h, lo, c, 3)[2:] == pytest.approx([7 / 3, (14 / 3 + 5) / 3])


def test_vwap_variants():
    p, v = np.array([10.0, 20, 30, 40]), np.array([1.0, 3, 1, 1])
    assert ind.vwap(p, p, p, v)[-1] == pytest.approx((10 + 60 + 30 + 40) / 6)
    assert ind.vwap(p, p, p, v, period=2)[1:] == pytest.approx([17.5, 22.5, 35])
    assert ind.vwap(p, p, p, v, session=[1, 1, 2, 2]) == pytest.approx([10, 17.5, 30, 35])
    assert np.isnan(ind.vwap(p, p, p, np.zeros(4))).all()


def test_obv_and_donchian():
    assert ind.obv([1, 2, 2, 1], [5, 6, 7, 8]) == pytest.approx([0, 6, 6, -2])
    low, high = ind.donchian([5, 6, 7, 20], [1, 2, 3, 4], 2)
    assert high[3] == 7 and low[3] == 2, "the current bar must not be part of its own channel"


CAUSAL = {
    "sma": lambda n: ind.sma(WALK[:n], 20), "ema": lambda n: ind.ema(WALK[:n], 20), "rsi": lambda n: ind.rsi(WALK[:n]),
    "macd": lambda n: ind.macd(WALK[:n])[2], "bollinger": lambda n: ind.bollinger(WALK[:n])[0],
    "atr": lambda n: ind.atr(HIGH[:n], LOW[:n], WALK[:n]), "obv": lambda n: ind.obv(WALK[:n], VOLUME[:n]),
    "vwap": lambda n: ind.vwap(HIGH[:n], LOW[:n], WALK[:n], VOLUME[:n], period=20),
    "donchian": lambda n: ind.donchian(HIGH[:n], LOW[:n])[1], "roc": lambda n: ind.roc(WALK[:n], 10),
}


@pytest.mark.parametrize("name", CAUSAL)
def test_indicators_never_use_the_future(name):
    np.testing.assert_allclose(CAUSAL[name](400)[:250], CAUSAL[name](250), rtol=1e-9)


@pytest.mark.parametrize("name", CAUSAL)
@pytest.mark.parametrize("n", [0, 1, 5])
def test_short_input_is_safe(name, n):
    assert CAUSAL[name](n).size == n


def test_bad_periods():
    with pytest.raises(ValueError):
        ind.sma([1, 2], 0)
    with pytest.raises(ValueError):
        ind.macd(WALK, 26, 12)


# --- risk -----------------------------------------------------------------------------------------------
def test_drawdown_by_hand():
    dd = risk.max_drawdown([100, 120, 90, 60, 130, 117])
    assert dd["pct"] == pytest.approx(-50) and (dd["peak"], dd["trough"], dd["recovered"]) == (1, 3, 4)
    assert dd["current_pct"] == pytest.approx(-10)
    assert risk.max_drawdown([1, 2, 3])["pct"] == 0 and risk.max_drawdown([1]) is None


def test_sharpe_by_hand():
    r = [0.01, -0.005] * 15
    mean, sd = 0.0025, 0.0075 * math.sqrt(30 / 29)
    assert risk.sharpe(r, 252) == pytest.approx(mean / sd * math.sqrt(252))
    assert risk.sharpe([0.01] * 30, 252) is None and risk.sharpe([0.01, 0.02], 252) is None
    assert risk.sortino(r, 252) == pytest.approx(mean / math.sqrt(0.005**2 / 2) * math.sqrt(252))


def test_volatility_and_correlation():
    steady = 100 * 1.001 ** np.arange(50)
    assert risk.volatility(steady, 365) == pytest.approx(0, abs=1e-9)
    assert risk.volatility(WALK, 365) == pytest.approx(2 * math.sqrt(365), rel=0.15)
    assert risk.correlation(WALK, WALK) == pytest.approx(1)
    assert risk.correlation(WALK, 1 / WALK) < -0.99
    assert risk.correlation(steady, WALK[:50]) is None


def test_risk_reward():
    long = risk.risk_reward(100, 95, 115)
    assert long["ratio"] == pytest.approx(3) and long["breakeven_win_rate"] == pytest.approx(0.25)
    assert risk.risk_reward(100, 105, 85)["ratio"] == pytest.approx(3)
    assert risk.risk_reward(100, 105, 115) is None and risk.risk_reward(100, 100, 110) is None


# --- levels and snapshot --------------------------------------------------------------------------------
def test_support_and_resistance_of_a_range():
    x = 100 + 10 * np.sin(np.arange(200) / 6)
    found = levels.support_resistance(x + 0.3, x - 0.3, x)
    assert found["support"][0]["price"] == pytest.approx(89.8, abs=0.6) and found["support"][0]["touches"] >= 4
    assert found["resistance"][0]["price"] == pytest.approx(110.2, abs=0.6)


def test_regime():
    up = 100 * 1.01 ** np.arange(100)
    assert levels.regime(up * 1.01, up * 0.99, up)["trend"] == "up"
    assert levels.regime(up[::-1] * 1.01, up[::-1] * 0.99, up[::-1])["trend"] == "down"
    assert levels.regime([1], [1], [1])["label"] == "unknown"


def test_snapshot_ignores_forming_candle_and_reports_unknown():
    bars = [Candle(ts=i * 86400, open=p, high=p * 1.01, low=p * 0.99, close=p) for i, p in enumerate(WALK[:120])]
    a = snapshot(bars, "crypto", "1d")
    b = snapshot([*bars, Candle(ts=120 * 86400, open=1, high=999, low=1, close=999, closed=False)], "crypto", "1d")
    assert a == b
    assert a["volume_ratio"] is None and a["sma200"] is None and a["rsi14"] is not None
    assert snapshot([], "crypto", "1d") == {"bars": 0}
