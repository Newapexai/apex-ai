"""Crypto market providers. Each class only calls and parses; fallback and caching live in MarketService."""

import re
from typing import Any

from ..clock import now
from ..models import INTERVAL_SECONDS, Candle, CoinRow, GlobalStats, clean_candles, finite
from ..net.client import BadResponse, ProviderClient


def _price(value: Any) -> float | None:
    number = finite(value)
    return number if number and number > 0 else None


def _is_open(ts: int, interval: str) -> bool:
    return ts + INTERVAL_SECONDS[interval] > now()


class CoinGecko:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def markets(self, page: int = 1, per_page: int = 250, category: str | None = None,
                      ids: list[str] | None = None) -> list[CoinRow]:
        params: dict[str, Any] = {"vs_currency": "usd", "order": "market_cap_desc", "per_page": per_page, "page": page,
                                  "sparkline": "true", "price_change_percentage": "1h,24h,7d,30d"}
        if category:
            params["category"] = category
        if ids:
            params["ids"] = ",".join(ids)
        rows = []
        for r in await self.client.get_json("/coins/markets", params):
            price = _price(r.get("current_price"))
            if not price:
                continue
            spark = [p for p in ((r.get("sparkline_in_7d") or {}).get("price") or []) if finite(p)]
            rows.append(CoinRow(
                id=r["id"], symbol=r["symbol"].upper(), name=r["name"], image=r.get("image"), price=price,
                rank=r.get("market_cap_rank"), market_cap=r.get("market_cap") or None,
                fdv=r.get("fully_diluted_valuation"), volume_24h=r.get("total_volume"),
                change_1h=r.get("price_change_percentage_1h_in_currency"),
                change_24h=r.get("price_change_percentage_24h"),
                change_7d=r.get("price_change_percentage_7d_in_currency"),
                change_30d=r.get("price_change_percentage_30d_in_currency"),
                high_24h=r.get("high_24h"), low_24h=r.get("low_24h"), ath=r.get("ath"),
                ath_change=r.get("ath_change_percentage"), circulating=r.get("circulating_supply"),
                total_supply=r.get("total_supply"), max_supply=r.get("max_supply"),
                sparkline=spark[:: max(1, len(spark) // 42)]))
        return rows

    async def global_stats(self) -> GlobalStats:
        d = (await self.client.get_json("/global"))["data"]
        share = d.get("market_cap_percentage") or {}
        return GlobalStats(
            market_cap=(d.get("total_market_cap") or {}).get("usd"), volume_24h=(d.get("total_volume") or {}).get("usd"),
            market_cap_change_24h=d.get("market_cap_change_percentage_24h_usd"), btc_dominance=share.get("btc"),
            eth_dominance=share.get("eth"), active_coins=d.get("active_cryptocurrencies"))

    async def trending(self) -> list[dict[str, Any]]:
        out = []
        for entry in (await self.client.get_json("/search/trending"))["coins"]:
            item = entry["item"]
            data = item.get("data") or {}
            out.append({"id": f"crypto:{item['id']}", "symbol": item["symbol"].upper(), "name": item["name"],
                        "image": item.get("small"), "rank": item.get("market_cap_rank"), "price": _price(data.get("price")),
                        "change_24h": finite((data.get("price_change_percentage_24h") or {}).get("usd"))})
        return out

    async def search(self, query: str) -> list[dict[str, Any]]:
        found = (await self.client.get_json("/search", {"query": query}))["coins"]
        return [{"id": f"crypto:{c['id']}", "symbol": c["symbol"].upper(), "name": c["name"], "kind": "crypto",
                 "image": c.get("thumb"), "rank": c.get("market_cap_rank")} for c in found[:15]]

    async def detail(self, coin_id: str) -> dict[str, Any]:
        d = await self.client.get_json(f"/coins/{coin_id}", {
            "localization": "false", "tickers": "true", "community_data": "false", "developer_data": "false"})
        links = d.get("links") or {}
        exchanges: dict[str, dict[str, Any]] = {}
        for t in d.get("tickers") or []:
            if t.get("is_anomaly") or t.get("is_stale"):
                continue
            name = t["market"]["name"]
            row = exchanges.setdefault(name, {"name": name, "pairs": [], "volume": 0.0, "trust": t.get("trust_score")})
            row["pairs"].append(f"{t.get('base', '')[:12]}/{t.get('target', '')[:12]}")
            row["volume"] += finite((t.get("converted_volume") or {}).get("usd")) or 0.0
        text = re.sub(r"<[^>]+>", "", (d.get("description") or {}).get("en") or "").strip()
        return {
            "description": text[:900], "genesis_date": d.get("genesis_date"), "categories": (d.get("categories") or [])[:6],
            "homepage": next((u for u in links.get("homepage") or [] if u.startswith("https://")), None),
            "platforms": {k: v for k, v in (d.get("platforms") or {}).items() if k and v},
            "exchanges": sorted(exchanges.values(), key=lambda e: -e["volume"])[:10]}

    async def candles(self, coin_id: str, interval: str) -> list[Candle]:
        """Keyless OHLC has fixed granularity: 30 minutes for one day, 4 hours up to 30 days. No volume."""
        if interval != "4h":
            raise BadResponse(f"CoinGecko has no free {interval} candles")
        data = await self.client.get_json(f"/coins/{coin_id}/ohlc", {"vs_currency": "usd", "days": 30})
        # CoinGecko stamps the close of each candle; this app stamps the open.
        return clean_candles([Candle(ts=int(r[0] // 1000) - 14400, open=r[1], high=r[2], low=r[3], close=r[4],
                                     closed=r[0] / 1000 <= now()) for r in data])


class CoinPaprika:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def markets(self) -> list[dict[str, Any]]:
        """Rows keep CoinPaprika's own id; MarketService maps it to a CoinGecko id by symbol and rank."""
        rows = []
        for r in await self.client.get_json("/tickers", {"quotes": "USD", "limit": 500}):
            q = (r.get("quotes") or {}).get("USD") or {}
            price = _price(q.get("price"))
            if price and r.get("rank"):
                rows.append({"paprika_id": r["id"], "row": CoinRow(
                    id=r["id"], symbol=r["symbol"].upper(), name=r["name"], price=price, rank=r["rank"],
                    market_cap=q.get("market_cap") or None, volume_24h=q.get("volume_24h"),
                    change_1h=q.get("percent_change_1h"), change_24h=q.get("percent_change_24h"),
                    change_7d=q.get("percent_change_7d"), change_30d=q.get("percent_change_30d"),
                    ath=q.get("ath_price"), ath_change=q.get("percent_from_price_ath"),
                    total_supply=r.get("total_supply") or None, max_supply=r.get("max_supply") or None).model_dump()})
        return rows

    async def global_stats(self) -> GlobalStats:
        d = await self.client.get_json("/global")
        return GlobalStats(market_cap=d.get("market_cap_usd"), volume_24h=d.get("volume_24h_usd"),
                           market_cap_change_24h=d.get("market_cap_change_24h"),
                           btc_dominance=d.get("bitcoin_dominance_percentage"), active_coins=d.get("cryptocurrencies_number"))


class CoinCap:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def markets(self) -> list[CoinRow]:
        rows = []
        for r in (await self.client.get_json("/assets", {"limit": 200}))["data"]:
            price = _price(r.get("priceUsd"))
            if price:
                rows.append(CoinRow(id=r["id"], symbol=r["symbol"].upper(), name=r["name"], price=price, rank=int(r["rank"]),
                                    market_cap=r.get("marketCapUsd"), volume_24h=r.get("volumeUsd24Hr"),
                                    change_24h=r.get("changePercent24Hr"), circulating=r.get("supply"),
                                    max_supply=r.get("maxSupply")))
        return rows


class Binance:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def tickers(self) -> dict[str, dict[str, float | None]]:
        """24h statistics for every USDT pair, by base symbol."""
        out = {}
        for r in await self.client.get_json("/api/v3/ticker/24hr", {"type": "FULL"}):
            symbol, price = r["symbol"], _price(r.get("lastPrice"))
            # A delisted pair stays in the list with its last price frozen.
            current = (finite(r.get("closeTime")) or 0) / 1000 > now() - 3600
            if symbol.endswith("USDT") and price and current and finite(r.get("quoteVolume")):
                out[symbol[:-4]] = {"price": price, "change_24h": finite(r.get("priceChangePercent")),
                                    "volume_24h": finite(r.get("quoteVolume")), "high_24h": finite(r.get("highPrice")),
                                    "low_24h": finite(r.get("lowPrice")), "ts": (finite(r.get("closeTime")) or 0) / 1000}
        return out

    async def candles(self, symbol: str, interval: str, start: int, end: int) -> list[Candle]:
        out: list[Candle] = []
        cursor = start * 1000
        while cursor < end * 1000 and len(out) < 20000:
            rows = await self.client.get_json("/api/v3/klines", {
                "symbol": f"{symbol}USDT", "interval": interval, "startTime": cursor, "endTime": end * 1000, "limit": 1000})
            out += [Candle(ts=r[0] // 1000, open=float(r[1]), high=float(r[2]), low=float(r[3]), close=float(r[4]),
                           volume=r[7], closed=r[6] / 1000 < now()) for r in rows]
            if len(rows) < 1000:
                break
            cursor = rows[-1][6] + 1
        return clean_candles(out)


class Coinbase:
    GRANULARITY = {"5m": 300, "15m": 900, "1h": 3600, "1d": 86400}

    def __init__(self, client: ProviderClient):
        self.client = client

    async def candles(self, symbol: str, interval: str, start: int, end: int) -> list[Candle]:
        step = self.GRANULARITY.get(interval)
        if not step:
            raise BadResponse(f"Coinbase has no {interval} candles")
        out: list[Candle] = []
        cursor = max(start, end - step * 300 * 12)
        while cursor < end:
            stop = min(end, cursor + step * 299)
            rows = await self.client.get_json(f"/products/{symbol}-USD/candles",
                                              {"granularity": step, "start": cursor, "end": stop})
            # [time, low, high, open, close, base volume], newest first
            out += [Candle(ts=r[0], low=r[1], high=r[2], open=r[3], close=r[4], volume=r[5] * r[4],
                           closed=not _is_open(r[0], interval)) for r in rows]
            cursor = stop + step
        return clean_candles(out)


class Kraken:
    MINUTES = {"5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440, "1w": 10080}

    def __init__(self, client: ProviderClient):
        self.client = client

    async def candles(self, symbol: str, interval: str, start: int, end: int) -> list[Candle]:
        """Kraken always returns the latest 720 candles at most, whatever the start."""
        base = {"BTC": "XBT", "DOGE": "XDG"}.get(symbol, symbol)
        data = await self.client.get_json("/0/public/OHLC", {
            "pair": f"{base}USD", "interval": self.MINUTES[interval], "since": start})
        if data.get("error"):
            raise BadResponse(f"Kraken: {data['error'][0]}")
        rows = next(v for k, v in data["result"].items() if k != "last")
        return clean_candles([
            Candle(ts=int(r[0]), open=float(r[1]), high=float(r[2]), low=float(r[3]), close=float(r[4]),
                   volume=float(r[6]) * float(r[5]), closed=not _is_open(int(r[0]), interval))
            for r in rows if start <= int(r[0]) <= end])


class FearGreed:
    def __init__(self, client: ProviderClient):
        self.client = client

    async def index(self) -> dict[str, Any]:
        rows = (await self.client.get_json("/fng/", {"limit": 30}))["data"]
        points = [{"ts": int(r["timestamp"]), "value": int(r["value"]), "label": r["value_classification"]} for r in rows]
        if not all(0 <= p["value"] <= 100 for p in points):
            raise ValueError("index out of range")
        return {"value": points[0]["value"], "label": points[0]["label"], "ts": points[0]["ts"], "history": points[::-1]}


__all__ = ["Binance", "CoinCap", "CoinGecko", "CoinPaprika", "Coinbase", "FearGreed", "Kraken"]
