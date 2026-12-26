# Architecture

```
 iPhone (PWA) ──HTTPS on LAN──┐
 Browser on PC ──localhost────┤
                              ▼
        FastAPI process (backend/apex) — one process, one port
        ├─ security.py      host/origin checks, device pairing, headers
        ├─ api/             thin routers, no business logic
        ├─ market/          fallback chains, candle store, quotes
        ├─ quant/           pure functions on arrays
        ├─ scanner/ memes/ news/ alerts/ lab/     features built on market + quant
        ├─ paper/ backtest/ simulated trading only
        ├─ ai/              evidence packets, deterministic report, Ollama, grounding check
        ├─ scheduler.py     background jobs
        ├─ net/             rate limits, retries, circuit breaker, cache
        ├─ providers/       one file per upstream; parsing only
        └─ db.py            SQLite (WAL), numbered migrations
```

## Data flow

1. A feature asks `MarketService` for data, never a provider directly.
2. `MarketService` asks the cache. A fresh entry is returned as is. Concurrent requests for one key share
   one upstream call.
3. On a miss it walks the provider chain. A provider is skipped when its circuit is open or its rate budget
   is spent.
4. The result is stored with source and fetch time. If every provider fails, the last good value is returned
   with status `stale`, or an explicit error when there is none.
5. The response carries `provenance`; the UI turns it into a freshness chip and recomputes the age every second.

## Asset identifiers

`crypto:<coingecko-id>` · `stock:<TICKER>` · `etf:<TICKER>` · `index:<yahoo symbol>` · `dex:<network>:<pool address>`

## Candle store

Closed candles are kept in `candles`, keyed by `(asset_id, interval, source, ts)`. Series from different
sources are never spliced. A still-forming candle is returned to charts with `closed: false`; it is never
stored and never used for signals.

## Data modes

`live` uses real providers and `data/apex.db`. `simulated` replaces the HTTP transport with
`testing/simulator.py`, which answers in each provider's real response format, and uses
`data/apex-simulated.db`. The parsing, fallback and caching code is identical in both modes.
