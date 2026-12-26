"""Contract tests: every provider parses its own response format (served by the simulator) and rejects bad rows."""

import httpx
import pytest

from apex.clock import now
from apex.models import Candle, clean_candles, finite
from apex.net.client import BadResponse, ProviderClient, ProviderError, ProviderSpec
from apex.providers import crypto, dex, stocks

DAY = 86400


def client_for(payload, fake_time):
    kwargs = {"text": payload} if isinstance(payload, str) else {"json": payload}
    http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, **kwargs)))
    return ProviderClient(ProviderSpec("t", "T", "https://t.example", 600), http, sleep=fake_time.sleep, monotonic=fake_time.monotonic)


def test_unknown_is_never_zero():
    assert finite(None) is None and finite("") is None and finite("NaN") is None and finite("abc") is None
    assert finite("1.5") == 1.5 and finite(0) == 0.0


def test_impossible_candles_are_dropped():
    good = Candle(ts=2, open=1, high=2, low=.5, close=1)
    bad = [Candle(ts=1, open=0, high=1, low=0, close=1), Candle(ts=3, open=1, high=.9, low=.5, close=1), Candle(ts=4, open=1, high=2, low=1.5, close=1)]
    assert clean_candles([*bad, good, good]) == [good]


async def test_coingecko(providers):
    rows = await providers.coingecko.markets()
    btc = rows[0]
    assert (btc.id, btc.symbol, btc.rank) == ("bitcoin", "BTC", 1) and btc.price > 0 and 30 < len(btc.sparkline) < 60
    assert (await providers.coingecko.global_stats()).btc_dominance == 58.1
    assert len(await providers.coingecko.trending()) == 10
    candles = await providers.coingecko.candles("bitcoin", "4h")
    assert candles[1].ts - candles[0].ts == 14400 and candles[0].volume is None and not candles[-1].closed
    with pytest.raises(BadResponse):
        await providers.coingecko.candles("bitcoin", "1h")
    assert (await providers.coingecko.detail("bitcoin"))["exchanges"][0]["name"] == "Test Exchange A"


async def test_coingecko_drops_rows_without_price(fake_time):
    rows = await crypto.CoinGecko(client_for([
        {"id": "a", "symbol": "a", "name": "A", "current_price": None}, {"id": "b", "symbol": "b", "name": "B", "current_price": 0},
        {"id": "c", "symbol": "c", "name": "C", "current_price": 1.5, "market_cap": 0}], fake_time)).markets()
    assert [r.id for r in rows] == ["c"] and rows[0].market_cap is None and rows[0].change_24h is None


@pytest.mark.parametrize("name,interval", [("binance", "1d"), ("coinbase", "1d"), ("kraken", "1d"), ("binance", "4h"), ("coinbase", "15m")])
async def test_exchange_candles_agree(providers, name, interval):
    step = {"1d": DAY, "4h": 14400, "15m": 900}[interval]
    start = int(now()) - 50 * step
    got = await getattr(providers, name).candles("BTC", interval, start, int(now()))
    reference = {c.ts: c.close for c in await providers.binance.candles("BTC", interval, start, int(now()))}
    assert 48 <= len(got) <= 51 and got[-1].closed is False and all(c.closed for c in got[:-1])
    assert all(c.close == pytest.approx(reference[c.ts], rel=1e-6) for c in got[:-1] if c.ts in reference)
    assert all(c.volume > 0 for c in got)


async def test_binance_pagination(providers, sim):
    candles = await providers.binance.candles("ETH", "1h", int(now()) - 2500 * 3600, int(now()))
    assert len(candles) == 2500 and sim.calls["data-api.binance.vision"] == 3
    assert all(b.ts - a.ts == 3600 for a, b in zip(candles, candles[1:], strict=False))


async def test_paprika_coincap_feargreed(providers, settings):
    rows = await providers.coinpaprika.markets()
    assert rows[0]["row"]["symbol"] == "BTC" and rows[0]["row"]["max_supply"] is None
    fg = await providers.feargreed.index()
    assert 0 <= fg["value"] <= 100 and len(fg["history"]) == 30
    with pytest.raises(ProviderError, match="key"):
        await providers.coincap.markets()


