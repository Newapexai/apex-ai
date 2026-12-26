"""Builds every provider client in one place, so limits and keys are easy to review."""

from dataclasses import dataclass, replace

import httpx
from pydantic import SecretStr

from ..config import Settings
from ..db import Database
from ..net.client import ProviderClient, ProviderSpec
from . import crypto, dex, stocks


def _key(secret: SecretStr | None) -> str:
    return secret.get_secret_value() if secret else ""


def specs(s: Settings) -> dict[str, ProviderSpec]:
    gecko, cap, av, stooq = (_key(k) for k in (s.coingecko_key, s.coincap_key, s.alphavantage_key, s.stooq_key))
    out = [
        ProviderSpec("binance", "Binance", "https://data-api.binance.vision", 240, used_for="Crypto prices and candles"),
        ProviderSpec("coinbase", "Coinbase", "https://api.exchange.coinbase.com", 120, used_for="Crypto candles"),
        ProviderSpec("kraken", "Kraken", "https://api.kraken.com", 40, used_for="Crypto candles"),
        ProviderSpec("coingecko", "CoinGecko", "https://api.coingecko.com/api/v3", 25 if gecko else 4,
                     per_day=320 if gecko else None, headers={"x-cg-demo-api-key": gecko} if gecko else {},
                     has_key=bool(gecko), secrets=(gecko,) if gecko else (), used_for="Crypto market table, trending, coin details"),
        ProviderSpec("coinpaprika", "CoinPaprika", "https://api.coinpaprika.com/v1", 10, per_day=600,
                     used_for="Crypto market table"),
        ProviderSpec("coincap", "CoinCap", "https://rest.coincap.io/v3", 5, per_day=15, needs_key=True, has_key=bool(cap),
                     headers={"Authorization": f"Bearer {cap}"} if cap else {}, secrets=(cap,) if cap else (),
                     used_for="Crypto market table"),
        ProviderSpec("dexscreener", "DexScreener", "https://api.dexscreener.com", 50, used_for="DEX tokens"),
        ProviderSpec("geckoterminal", "GeckoTerminal", "https://api.geckoterminal.com/api/v2", 10,
                     used_for="DEX pools, holders, DEX candles"),
        ProviderSpec("yahoo", "Yahoo Finance", "https://query1.finance.yahoo.com", 30,
                     used_for="Stock and index prices and candles"),
        ProviderSpec("stooq", "Stooq", "https://stooq.com", 5, per_day=50, needs_key=True, has_key=bool(stooq),
                     params={"apikey": stooq} if stooq else {}, secrets=(stooq,) if stooq else (),
                     used_for="Daily stock history"),
        ProviderSpec("alphavantage", "Alpha Vantage", "https://www.alphavantage.co", 2, per_day=20, needs_key=True,
                     has_key=bool(av), params={"apikey": av} if av else {}, secrets=(av,) if av else (),
                     used_for="Daily stock history"),
        ProviderSpec("feargreed", "alternative.me", "https://api.alternative.me", 2, used_for="Crypto fear & greed index"),
        ProviderSpec("rss", "News feeds", "", 60, timeout=15, used_for="News"),
        ProviderSpec("gdelt", "GDELT", "https://api.gdeltproject.org", 6, burst=1, timeout=40, used_for="News search"),
    ]
    return {spec.name: spec for spec in out}


@dataclass
class Providers:
    clients: dict[str, ProviderClient]
    binance: crypto.Binance
    coinbase: crypto.Coinbase
    kraken: crypto.Kraken
    coingecko: crypto.CoinGecko
    coinpaprika: crypto.CoinPaprika
    coincap: crypto.CoinCap
    feargreed: crypto.FearGreed
    dexscreener: dex.DexScreener
    geckoterminal: dex.GeckoTerminal
    yahoo: stocks.Yahoo
    stooq: stocks.Stooq
    alphavantage: stocks.AlphaVantage


def build(settings: Settings, http: httpx.AsyncClient, db: Database, **client_options) -> Providers:
    chosen = specs(settings)
    if settings.simulated:  # the built-in simulator needs no protection from this app
        chosen = {name: replace(spec, per_minute=spec.per_minute * 50) for name, spec in chosen.items()}
    c = {name: ProviderClient(spec, http, db, **client_options) for name, spec in chosen.items()}
    return Providers(
        clients=c, binance=crypto.Binance(c["binance"]), coinbase=crypto.Coinbase(c["coinbase"]),
        kraken=crypto.Kraken(c["kraken"]), coingecko=crypto.CoinGecko(c["coingecko"]),
        coinpaprika=crypto.CoinPaprika(c["coinpaprika"]), coincap=crypto.CoinCap(c["coincap"]),
        feargreed=crypto.FearGreed(c["feargreed"]), dexscreener=dex.DexScreener(c["dexscreener"]),
        geckoterminal=dex.GeckoTerminal(c["geckoterminal"]), yahoo=stocks.Yahoo(c["yahoo"]),
        stooq=stocks.Stooq(c["stooq"]), alphavantage=stocks.AlphaVantage(c["alphavantage"]))
