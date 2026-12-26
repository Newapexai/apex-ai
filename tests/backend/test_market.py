from datetime import UTC, date, datetime

import pytest

from apex import clock
from apex.clock import now
from apex.market.hours import close_time, holidays, last_session_settled, market_status
from apex.market.service import MarketService, UnknownAsset, split_id
from apex.models import Candle
from apex.net.cache import Cache, DataUnavailable
from apex.net.client import BadResponse

DAY = 86400
BINANCE, GECKO, PAPRIKA = "data-api.binance.vision", "api.coingecko.com", "api.coinpaprika.com"

YAHOO = "query1.finance.yahoo.com"


async def test_table_uses_exchange_prices_and_names_both_sources(market):
    rows, prov = await market.crypto_table()
    btc = next(r for r in rows if r["id"] == "bitcoin")
    assert prov.source == "CoinGecko" and prov.synthetic and btc["price_source"] == "Binance"
    assert next(r for r in rows if r["symbol"] == "USDT")["price_source"] == "CoinGecko"


async def test_table_falls_back_to_paprika_with_canonical_ids(market, sim):
    sim.faults[GECKO] = "down"
    rows, prov = await market.crypto_table()
    assert prov.source == "CoinPaprika"
    assert {"bitcoin", "ethereum", "dogecoin"} <= {r["id"] for r in rows}


async def test_total_outage_shows_last_values_as_stale(market, sim):
    fresh, _ = await market.crypto_table()
    clock.travel(3600)
    sim.faults["*"] = "down"
    rows, prov = await market.crypto_table()
    assert prov.status == "stale" and rows[0]["price"] == pytest.approx(fresh[0]["price"], rel=0.05)
    assert rows[0]["price_source"] == "CoinGecko", "stale exchange prices must not be laid over the table"


async def test_wrong_symbol_match_is_rejected(market, sim, monkeypatch):
    """Another token that shares the ticker must not lend its price or candles."""
    real = market.p.binance.tickers

    async def tickers():
        out = await real()
        out["SOL"]["price"] *= 3
        return out
    monkeypatch.setattr(market.p.binance, "tickers", tickers)
    rows, _ = await market.crypto_table()
    assert next(r for r in rows if r["id"] == "solana")["price_source"] == "CoinGecko"
    series, prov = await market.candles("crypto:solana", "4h", int(now()) - 10 * DAY)
    solana = next(r for r in rows if r["id"] == "solana")
    assert prov.source != "Binance" and series[-1].close == pytest.approx(solana["price"], rel=0.1)


async def test_candles_are_stored_and_updated_incrementally(market, sim, db):
    start = int(now()) - 400 * DAY
    first, prov = await market.candles("crypto:bitcoin", "1d", start)
    assert prov.source == "Binance" and len(first) in (400, 401) and not first[-1].closed
    calls = sim.calls[BINANCE]
    again, _ = await market.candles("crypto:bitcoin", "1d", start)
    assert again == first and sim.calls[BINANCE] == calls, "a repeated request is served from the store"
    stored = db.one("SELECT COUNT(*) n, MAX(ts) t FROM candles WHERE asset_id='crypto:bitcoin'")
    assert stored["n"] == len(first) - 1 and stored["t"] == first[-2].ts, "the forming candle is not stored"
    clock.travel(3 * DAY)
    later, _ = await market.candles("crypto:bitcoin", "1d", start)
    assert len(later) == len(first) + 3 and [c.ts for c in later] == sorted({c.ts for c in later})


async def test_historic_range_then_recent_range_leaves_no_gap(market):
    end = int(now()) - 200 * DAY
    old, _ = await market.candles("crypto:ethereum", "1d", end - 50 * DAY, end)
    assert old[-1].ts <= end
    full, _ = await market.candles("crypto:ethereum", "1d", end - 50 * DAY)
    assert all(b.ts - a.ts == DAY for a, b in zip(full, full[1:], strict=False)) and len(full) >= 250


async def test_candle_fallback_and_last_resort(market, sim):
    sim.faults[BINANCE] = "limited"
    series, prov = await market.candles("crypto:bitcoin", "1d", int(now()) - 30 * DAY)
    assert prov.source == "Coinbase" and len(series) >= 30
    clock.travel(2 * DAY)
    sim.faults["*"] = "down"
    late, prov = await market.candles("crypto:bitcoin", "1d", int(now()) - 30 * DAY)
    assert prov.status == "stale" and len(late) >= 27
    with pytest.raises(DataUnavailable):
        await market.candles("crypto:cardano", "1d", int(now()) - 30 * DAY)