async def test_both_dex_providers_normalise_to_the_same_pair(providers):
    pools = await providers.geckoterminal.trending()
    pool = next(p for p in pools if p.base_symbol == "SIMMOON")
    assert pool.network == "ethereum" and pool.image is None and pool.quote_symbol == "USDC"
    pair = await providers.dexscreener.pair(pool.network, pool.pair_address)
    assert pair.key == pool.key and pair.price == pytest.approx(pool.price, rel=1e-3) and pair.base_address == pool.base_address
    assert pair.created_at == pytest.approx(pool.created_at, abs=5)


async def test_dex_other_endpoints(providers):
    promoted = await providers.dexscreener.promoted()
    kinds = {p["kind"] for p in promoted}
    assert kinds == {"boost", "profile"}
    found = await providers.dexscreener.tokens("solana", [p["address"] for p in promoted if p["network"] == "solana"])
    assert found and all(p.network == "solana" for p in found)
    whale = (await providers.dexscreener.search("SIMWHALE"))[0]
    assert (await providers.geckoterminal.holders(whale.network, whale.base_address)).top10_pct > 70
    candles = await providers.geckoterminal.candles(whale.network, whale.pair_address, "1h")
    assert len(candles) > 100 and candles[0].ts < candles[-1].ts


def test_missing_liquidity_stays_unknown():
    pair = dex.DexScreener.parse({"chainId": "solana", "pairAddress": "p" * 20, "baseToken": {"address": "a", "symbol": "X", "name": "X"},
                                  "url": "javascript:alert(1)", "info": {"imageUrl": "http://insecure/x.png"}})
    assert pair.liquidity is None and pair.buys_24h is None and pair.url is None and pair.image is None


async def test_yahoo(providers):
    q = await providers.yahoo.quote("AAPL")
    assert q.price > 0 and q.change_pct == pytest.approx((q.price / q.previous_close - 1) * 100)
    daily = await providers.yahoo.candles("AAPL", "1d", int(now()) - 60 * DAY, int(now()))
    assert 35 < len(daily) < 45 and all(c.ts % DAY == 0 for c in daily)
    spark = await providers.yahoo.spark(["AAPL", "BRK.B", "^GSPC"])
    assert set(spark) == {"AAPL", "BRK.B", "^GSPC"}
    with pytest.raises(ProviderError):
        await providers.yahoo.quote("NOPE")


async def test_stooq_and_alphavantage(fake_time):
    with pytest.raises(BadResponse, match="key"):
        await stocks.Stooq(client_for("<html>Get your apikey</html>", fake_time)).candles("AAPL", "1d", 0, int(now()))
    csv = "Date,Open,High,Low,Close,Volume\n2024-01-02,10,12,9,11,1000\n2024-01-03,11,11,8,N/D,5\n"
    rows = await stocks.Stooq(client_for(csv, fake_time)).candles("AAPL", "1d", 0, int(now()))
    assert len(rows) == 1 and rows[0].close == 11 and rows[0].volume == 1000 and rows[0].closed
    with pytest.raises(BadResponse, match="limit"):
        await stocks.AlphaVantage(client_for({"Information": "25 requests per day"}, fake_time)).candles("AAPL", "1d", 0, int(now()))


async def test_pause_left_covers_a_refusal_and_a_full_queue(fake_time):
    http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(429)))
    client = ProviderClient(ProviderSpec("t", "T", "https://t.example", 60), http, sleep=fake_time.sleep, monotonic=fake_time.monotonic)
    assert client.pause_left == 0
    pauses = []
    for _ in range(4):  # no hint from the source: 15 s, then twice as long each time
        with pytest.raises(ProviderError):
            await client.get_json("/x")
        pauses.append(round(client.pause_left))
        fake_time.t += client.pause_left + 1
    assert pauses == [15, 30, 60, 120]
    client._tokens, client._refilled = -30.0, fake_time.monotonic()
    assert not client.circuit_open and 20 < client.pause_left < 30, "the app's own queue counts as a reason to wait"
