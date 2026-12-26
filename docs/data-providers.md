# Data providers

Limits were researched in December 2026 through web search. `scripts/check_providers.py` calls every source
with the app's own parsers; the results of the last run are below.

| Provider | Used for | Key | Free limit (as published or reported) | Budget used here |
|---|---|---|---|---|
| Binance market data (`data-api.binance.vision`) | crypto candles, 24h tickers | none | 6000 weight/min | 240/min |
| Coinbase Exchange | crypto candles (fallback) | none | 10/s public | 120/min |
| Kraken | crypto candles (fallback) | none | ~1/s | 40/min |
| CoinGecko | market table, trending, coin detail | optional free Demo key | keyless about 5/min; Demo key 30–100/min | 4/min, 25/min with key |
| CoinPaprika | market table (fallback), global totals | none | 20,000/month | 10/min, 600/day |
| CoinCap v3 | market table (last resort) | free key required | 500 credits/month | 5/min, 15/day |
| DexScreener | DEX pairs, boosts, profiles | none | 60/min profiles, 300/min pairs | 50/min |
| GeckoTerminal | trending and new pools, holders, DEX candles | none | 30/min reported | 10/min |
| Yahoo Finance | stock, fund and index tables, candles, stock search | none | unpublished, unofficial | 30/min |
| Stooq | daily stock history (fallback) | free key, via CAPTCHA since 2026 | daily hit limit | 5/min, 50/day |
| Alpha Vantage | daily stock history (fallback) | free key | 25/day, 100 bars | 2/min, 20/day |
| alternative.me | crypto fear & greed index | none | 60/min | 2/min |
| RSS feeds | news | none | — | every 10 min |
| GDELT DOC 2.0 | news search | none | 1 request / 5 s | 6/min |
| Ollama | local AI | none | your hardware | — |

## Checked against the real services, 26 December 2026

The check ran in a cloud container whose internet address is shared with other people.

| Source | Result |
|---|---|
| Binance, Coinbase, Kraken | prices and candles work |
| CoinGecko, CoinPaprika | market tables, totals, trending and coin details work |
| DexScreener, GeckoTerminal | search, discovery, pools and pool candles work |
| Yahoo Finance | tables, quotes, candles and search work, but about a third of the requests were refused with "too many requests" (HTTP 429). The app waits and carries on. A home connection has its own address and should see this less often; that was not measured |
| alternative.me | works |
| News feeds | CoinDesk, Cointelegraph, Decrypt, Bitcoin Magazine, WSJ Markets, MarketWatch, Federal Reserve, ECB and SEC work |
| GDELT | works, but slowly: an answer took 10 to 20 seconds. Requests closer together than 5 seconds are refused |
| Yahoo Finance news, Investing.com, GlobeNewswire feeds | not checked: this network does not allow them |
| CoinCap, Stooq, Alpha Vantage | not checked: they need a personal key |

The whole app then ran on real data. The scanner covered 167 of 173 assets, among them all 108 stocks and funds.
The other six are small coins without a free price history.

## Things to know

- **Yahoo is unofficial.** It is free and keyless, for personal use, and may change without notice. It is the only
  stock source without a key. Free keys for Stooq and Alpha Vantage add a second source for daily history.
- **No market value for stocks.** No free, open source for it was found, so the stock table shows the traded value instead.
- **Removed: Nasdaq and CNBC.** Both refuse programs. Pretending to be a browser would get around that, so the app
  does without them. It names itself honestly in every request.
- **Delisted pairs.** Binance keeps old pairs in its list with a frozen price. The app ignores them, and it uses an
  exchange pair only if its price agrees with the coin's price.
- **US stock quotes are delayed**, normally by about 15 minutes. The UI labels them `delayed`.
- **CoinCap v2 is gone**; v3 needs a free key. **Stooq** started asking for a free key in 2026.
- Free tiers are for personal use. Do not resell or republish the data.
- CoinGecko and alternative.me ask for attribution; it is shown in Settings › Data sources.

Sources: [CoinGecko keyless docs](https://docs.coingecko.com/docs/keyless-public-api) ·
[CoinPaprika plans](https://docs.coinpaprika.com/api-plans.md) ·
[CoinCap](https://splash.coincap.io/) · [DexScreener reference](https://docs.dexscreener.com/api/reference) ·
[GeckoTerminal FAQ](https://apiguide.geckoterminal.com/faq) ·
[Binance market-data-only URLs](https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only) ·
[Stooq key report](https://github.com/pydata/pandas-datareader/issues/1012) ·
[Alpha Vantage docs](https://www.alphavantage.co/documentation/)