async def test_split_adjustment_reloads_history(market, db):
    start = int(now()) - 100 * DAY
    await market.candles("stock:AAPL", "1d", start)
    db.execute("UPDATE candles SET open=open*4, high=high*4, low=low*4, close=close*4")
    clock.travel(4 * DAY)
    series, _ = await market.candles("stock:AAPL", "1d", start)
    closes = [c.close for c in series]
    assert max(closes) / min(closes) < 2.5, "old unadjusted prices must be gone"


async def test_stock_table_and_quote_fallback(market, sim):
    rows, prov = await market.stock_table()
    assert prov.source == "Yahoo Finance" and prov.status == "delayed" and prov.delay_minutes == 15 and len(rows) == 100
    apple = next(r for r in rows if r["symbol"] == "AAPL")
    assert apple["sector"] == "Technology" and apple["traded"] == pytest.approx(apple["volume"] * apple["price"])
    own_page = await market.quote("stock:AAPL")
    assert own_page.price == pytest.approx(apple["price"], rel=1e-3) and own_page.change_pct == pytest.approx(apple["change_pct"], abs=0.1)
    sim.faults["query1.finance.yahoo.com"] = "down"
    quote = await market.quote("stock:MSFT")
    assert quote.provenance.source == "Yahoo Finance" and quote.name == "Microsoft"
    with pytest.raises(DataUnavailable):
        await market.quote("etf:SPY")


async def test_todays_bar_is_there_right_after_a_restart(market, settings, db):
    start = int(now()) - 60 * DAY
    before, _ = await market.candles("crypto:bitcoin", "1d", start)
    again = MarketService(settings, db, Cache(db), market.p)
    after, _ = await again.candles("crypto:bitcoin", "1d", start)
    assert not before[-1].closed and after[-1].ts == before[-1].ts and not after[-1].closed


async def test_a_closed_exchange_is_not_asked_again(market, sim):
    week = 7 * DAY
    saturday = ny(2026, 1, 3, 12) + ((now() - ny(2026, 1, 3, 12)) // week + 1) * week
    clock.travel(saturday - now())
    first, _ = await market.candles("stock:AAPL", "1d", int(now()) - 60 * DAY)
    calls = sim.calls[YAHOO]
    clock.travel(20 * 3600)
    again, _ = await market.candles("stock:AAPL", "1d", int(now()) - 60 * DAY)
    assert sim.calls[YAHOO] == calls and again[-1] == first[-1]
    clock.travel(2 * DAY)  # Tuesday morning: Monday's bar has to be fetched
    later, _ = await market.candles("stock:AAPL", "1d", int(now()) - 60 * DAY)
    assert sim.calls[YAHOO] > calls and later[-1].ts > first[-1].ts


def test_last_session_settled():
    assert last_session_settled(ny(2026, 12, 26, 12)) == ny(2026, 12, 24, 16, 30)  # Saturday after Christmas
    assert last_session_settled(ny(2026, 3, 10, 16, 10)) == ny(2026, 3, 9, 16, 30)
    assert last_session_settled(ny(2026, 3, 10, 16, 40)) == ny(2026, 3, 10, 16, 30)


async def test_search(market):
    await market.crypto_table()
    assert (await market.search("btc"))[0]["id"] == "crypto:bitcoin"
    assert (await market.search("apple"))[0]["id"] == "stock:AAPL"
    found = await market.search("zsim")
    assert [f["id"] for f in found] == ["stock:ZSIM"], "no listings abroad and no options"
    assert (await market.asset("stock:ZSIM")).name.startswith("Zsim") and (await market.quote("stock:ZSIM")).price > 0
    assert (await market.search("s&p 500"))[0]["id"] in ("index:^GSPC", "etf:VOO", "etf:SPY")
    assert await market.search("  ") == []


async def test_search_offers_the_ticker_while_the_stock_source_pauses(market, sim):
    sim.faults["query1.finance.yahoo.com"] = "limited"
    found = await market.search("snap")
    assert found[0]["id"] == "stock:SNAP" and "if there is one" in found[0]["name"]
    assert not any(f["id"].startswith("stock:") for f in await market.search("some words"))


@pytest.mark.parametrize("bad", ["", "crypto:", "stock:../../x", "crypto:a/b", "dex:solana", "evil:x", "stock:aapl", "index:GSPC"])
def test_asset_ids_are_validated(bad):
    with pytest.raises(UnknownAsset):
        split_id(bad)


def ny(y, m, d, hh, mm=0):
    from zoneinfo import ZoneInfo
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo("America/New_York")).astimezone(UTC).timestamp()


