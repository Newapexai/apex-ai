"""Free US stock sources. Yahoo is keyless but unofficial; Stooq and Alpha Vantage need a free key."""

import csv
import io
import re
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from ..clock import now
from ..models import INTERVAL_SECONDS, Candle, StockRow, clean_candles, finite
from ..net.client import BadResponse, ProviderClient

NEW_YORK = ZoneInfo("America/New_York")


def day_ts(date: str, fmt: str = "%Y-%m-%d") -> int:
    """Daily bars are stamped 00:00 UTC of the trading day, whatever the source."""
    return int(datetime.strptime(date, fmt).replace(tzinfo=UTC).timestamp())


def _day_closed(ts: int) -> bool:
    """A daily stock bar is final after 16:20 New York time on its day."""
    day = datetime.fromtimestamp(ts, UTC)
    return datetime.fromtimestamp(now(), NEW_YORK) > datetime(day.year, day.month, day.day, 16, 20, tzinfo=NEW_YORK)


US_EXCHANGES = {"NMS", "NGM", "NCM", "NYQ", "ASE", "PCX", "BTS"}


class Yahoo:
    RANGES = {"5m": 59 * 86400, "15m": 59 * 86400, "1h": 725 * 86400, "1d": 40 * 365 * 86400, "1w": 40 * 365 * 86400}
    NAMES = {"5m": "5m", "15m": "15m", "1h": "60m", "1d": "1d", "1w": "1wk"}

    def __init__(self, client: ProviderClient):
        self.client = client

    async def _chart(self, symbol: str, params: dict[str, Any]) -> dict[str, Any]:
        chart = (await self.client.get_json(f"/v8/finance/chart/{symbol.replace('.', '-')}", params))["chart"]
        if chart.get("error") or not chart.get("result"):
            raise BadResponse(f"Yahoo: {(chart.get('error') or {}).get('description', 'no data')}")
        return chart["result"][0]

    async def candles(self, symbol: str, interval: str, start: int, end: int) -> list[Candle]:
        if interval not in self.NAMES:
            raise BadResponse(f"Yahoo has no {interval} candles")
        start = max(start, int(now()) - self.RANGES[interval])
        r = await self._chart(symbol, {"period1": start, "period2": end, "interval": self.NAMES[interval],
                                       "includePrePost": "false"})
        q = r["indicators"]["quote"][0]
        offset = r["meta"].get("gmtoffset", 0)
        out = []
        for i, ts in enumerate(r.get("timestamp") or []):
            prices = [finite(q[k][i]) for k in ("open", "high", "low", "close")]
            if None in prices:
                continue
            closed = ts + INTERVAL_SECONDS[interval] <= now()
            if interval in ("1d", "1w"):
                ts = (ts + offset) // 86400 * 86400
                closed = _day_closed(ts) if interval == "1d" else ts + 5 * 86400 < now()
            out.append(Candle(ts=ts, open=prices[0], high=prices[1], low=prices[2], close=prices[3],
                              volume=q["volume"][i], closed=closed))
        return clean_candles(out)

    async def quote(self, symbol: str, kind: str = "stock") -> StockRow:
        r = await self._chart(symbol, {"range": "1d", "interval": "5m", "includePrePost": "false"})
        m = r["meta"]
        price, prev = finite(m.get("regularMarketPrice")), finite(m.get("chartPreviousClose") or m.get("previousClose"))
        if not price:
            raise BadResponse("Yahoo: no price")
        closes = [c for c in (r["indicators"]["quote"][0].get("close") or []) if c]
        prev = prev if closes else None  # before the first bar of a session, "previous close" already is the price itself
        return StockRow(symbol=symbol, name=m.get("shortName") or m.get("longName") or symbol, kind=kind, price=price,
                        change=price - prev if prev else None, change_pct=(price / prev - 1) * 100 if prev else None,
                        volume=m.get("regularMarketVolume"), previous_close=prev, as_of=finite(m.get("regularMarketTime")),
                        sparkline=closes)

    async def spark(self, symbols: list[str]) -> dict[str, dict[str, Any]]:
        """Compact quotes for up to 20 symbols per call. The price is the official one, not the last small bar."""
        out: dict[str, dict[str, Any]] = {}
        for i in range(0, len(symbols), 20):
            data = await self.client.get_json("/v7/finance/spark", {
                "symbols": ",".join(s.replace(".", "-") for s in symbols[i:i + 20]), "range": "1d", "interval": "15m"})
            for item in data["spark"]["result"]:
                r = (item.get("response") or [{}])[0]
                m = r.get("meta") or {}
                price, prev = finite(m.get("regularMarketPrice")), finite(m.get("chartPreviousClose") or m.get("previousClose"))
                if price:
                    closes = [c for c in ((r.get("indicators") or {}).get("quote") or [{}])[0].get("close") or [] if finite(c)]
                    prev = prev if closes else None  # see quote()
                    out[item["symbol"].replace("-", ".")] = {
                        "price": price, "previous_close": prev, "sparkline": closes,
                        "change_pct": (price / prev - 1) * 100 if prev else None, "volume": finite(m.get("regularMarketVolume")),
                        "as_of": finite(m.get("regularMarketTime"))}
        return out

    async def search(self, query: str) -> list[dict[str, Any]]:
        """US stocks and ETFs by name or ticker. Listings abroad, options and futures are left out."""
        data = await self.client.get_json("/v1/finance/search", {"q": query, "quotesCount": 10, "newsCount": 0})
        kinds, out = {"EQUITY": "stock", "ETF": "etf"}, []
        for r in data["quotes"]:
            symbol = r.get("symbol", "").replace("-", ".")
            if r.get("quoteType") in kinds and r.get("exchange") in US_EXCHANGES and re.fullmatch(r"[A-Z][A-Z0-9.]{0,9}", symbol):
                kind = kinds[r["quoteType"]]
                out.append({"id": f"{kind}:{symbol}", "symbol": symbol, "name": (r.get("longname") or r.get("shortname") or symbol)[:80], "kind": kind, "image": None})
        return out


