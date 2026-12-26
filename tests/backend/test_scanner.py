import numpy as np
import pytest

from apex.models import Candle
from apex.scanner.engine import DEFAULTS, score
from apex.scanner.service import ScannerConfig, ScannerService

rng = np.random.default_rng(3)


def bars(closes, volumes=None, spread=0.005):
    closes = np.asarray(closes, float)
    volumes = np.full(closes.size, 1000.0) if volumes is None else volumes
    opens = np.r_[closes[0], closes[:-1]]
    return [Candle(ts=i * 86400, open=o, high=max(o, c) * (1 + spread), low=min(o, c) * (1 - spread), close=c, volume=v)
            for i, (o, c, v) in enumerate(zip(opens, closes, volumes, strict=True))]


def quiet(n=150):
    """Small zig-zag without trend, volume change or breakout."""
    return 100 + np.sin(np.arange(n) * 0.9) * 0.8 + np.sin(np.arange(n) * 0.13) * 1.2


def factor(result, key):
    return next(f for f in result["factors"] if f["key"] == key)


def test_points_add_up_to_the_score():
    for seed in range(25):
        r = np.random.default_rng(seed)
        closes = 100 * np.exp(np.cumsum(r.normal(0, 0.04, 160)))
        result = score(bars(closes, r.uniform(100, 9000, 160)), breadth=float(r.uniform(0, 100)))
        assert result["score"] == pytest.approx(sum(f["points"] for f in result["factors"]), abs=0.05)
        assert 0 <= result["score"] <= result["max_score"] <= 100.05
        for f in result["factors"]:
            assert f["points"] == pytest.approx(f["weight"] * f["strength"], abs=0.051) and f["text"]


def test_weights_are_normalised_to_100():
    result = score(bars(quiet()), 50, {"volume": {"weight": 100, "threshold": 1.8}})
    assert sum(f["weight"] for f in result["factors"]) == pytest.approx(100, abs=0.1)


def test_quiet_market_scores_low():
    assert score(bars(quiet()), breadth=50)["score"] < 15


def test_volume_spike():
    v = np.full(150, 1000.0)
    v[-1] = 6000
    result = score(bars(quiet(), v))
    assert factor(result, "volume")["strength"] == 1 and "6.0 times" in factor(result, "volume")["text"]


def test_breakout_up_and_down():
    c = quiet()
    c[-1] = 112
    up = score(bars(c))
    assert factor(up, "breakout")["direction"] == "up" and factor(up, "momentum")["strength"] > 0.9 and up["direction"] == "up"
    c[-1] = 88
    assert factor(score(bars(c)), "breakout")["direction"] == "down"


def test_trend_cross_is_dated():
    c = np.r_[np.linspace(130, 100, 100), np.linspace(100, 125, 22)]
    result = score(bars(c), config={"trend": {"weight": 14, "threshold": 20}})
    assert factor(result, "trend")["direction"] == "up" and "crossed above" in factor(result, "trend")["text"]


def test_volatility_divergence_and_liquidity():
    c = quiet()
    c[-5:] = [100, 107, 98, 108, 97]
    assert factor(score(bars(c)), "volatility")["strength"] > 0.9
    rising = np.r_[np.full(140, 100.0) + np.sin(np.arange(140)), 100 + np.cumsum([3, -1, 3, -1, 3, -1, 3, -1, 3, -1])]
    heavy_on_down_days = np.r_[np.full(140, 1000.0), np.tile([300.0, 3000.0], 5)]
    d = factor(score(bars(rising, heavy_on_down_days)), "divergence")
    assert d["strength"] > 0.5 and d["direction"] == "down"
    v = np.full(150, 1000.0)
    v[-5:] = 150
    assert factor(score(bars(quiet(), v)), "liquidity")["strength"] == 1


def test_missing_volume_is_unavailable_not_zero():
    candles = [c.model_copy(update={"volume": None}) for c in bars(quiet())]
    result = score(candles)
    assert not factor(result, "volume")["available"] and result["max_score"] < 100


def test_forming_candle_and_short_history():
    data = bars(quiet())
    wild = Candle(ts=150 * 86400, open=100, high=900, low=100, close=900, volume=1e9, closed=False)
    assert score([*data, wild]) == score(data)
    assert score(data[:30]) is None


def test_config_validation():
    with pytest.raises(ValueError, match="unknown"):
        ScannerConfig(factors={"magic": {"weight": 1, "threshold": 1}})
    with pytest.raises(ValueError, match="above zero"):
        ScannerConfig(factors={k: {**v, "weight": 0} for k, v in DEFAULTS.items()})
    with pytest.raises(ValueError, match="between 2 and 50"):
        ScannerConfig(factors={"trend": {"weight": 1, "threshold": 1}})


async def test_full_run_is_stored_and_survives_a_dead_provider(db, market, sim):
    service = ScannerService(db, market)
    ids = [f"crypto:{c}" for c in ("bitcoin", "ethereum", "solana", "cardano", "tron", "litecoin", "stellar", "sui", "aptos", "cosmos", "aave")]
    result = await service.run([*ids, "stock:AAPL"])
    assert result["scanned"] == 12
    latest = service.latest()
    assert latest["synthetic"] and "crypto" in latest["breadth"] and len(latest["results"]) == 12
    assert latest["results"][0]["score"] >= latest["results"][-1]["score"]
    sim.faults["query1.finance.yahoo.com"] = "down"
    assert (await service.run(["crypto:bitcoin", "stock:TSLA"]))["scanned"] == 1
    assert service.latest()["results"][0]["score_change"] is not None
    assert (await service.explain("crypto:bitcoin"))["score"] is not None


async def test_a_refusal_delays_the_scan_but_drops_nothing(db, market, sim, monkeypatch):
    """Yahoo answers 429 without saying for how long. The scan waits for the pause and then goes on."""
    waited = []

    async def sleep(seconds):
        waited.append(seconds)
        sim.faults.pop("query1.finance.yahoo.com", None)
        market.p.yahoo.client._open_until = 0.0

    monkeypatch.setattr("apex.market.service.asyncio.sleep", sleep)
    sim.faults["query1.finance.yahoo.com"] = "limited"
    result = await ScannerService(db, market).run(["crypto:bitcoin", "stock:AAPL", "stock:TSLA", "stock:KO"])
    assert result["scanned"] == 4 and waited and 29 < waited[0] < 31


async def test_a_scan_does_not_wait_forever(db, market, sim):
    sim.faults["query1.finance.yahoo.com"] = "limited"
    result = await ScannerService(db, market, patience=5).run(["crypto:bitcoin", "stock:AAPL", "stock:TSLA"])
    assert result["scanned"] == 1 and result["requested"] == 3