def test_exchange_calendar():
    # Published NYSE holiday schedule
    assert set(holidays(2025)) == {date(2025, 1, 1), date(2025, 1, 20), date(2025, 2, 17), date(2025, 4, 18), date(2025, 5, 26),
                                   date(2025, 6, 19), date(2025, 7, 4), date(2025, 9, 1), date(2025, 11, 27), date(2025, 12, 25)}
    assert set(holidays(2026)) == {date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
                                   date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)}
    assert date(2021, 12, 31) not in holidays(2021) and date(2022, 1, 1) not in holidays(2022)
    assert close_time(date(2025, 7, 3)).hour == 13 and close_time(date(2025, 11, 28)).hour == 13 and close_time(date(2026, 7, 3)) is None


def test_market_status():
    assert market_status(ny(2026, 3, 10, 9, 30))["open"] and not market_status(ny(2026, 3, 10, 16))["open"]
    christmas = market_status(ny(2026, 12, 25, 12))
    assert christmas["reason"] == "Christmas" and christmas["next_open"] == ny(2026, 12, 28, 9, 30)
    assert market_status(ny(2026, 3, 10, 8))["next_open"] == ny(2026, 3, 10, 9, 30)


async def test_a_delisted_binance_pair_is_ignored(market, sim, monkeypatch):
    real = sim.routes["data-api.binance.vision"]

    def frozen(request, path, q):
        rows = real(request, path, q)
        if path.endswith("/ticker/24hr"):
            for r in rows:
                if r["symbol"] == "SOLUSDT":
                    r |= {"lastPrice": "1.0", "closeTime": r["closeTime"] - 400 * DAY * 1000}
        return rows

    monkeypatch.setitem(sim.routes, "data-api.binance.vision", frozen)
    assert "SOL" not in (await market.binance_tickers()).value
    row, _ = await market.coin_row("solana")
    assert row["price"] > 5
    _, prov = await market.candles("crypto:solana", "1d", int(now()) - 60 * DAY)
    assert prov.source == "Coinbase"


async def test_an_unconfirmed_pair_needs_the_right_price(market):
    async def load(_start, _end):
        return [Candle(ts=int(now()) - 100, open=5, high=5, low=5, close=5, volume=1, closed=False)]

    assert await market._checked("Kraken", load, 5.2, DAY)(0, 0)
    for price in (400.0, None):
        with pytest.raises(BadResponse, match="same coin"):
            await market._checked("Kraken", load, price, DAY)(0, 0)


def test_stablecoins_are_recognised(market):
    def coin(symbol, price, week):
        return {"symbol": symbol, "price": price, "change_7d": week}

    assert all(market.pegged(coin(*c)) for c in (("USDT", 1.0, 0.0), ("USDGO", 1.0, 0.0), ("EURCV", 1.17, 0.4), ("XYZ", 0.999, 0.05)))
    assert not any(market.pegged(coin(*c)) for c in (("BTC", 48000, 3.0), ("ARB", 1.01, 6.0)))


async def test_no_session_means_no_change(market, sim, monkeypatch):
    """After a holiday Yahoo already compares with the last price itself, which would read as 0.00%."""
    real = sim.routes[YAHOO]

    def empty(request, path, q):
        data = real(request, path, q)
        for item in data["spark"]["result"]:
            r = item["response"][0]
            r["indicators"]["quote"][0] = {}
            r["meta"]["chartPreviousClose"] = r["meta"]["regularMarketPrice"]
        return data

    monkeypatch.setitem(sim.routes, YAHOO, empty)
    rows, _ = await market.indices()
    assert rows[0]["price"] > 0 and rows[0]["change_pct"] is None and rows[0]["change"] is None