class Stooq:
    INDEX = {"^GSPC": "^spx", "^IXIC": "^ndq", "^DJI": "^dji"}

    def __init__(self, client: ProviderClient):
        self.client = client

    async def candles(self, symbol: str, interval: str, start: int, end: int, kind: str = "stock") -> list[Candle]:
        if interval != "1d":
            raise BadResponse("Stooq is used for daily history only")
        s = self.INDEX.get(symbol) if kind == "index" else f"{symbol.lower().replace('.', '-')}.us"
        if not s:
            raise BadResponse(f"Stooq has no {symbol}")
        text = await self.client.get_text("/q/d/l/", {
            "s": s, "i": "d", "d1": datetime.fromtimestamp(start, UTC).strftime("%Y%m%d"),
            "d2": datetime.fromtimestamp(end, UTC).strftime("%Y%m%d")})
        if not text.startswith("Date,"):
            raise BadResponse("Stooq: key missing, expired or daily limit reached")
        out = []
        for r in csv.DictReader(io.StringIO(text)):
            values = [finite(r.get(k)) for k in ("Open", "High", "Low", "Close")]
            if None not in values:
                ts = day_ts(r["Date"])
                out.append(Candle(ts=ts, open=values[0], high=values[1], low=values[2], close=values[3],
                                  volume=r.get("Volume"), closed=_day_closed(ts)))
        return clean_candles(out)


class AlphaVantage:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def candles(self, symbol: str, interval: str, start: int, end: int, kind: str = "stock") -> list[Candle]:
        if interval != "1d" or kind == "index":
            raise BadResponse("Alpha Vantage is used for daily stock history only")
        data = await self.client.get_json("/query", {"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": "compact"})
        series = data.get("Time Series (Daily)")
        if not series:
            raise BadResponse("Alpha Vantage: daily limit reached or unknown symbol")
        out = []
        for date, r in series.items():
            ts = day_ts(date)
            if start <= ts <= end:
                out.append(Candle(ts=ts, open=float(r["1. open"]), high=float(r["2. high"]), low=float(r["3. low"]),
                                  close=float(r["4. close"]), volume=r["5. volume"], closed=_day_closed(ts)))
        return clean_candles(out)
