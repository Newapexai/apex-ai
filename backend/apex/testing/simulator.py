"""Synthetic upstream providers for tests and offline development. NEVER real market data.

Answers in each provider's own response format through an httpx transport, so the real parsing, fallback and
caching code runs unchanged. Prices are a deterministic, continuous function of asset and time, which keeps
tables, quotes and candles consistent with each other. Reachable only when APEX_DATA_MODE=simulated.
"""

import hashlib
import json
import math
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any
from urllib.parse import unquote

import httpx

from ..clock import iso, now
from ..market import universe
from ..market.hours import close_time, market_status
from ..providers.dex import DS_TO_GT

STEPS = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}


def _hash(*parts: Any) -> float:
    """Stable pseudo-random number in [0, 1)."""
    digest = hashlib.blake2b("|".join(map(str, parts)).encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") / 2**64


@lru_cache(maxsize=200_000)
def _knot(key: str, octave: int, index: int) -> float:
    return _hash(key, octave, index) * 2 - 1


def _noise(key: str, t: float) -> float:
    """Smooth multi-scale noise, a rough stand-in for a price path."""
    total = 0.0
    for octave, (period, size) in enumerate(((86400 * 220, .55), (86400 * 60, .30), (86400 * 17, .16), (86400 * 5, .085),
                                             (86400 * 1.3, .042), (3600 * 8, .02), (3600 * 2, .010), (1500, .005), (300, .0024))):
        x = t / period
        i = math.floor(x)
        f = x - i
        f = f * f * (3 - 2 * f)
        total += size * (_knot(key, octave, i) * (1 - f) + _knot(key, octave, i + 1) * f)
    return total


def price(key: str, t: float, base: float, vol: float = 1.0) -> float:
    market = _noise("market", t) * 0.45
    drift = 0.0000000045 * (t - 1_760_000_000)
    return base * math.exp(vol * (_noise(key, t) + market) + drift)


def volume(key: str, t: float, base: float, step: float) -> float:
    day = t // 86400
    level = 0.55 + 0.9 * _hash(key, "v", day)
    if _hash(key, "spike", day) > 0.94:
        level *= 3.2
    move = abs(price(key, t + step, 1) / price(key, t, 1) - 1) * 12
    return base * level * (0.8 + min(move, 1.5)) * step / 86400 * (0.85 + 0.3 * _hash(key, "w", t // step))


BASES = {"BTC": 91000, "ETH": 3150, "SOL": 142, "XRP": 2.1, "BNB": 880, "ADA": .42, "DOGE": .145, "TRX": .28, "AVAX": 13.5,
         "LINK": 13.2, "DOT": 2.1, "LTC": 82, "BCH": 560, "XLM": .24, "SUI": 1.6, "HBAR": .13, "SHIB": 8.4e-6, "PEPE": 4.6e-6,
         "BONK": 9.5e-6, "WIF": .38, "FLOKI": 4.4e-5, "USDT": 1, "USDC": 1, "DAI": 1, "MOG": 2.9e-7, "BOME": 6.8e-4,
         "AAPL": 262, "MSFT": 488, "NVDA": 184, "GOOGL": 312, "AMZN": 231, "META": 655, "TSLA": 448, "SPY": 684, "QQQ": 618,
         "DIA": 482, "^GSPC": 6850, "^IXIC": 23400, "^DJI": 48200, "^RUT": 2510, "^VIX": 16.5}


def base_of(symbol: str) -> float:
    return BASES.get(symbol) or 10 ** (0.2 + 2.1 * _hash(symbol, "base"))


def spec(symbol: str) -> tuple[float, float]:
    """(base price, volatility multiplier)"""
    if symbol in ("USDT", "USDC", "DAI"):
        return 1.0, 0.0015
    if symbol in universe.SYMBOL_TO_COIN:
        meme = universe.SYMBOL_TO_COIN[symbol] in universe.MEMES
        return base_of(symbol), 1.5 if meme else 0.75 if symbol == "BTC" else 1.0
    return base_of(symbol), 1.2 if symbol == "^VIX" else 0.35 if symbol.startswith("^") or symbol in universe.ETFS else 0.55


def last_trade(t: float) -> float:
    """Stocks stop moving when the exchange is closed."""
    if market_status(t)["open"]:
        return t
    day = datetime.fromtimestamp(t, UTC)
    for back in range(0, 8):
        ts = day.timestamp() - back * 86400
        close = close_time(datetime.fromtimestamp(ts, UTC).date())
        if close:
            stamp = datetime.fromtimestamp(ts, UTC).replace(hour=close.hour + 5, minute=0, second=0, microsecond=0).timestamp()
            if stamp <= t:
                return stamp
    return t


def spot(symbol: str, t: float) -> float:
    base, vol = spec(symbol)
    if symbol in universe.SYMBOL_TO_COIN or symbol.startswith("SIM"):
        return price(symbol, t, base, vol)
    return price(symbol, last_trade(t), base, vol)


def bar(symbol: str, ts: float, step: int, vol_usd: float, end: float) -> list[float]:
    base, vol = spec(symbol)
    stop = min(ts + step, end)
    points = [price(symbol, ts + (stop - ts) * i / 8, base, vol) for i in range(9)]
    return [ts, points[0], max(points), min(points), points[-1], volume(symbol, ts, vol_usd, step)]


def coin_volume(symbol: str) -> float:
    rank = list(universe.SYMBOL_TO_COIN).index(symbol) + 1 if symbol in universe.SYMBOL_TO_COIN else 90
    return 3.2e10 / rank**1.25


class Simulator:
    """Routes requests by host. `faults` maps a host to 'down', 'limited', 'garbage' or 'changed'."""

    def __init__(self, clock: Callable[[], float] = now):
        self.clock = clock
        self.faults: dict[str, str] = {}
        self.calls: dict[str, int] = {}
        self.ollama = False  # a scripted stand-in for the local model
        self.real_ai: httpx.AsyncBaseTransport | None = None  # the app sets this, tests do not
        self.routes: dict[str, Callable[[httpx.Request, str, dict[str, str]], Any]] = {
            "data-api.binance.vision": self.binance, "api.exchange.coinbase.com": self.coinbase, "api.kraken.com": self.kraken,
            "api.coingecko.com": self.coingecko, "api.coinpaprika.com": self.coinpaprika, "rest.coincap.io": self.coincap,
            "api.dexscreener.com": self.dexscreener, "api.geckoterminal.com": self.geckoterminal,
            "query1.finance.yahoo.com": self.yahoo, "stooq.com": self.stooq,
            "www.alphavantage.co": self.alphavantage, "api.alternative.me": self.feargreed,
            "api.gdeltproject.org": self.gdelt, "127.0.0.1": self.local_ai, "localhost": self.local_ai,
        }

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    async def handle(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if self.real_ai and host in ("127.0.0.1", "localhost") and not self.ollama:
            return await self.real_ai.handle_async_request(request)  # only the markets are synthetic
        self.calls[host] = self.calls.get(host, 0) + 1
        fault = self.faults.get(host) or self.faults.get("*")
        if fault == "down":
            raise httpx.ConnectError("simulated outage", request=request)
        if fault == "limited":
            return httpx.Response(429, headers={"retry-after": "30"}, text="Too Many Requests")
        if fault == "garbage":
            return httpx.Response(200, text="<html>maintenance</html>")
        if fault == "changed":
            return httpx.Response(200, json={"unexpected": True})
        route = self.routes.get(host, self.rss)
        result = route(request, unquote(request.url.path), dict(request.url.params))
        if isinstance(result, httpx.Response):
            return result
        if result is None:
            return httpx.Response(404, json={"error": "not found"})
        return httpx.Response(200, text=result) if isinstance(result, str) else httpx.Response(200, json=result)

    # --- crypto -----------------------------------------------------------------------------------------
    def _change(self, symbol: str, seconds: float) -> float:
        t = self.clock()
        return (spot(symbol, t) / spot(symbol, t - seconds) - 1) * 100

    def binance(self, _req, path, q):
        t = self.clock()
        if path.endswith("/ticker/24hr"):
            rows = []
            for symbol in universe.SYMBOL_TO_COIN:
                if symbol in universe.STABLECOINS or symbol in ("HYPE", "BRETT", "POPCAT", "MOG", "FARTCOIN"):
                    continue
                p = spot(symbol, t)
                day = [spot(symbol, t - 86400 * i / 24) for i in range(25)]
                rows.append({"symbol": symbol + "USDT", "lastPrice": f"{p:.10f}", "priceChangePercent": f"{self._change(symbol, 86400):.3f}",
                             "quoteVolume": f"{volume(symbol, t - 86400, coin_volume(symbol), 86400):.2f}",
                             "highPrice": f"{max(day):.10f}", "lowPrice": f"{min(day):.10f}", "closeTime": int(t * 1000)})
            return rows
        symbol, step = q["symbol"].removesuffix("USDT"), STEPS[q["interval"]]
        if symbol not in universe.SYMBOL_TO_COIN:
            return httpx.Response(400, json={"code": -1121, "msg": "Invalid symbol."})
        start, end = int(q["startTime"]) / 1000, min(int(q["endTime"]) / 1000, t)
        ts, rows = math.ceil(start / step) * step, []
        while ts < end and len(rows) < int(q.get("limit", 500)):
            b = bar(symbol, ts, step, coin_volume(symbol), t)
            rows.append([int(ts * 1000), *(f"{x:.12f}" for x in b[1:5]), f"{b[5] / b[4]:.4f}", int((ts + step) * 1000 - 1),
                         f"{b[5]:.2f}", 1000, "0", "0", "0"])
            ts += step
        return rows

    def coinbase(self, _req, path, q):
        symbol, step, t = path.split("/")[2].split("-")[0], int(q["granularity"]), self.clock()
        ts, rows = math.ceil(int(q["start"]) / step) * step, []
        while ts <= min(int(q["end"]), t) and len(rows) < 300:
            b = bar(symbol, ts, step, coin_volume(symbol), t)
            rows.append([int(ts), b[3], b[2], b[1], b[4], b[5] / b[4]])
            ts += step
        return rows[::-1]

    def kraken(self, _req, _path, q):
        symbol = {"XBT": "BTC", "XDG": "DOGE"}.get(q["pair"][:-3], q["pair"][:-3])
        step, t = int(q["interval"]) * 60, self.clock()
        first = t // step * step - 719 * step
        rows = [bar(symbol, first + i * step, step, coin_volume(symbol), t) for i in range(720)]
        return {"error": [], "result": {q["pair"]: [[int(b[0]), *(str(x) for x in b[1:5]), str(b[4]), str(b[5] / b[4]), 10]
                                                    for b in rows if b[0] >= int(q["since"])], "last": int(t)}}

    def _coin(self, coin: str) -> dict[str, Any]:
        symbol, name = universe.CRYPTO[coin]
        t, rank = self.clock(), list(universe.CRYPTO).index(coin) + 1
        p = spot(symbol, t)
        cap = 1.8e12 / rank**1.55
        week = [spot(symbol, t - 3600 * i) for i in range(167, -1, -1)]
        return {"id": coin, "symbol": symbol.lower(), "name": name, "image": None, "current_price": p, "market_cap": cap,
                "market_cap_rank": rank, "fully_diluted_valuation": cap * 1.15, "total_volume": volume(symbol, t, coin_volume(symbol), 86400),
                "high_24h": max(week[-24:]), "low_24h": min(week[-24:]), "price_change_percentage_24h": self._change(symbol, 86400),
                "price_change_percentage_1h_in_currency": self._change(symbol, 3600),
                "price_change_percentage_7d_in_currency": self._change(symbol, 7 * 86400),
                "price_change_percentage_30d_in_currency": self._change(symbol, 30 * 86400),
                "ath": p * 1.7, "ath_change_percentage": -41.2, "circulating_supply": cap / p, "total_supply": cap / p * 1.15,
                "max_supply": None if rank % 3 else cap / p * 1.3, "sparkline_in_7d": {"price": week}}

    def coingecko(self, _req, path, q):
        path = path.removeprefix("/api/v3")
        if path == "/coins/markets":
            coins = [c for c in q["ids"].split(",") if c in universe.CRYPTO] if "ids" in q else list(universe.CRYPTO)
            return [self._coin(c) for c in coins]
        if path == "/global":
            return {"data": {"active_cryptocurrencies": 17000, "total_market_cap": {"usd": 3.1e12}, "total_volume": {"usd": 1.2e11},
                             "market_cap_percentage": {"btc": 58.1, "eth": 12.2}, "market_cap_change_percentage_24h_usd": self._change("BTC", 86400)}}
        if path == "/search/trending":
            picks = sorted(universe.CRYPTO, key=lambda c: _hash(c, self.clock() // 86400))[:10]
            return {"coins": [{"item": {"id": c, "symbol": universe.CRYPTO[c][0], "name": universe.CRYPTO[c][1], "small": None,
                                        "market_cap_rank": list(universe.CRYPTO).index(c) + 1,
                                        "data": {"price": spot(universe.CRYPTO[c][0], self.clock()),
                                                 "price_change_percentage_24h": {"usd": self._change(universe.CRYPTO[c][0], 86400)}}}}
                              for c in picks]}
        if path == "/search":
            return {"coins": []}
        coin = path.split("/")[2]
        if coin not in universe.CRYPTO:
            return None
        symbol, name = universe.CRYPTO[coin]
        if path.endswith("/ohlc"):
            t = self.clock()
            first = t // 14400 * 14400 - 179 * 14400
            return [[int((first + i * 14400 + 14400) * 1000), *bar(symbol, first + i * 14400, 14400, 1, t)[1:5]] for i in range(180)]
        return {"id": coin, "description": {"en": f"Synthetic description of {name} for testing."}, "genesis_date": None,
                "categories": ["Simulated"], "links": {"homepage": ["https://example.com"]}, "platforms": {},
                "tickers": [{"base": symbol, "target": "USDT", "market": {"name": f"Test Exchange {x}"}, "trust_score": "green",
                             "converted_volume": {"usd": coin_volume(symbol) * s}} for x, s in (("A", .3), ("B", .12), ("C", .05))]}

    def coinpaprika(self, _req, path, _q):
        if path.endswith("/global"):
            return {"market_cap_usd": 3.1e12, "volume_24h_usd": 1.2e11, "bitcoin_dominance_percentage": 58.1,
                    "cryptocurrencies_number": 17000, "market_cap_change_24h": round(self._change("BTC", 86400), 2)}
        rows = []
        for coin, (symbol, name) in universe.CRYPTO.items():
            c = self._coin(coin)
            rows.append({"id": f"{symbol.lower()}-{name.lower().replace(' ', '-')}", "name": name, "symbol": symbol, "rank": c["market_cap_rank"],
                         "total_supply": c["total_supply"], "max_supply": 0, "quotes": {"USD": {
                             "price": c["current_price"], "volume_24h": c["total_volume"], "market_cap": c["market_cap"],
                             "percent_change_1h": c["price_change_percentage_1h_in_currency"],
                             "percent_change_24h": c["price_change_percentage_24h"],
                             "percent_change_7d": c["price_change_percentage_7d_in_currency"],
                             "percent_change_30d": c["price_change_percentage_30d_in_currency"], "ath_price": c["ath"],
                             "percent_from_price_ath": -41.2}}})
        return rows

    def coincap(self, _req, _path, _q):
        return {"data": [{"id": c["id"], "rank": str(c["market_cap_rank"]), "symbol": c["symbol"].upper(), "name": c["name"],
                          "priceUsd": str(c["current_price"]), "marketCapUsd": str(c["market_cap"]), "volumeUsd24Hr": str(c["total_volume"]),
                          "changePercent24Hr": str(c["price_change_percentage_24h"]), "supply": str(c["circulating_supply"]), "maxSupply": None}
                         for c in map(self._coin, universe.CRYPTO)]}

    def feargreed(self, _req, _path, _q):
        day = int(self.clock() // 86400 * 86400)
        out = []
        for i in range(30):
            v = int(50 + 42 * _noise("fng", day - i * 86400) / 0.6)
            v = max(5, min(95, v))
            label = "Extreme Fear" if v < 25 else "Fear" if v < 46 else "Neutral" if v < 55 else "Greed" if v < 76 else "Extreme Greed"
            out.append({"value": str(v), "value_classification": label, "timestamp": str(day - i * 86400)})
        return {"name": "Fear and Greed Index", "data": out, "metadata": {"error": None}}

    # --- DEX --------------------------------------------------------------------------------------------
    TOKENS = [
        # symbol, network, base price, liquidity, daily volume, age in hours, profile
        ("SIMCAT", "solana", 3.1e-4, 820e3, 2.4e6, 24 * 40, "healthy"), ("SIMFROG", "solana", 1.2e-6, 1.4e6, 5.1e6, 24 * 120, "healthy"),
        ("SIMRUG", "solana", 8e-5, 14e3, 9e5, 5, "draining"), ("SIMTRAP", "bsc", 2.2e-3, 46e3, 3.4e5, 9, "honeypot"),
        ("SIMWASH", "base", 6e-4, 61e3, 7.9e6, 60, "wash"), ("SIMNEW", "solana", 4e-5, 33e3, 1.9e5, 1.5, "new"),
        ("SIMPUP", "base", 1.7e-2, 340e3, 8.8e5, 24 * 12, "healthy"), ("PEPE", "solana", 2.4e-7, 21e3, 1.1e5, 14, "copycat"),
        ("SIMMOON", "ethereum", 5e-7, 2.2e6, 3.1e6, 24 * 300, "healthy"), ("SIMPUMP", "solana", 9e-4, 95e3, 2.6e6, 20, "pump"),
        ("SIMWHALE", "base", .11, 240e3, 5.2e5, 24 * 25, "concentrated"), ("SIMGOAT", "solana", 2.7e-3, 510e3, 1.3e6, 24 * 60, "healthy"),
    ]

    def _token(self, row) -> dict[str, Any]:
        symbol, network, base, liq, vol, age, profile = row
        t = self.clock()
        key = f"SIM{symbol}{network}"
        wild = {"pump": 3.4, "new": 2.6, "draining": 2.4}.get(profile, 1.7)

        def p(at):
            return price(key, at, base, wild)
        if profile == "draining":
            liq *= 0.55 + 0.45 * (1 - (t % 7200) / 7200)
        buys, sells = {"honeypot": (412, 2), "wash": (9800, 9790), "pump": (5200, 1900)}.get(profile, (1400, 1250))
        address = hashlib.blake2b(key.encode(), digest_size=16).hexdigest()
        return dict(symbol=symbol, network=network, price=p(t), liq=liq, vol=vol * (0.7 + 0.6 * _hash(key, t // 3600)), created=t - age * 3600,
                    changes={k: (p(t) / p(t - s) - 1) * 100 for k, s in (("m5", 300), ("h1", 3600), ("h6", 21600), ("h24", 86400))},
                    buys=buys, sells=sells, address="Tk" + address, pair="Pr" + address, profile=profile, key=key,
                    supply=1e9 * (0.4 + _hash(key, "supply")) * (1e-3 / base) ** .3)

    def _ds_pair(self, k) -> dict[str, Any]:
        cap = k["price"] * k["supply"]
        healthy = k["profile"] == "healthy"
        return {"chainId": k["network"], "dexId": "simswap", "url": f"https://dexscreener.com/{k['network']}/{k['pair']}", "pairAddress": k["pair"],
                "baseToken": {"address": k["address"], "name": f"{k['symbol'].title()} (synthetic)", "symbol": k["symbol"]},
                "quoteToken": {"address": "So1", "name": "Quote", "symbol": "USDC"}, "priceNative": str(k["price"]), "priceUsd": f"{k['price']:.14f}",
                "txns": {"h1": {"buys": k["buys"] // 20, "sells": k["sells"] // 20}, "h24": {"buys": k["buys"], "sells": k["sells"]}},
                "volume": {"h24": k["vol"], "h6": k["vol"] * .3, "h1": k["vol"] * .06, "m5": k["vol"] * .005}, "priceChange": k["changes"],
                "liquidity": {"usd": k["liq"], "base": 1, "quote": 1}, "fdv": cap, "marketCap": cap, "pairCreatedAt": int(k["created"] * 1000),
                "info": {"websites": [{"url": "https://example.com"}], "socials": [{"type": "twitter", "url": "https://example.com/x"}]} if healthy else None,
                "boosts": {"active": 100} if k["profile"] in ("pump", "draining") else None}

    def dexscreener(self, _req, path, q):
        tokens = [self._token(r) for r in self.TOKENS]
        if path.startswith("/token-"):
            picks = [k for k in tokens if k["profile"] in (("pump", "draining") if "boosts" in path else ("new", "healthy"))]
            return [{"chainId": k["network"], "tokenAddress": k["address"], "url": "https://dexscreener.com", "amount": 10} for k in picks]
        if path.startswith("/tokens/v1/"):
            _, _, _, network, addresses = path.split("/")
            return [self._ds_pair(k) for k in tokens if k["network"] == network and k["address"] in addresses.split(",")]
        if "/dex/pairs/" in path:
            return {"schemaVersion": "1.0.0", "pairs": [self._ds_pair(k) for k in tokens if k["pair"] == path.split("/")[-1]] or None}
        text = q.get("q", "").lower()
        return {"schemaVersion": "1.0.0", "pairs": [self._ds_pair(k) for k in tokens if text in k["symbol"].lower()]}

    def geckoterminal(self, _req, path, q):
        path = path.removeprefix("/api/v2")
        tokens = [self._token(r) for r in self.TOKENS]
        if path.endswith("/info"):
            k = next((k for k in tokens if k["address"] == path.split("/")[-2]), None)
            if not k:
                return None
            top = 71.4 if k["profile"] == "concentrated" else 18.0 + 10 * _hash(k["key"], "top")
            known = k["profile"] != "new"
            return {"data": {"id": "x", "attributes": {"address": k["address"], "holders": {
                "count": int(900 + 9000 * _hash(k["key"], "h")), "distribution_percentage": {"top_10": f"{top:.2f}"},
                "last_updated": iso(self.clock() - 3600)} if known else None}}}
        if "/ohlcv/" in path:
            k = next((k for k in tokens if k["pair"] == path.split("/")[4]), None)
            if not k:
                return None
            step = {"minute": 60, "hour": 3600, "day": 86400}[path.split("/")[-1]] * int(q["aggregate"])
            t = self.clock()
            first = max(t - 499 * step, k["created"]) // step * step
            wild = {"pump": 3.4, "new": 2.6, "draining": 2.4}.get(k["profile"], 1.7)
            base = next(r[2] for r in self.TOKENS if r[0] == k["symbol"] and r[1] == k["network"])
            rows, ts = [], first
            while ts < t:
                pts = [price(k["key"], ts + min(step, t - ts) * i / 6, base, wild) for i in range(7)]
                rows.append([int(ts), pts[0], max(pts), min(pts), pts[-1], volume(k["key"], ts, k["vol"], step)])
                ts += step
            return {"data": {"attributes": {"ohlcv_list": rows[::-1]}}}
        picks = [k for k in tokens if (k["profile"] in ("new", "honeypot", "copycat", "draining")) == path.endswith("new_pools")]
        data, included = [], []
        for k in picks:
            net = DS_TO_GT[k["network"]]
            included.append({"id": f"{net}_{k['address']}", "type": "token", "attributes": {
                "address": k["address"], "name": f"{k['symbol'].title()} (synthetic)", "symbol": k["symbol"], "image_url": "missing.png"}})
            data.append({"id": f"{net}_{k['pair']}", "type": "pool", "attributes": {
                "address": k["pair"], "name": f"{k['symbol']} / USDC", "base_token_price_usd": f"{k['price']:.14f}", "reserve_in_usd": str(k["liq"]),
                "fdv_usd": str(k["price"] * k["supply"]), "market_cap_usd": None, "pool_created_at": iso(k["created"]),
                "price_change_percentage": {a: f"{b:.2f}" for a, b in k["changes"].items()},
                "volume_usd": {"m5": str(k["vol"] * .005), "h1": str(k["vol"] * .06), "h6": str(k["vol"] * .3), "h24": str(k["vol"])},
                "transactions": {"h1": {"buys": k["buys"] // 20, "sells": k["sells"] // 20}, "h24": {"buys": k["buys"], "sells": k["sells"]}}},
                "relationships": {"base_token": {"data": {"id": f"{net}_{k['address']}"}}, "quote_token": {"data": {"id": f"{net}_quote"}},
                                  "dex": {"data": {"id": "simswap"}}}})
        return {"data": data, "included": included}

    # --- stocks -----------------------------------------------------------------------------------------
    def _stock_volume(self, symbol: str) -> float:
        return 3e6 + 9e7 * _hash(symbol, "vol") ** 3

    def _days(self, start: float, end: float) -> list[float]:
        day = start // 86400 * 86400
        out = []
        while day <= end:
            close = close_time(datetime.fromtimestamp(day, UTC).date())
            if close and day + 14.5 * 3600 <= end:
                out.append(day)
            day += 86400
        return out

    def _daily(self, symbol: str, start: float, end: float) -> list[list[float]]:
        """Bars that use only trading hours, so nights and weekends create gaps like on a real exchange."""
        t = self.clock()
        rows = []
        for day in self._days(start, min(end, t)):
            open_at, stop = day + 14.5 * 3600, min(day + 21 * 3600, t)
            base, vol = spec(symbol)
            pts = [price(symbol, open_at + (stop - open_at) * i / 8, base, vol) for i in range(9)]
            rows.append([day, pts[0], max(pts), min(pts), pts[-1], int(volume(symbol, day, self._stock_volume(symbol), 86400))])
        return rows

    def _previous_close(self, symbol: str) -> float:
        rows = self._daily(symbol, last_trade(self.clock()) - 12 * 86400, last_trade(self.clock()) // 86400 * 86400 - 1)
        return rows[-1][4]

    @staticmethod
    def _listed(symbol: str) -> bool:
        return symbol == "ZSIM" or symbol in universe.STOCKS or symbol in universe.ETFS or symbol in universe.INDICES

    def yahoo(self, _req, path, q):
        t = self.clock()
        if path.endswith("/finance/search"):
            word = q["q"].lower()
            listed = [(s, n, "EQUITY") for s, (n, _) in universe.STOCKS.items()] + [(s, n, "ETF") for s, n in universe.ETFS.items()] + [("ZSIM", "Zsim Industries (synthetic)", "EQUITY")]
            hits = [{"symbol": s.replace(".", "-"), "longname": n, "quoteType": k, "exchange": "NMS"} for s, n, k in listed if word in s.lower() or word in n.lower()]
            return {"quotes": [*hits, {"symbol": "ZSIM.VI", "longname": "Zsim (Vienna)", "quoteType": "EQUITY", "exchange": "VIE"},
                               {"symbol": "ZSIM270219C00001000", "shortname": "ZSIM call", "quoteType": "OPTION", "exchange": "OPR"}]}
        if path.endswith("/spark"):
            out = []
            for s in q["symbols"].split(","):
                symbol, end = s.replace("-", "."), last_trade(t)
                stamps = [end // 86400 * 86400 + 14.5 * 3600 + i * 900 for i in range(27)]
                stamps = [x for x in stamps if x <= end]
                meta = {"symbol": s, "regularMarketPrice": spot(symbol, t), "regularMarketTime": int(end), "chartPreviousClose": self._previous_close(symbol),
                        "regularMarketVolume": int(volume(symbol, end, self._stock_volume(symbol), 86400))}
                out.append({"symbol": s, "response": [{"meta": meta, "timestamp": [int(x) for x in stamps],
                                                       "indicators": {"quote": [{"close": [spot(symbol, x) for x in stamps]}]}}]})
            return {"spark": {"result": out, "error": None}}
        symbol = path.split("/")[-1].replace("-", ".")
        if not self._listed(symbol):
            return httpx.Response(404, json={"chart": {"result": None, "error": {"code": "Not Found", "description": "No data found"}}})
        end = last_trade(t)
        name = (universe.STOCKS.get(symbol) or (universe.ETFS.get(symbol) or universe.INDICES.get(symbol) or "Zsim Industries (synthetic)",))[0]
        meta = {"symbol": symbol, "shortName": name, "regularMarketPrice": spot(symbol, t), "chartPreviousClose": self._previous_close(symbol),
                "regularMarketTime": int(end), "regularMarketVolume": int(volume(symbol, end, self._stock_volume(symbol), 86400)), "gmtoffset": -18000}
        if "range" in q:
            stamps = [end // 86400 * 86400 + 14.5 * 3600 + i * 300 for i in range(79)]
            rows = [[x, *([spot(symbol, x)] * 4), 1000] for x in stamps if x <= end]
        elif q["interval"] in ("1d", "1wk"):
            rows = [[r[0] + 14.5 * 3600, *r[1:]] for r in self._daily(symbol, int(q["period1"]), int(q["period2"]))]
        else:
            step = {"5m": 300, "15m": 900, "60m": 3600}[q["interval"]]
            rows = []
            for day in self._days(int(q["period1"]), min(int(q["period2"]), t)):
                x = day + 14.5 * 3600
                while x < min(day + 21 * 3600, t):
                    rows.append(bar(symbol, x, step, self._stock_volume(symbol), t))
                    x += step
        return {"chart": {"error": None, "result": [{"meta": meta, "timestamp": [int(r[0]) for r in rows], "indicators": {"quote": [
            {k: [r[i] for r in rows] for i, k in enumerate(("open", "high", "low", "close", "volume"), 1)}]}}]}}

    def stooq(self, _req, _path, q):
        if not q.get("apikey"):
            return "<html>Get your apikey</html>"
        symbol = q["s"].removesuffix(".us").upper().replace("-", ".")
        if not self._listed(symbol):
            return "No data"
        start, end = (datetime.strptime(q[k], "%Y%m%d").replace(tzinfo=UTC).timestamp() for k in ("d1", "d2"))
        lines = [f"{datetime.fromtimestamp(r[0], UTC):%Y-%m-%d},{r[1]:.4f},{r[2]:.4f},{r[3]:.4f},{r[4]:.4f},{r[5]}"
                 for r in self._daily(symbol, start, end + 86399)]
        return "\n".join(["Date,Open,High,Low,Close,Volume", *lines])

    def alphavantage(self, _req, _path, q):
        if not self._listed(q["symbol"]):
            return {"Error Message": "Invalid API call."}
        rows = self._daily(q["symbol"], self.clock() - 145 * 86400, self.clock())[-100:]
        names = ("1. open", "2. high", "3. low", "4. close", "5. volume")
        return {"Meta Data": {}, "Time Series (Daily)": {datetime.fromtimestamp(r[0], UTC).strftime("%Y-%m-%d"): {
            n: str(v) for n, v in zip(names, r[1:], strict=True)} for r in reversed(rows)}}

    # --- news -------------------------------------------------------------------------------------------
    HEADLINES = [
        ("Synthetic: Bitcoin holds its range as spot ETF flows turn positive", "Test story. Bitcoin traded in a narrow band while fund flows rose.", 0.6),
        ("Synthetic: Bitcoin holds range as spot ETF flows turn positive again", "Test story, duplicate of another outlet's report.", 0.9),
        ("Synthetic: Federal Reserve leaves interest rates unchanged", "Test story. Policymakers kept the target range and pointed to inflation data.", 3),
        ("Synthetic: Nvidia reports record data center revenue", "Test story. Quarterly earnings came in above guidance.", 5),
        ("Synthetic: Ethereum developers schedule the next network upgrade", "Test story. The upgrade targets cheaper rollup data.", 7),
        ("Synthetic: Lending protocol hacked, attacker drains $40 million", "Test story. The exploit used a price oracle on Solana.", 9),
        ("Synthetic: SEC opens comment period on token listing rules", "Test story. The proposal covers disclosure for exchanges.", 13),
        ("Synthetic: Apple to buy back $90 billion of shares", "Test story. The board also raised the dividend.", 18),
        ("Synthetic: Dogecoin jumps after payment pilot", "Test story. Trading volume rose sharply for the meme coin.", 21),
        ("Synthetic: US inflation slows for the third month", "Test story. CPI rose less than economists expected.", 26),
        ("Synthetic: Tesla recalls vehicles over software fault", "Test story. An over-the-air update will fix the issue.", 30),
        ("Synthetic: Chainlink partners with settlement network", "Test story. The LINK token rose on the partnership.", 34),
    ]

    def rss(self, request, _path, _q):
        host, t = request.url.host, self.clock()
        items = []
        for i, (title, text, age) in enumerate(self.HEADLINES):
            if _hash(host, i) < 0.62:
                when = datetime.fromtimestamp(t - age * 3600, UTC).strftime("%a, %d %b %Y %H:%M:%S +0000")
                items.append(f"<item><title>{title}</title><link>https://{host}/story-{i}?utm_source=rss</link>"
                             f"<description><![CDATA[<p>{text}</p>]]></description><pubDate>{when}</pubDate></item>")
        return f"<?xml version='1.0'?><rss version='2.0'><channel><title>{host}</title>{''.join(items)}</channel></rss>"

    def gdelt(self, _req, _path, _q):
        t = self.clock()
        return {"articles": [{"url": f"https://example.com/gdelt-{i}", "title": title, "domain": "example.com",
                              "seendate": datetime.fromtimestamp(t - age * 3600, UTC).strftime("%Y%m%dT%H%M%SZ"), "language": "English"}
                             for i, (title, _, age) in enumerate(self.HEADLINES[:6])]}

    # --- local AI ---------------------------------------------------------------------------------------
    def local_ai(self, request, path, _q):
        """A scripted stand-in for Ollama, off unless a test turns it on."""
        if not self.ollama:
            raise httpx.ConnectError("connection refused", request=request)
        if path == "/api/tags":
            return {"models": [{"name": "simulated-model:latest", "size": 2_500_000_000, "details": {"parameter_size": "4B"}}]}
        body = json.loads(request.content)
        if body.get("format"):
            text = json.dumps({"direction": "up", "expected_return_pct": 1.8, "confidence": 0.58, "rationale": "Scripted test forecast."})
        else:
            text = ("Scripted test reply. The trend and momentum readings [C1] fit the recent price move [F1]. "
                    "Watch the nearest support level, and treat 123456.78 as an invented number.")
        parts = [text[i:i + 12] for i in range(0, len(text), 12)] if body.get("stream", True) else [text]
        lines = [json.dumps({"model": body["model"], "message": {"role": "assistant", "content": p}, "done": False}) for p in parts]
        return "\n".join([*lines, json.dumps({"model": body["model"], "message": {"role": "assistant", "content": ""}, "done": True})])
