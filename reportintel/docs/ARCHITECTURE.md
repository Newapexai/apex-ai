# Architecture

```
Telegram ──────── bot ─────┐
                           │            ┌── PostgreSQL   customers, orders, positions, predictions, audit
Browser ─ Caddy ─┬─ web    ├── core ────┤
   Phantom       └─ api ───┤            └── Redis        locks, rate limits, sessions of the bot, live events
                           │
                 worker ───┘── signed requests ── signer ── own SQLite, own master key, own RPC
```

| Process | Work |
|---|---|
| `api` | HTTP and WebSocket for the dashboard, administration, Stripe webhook, `/metrics` |
| `bot` | Telegram by long polling. No public address is needed |
| `worker` | Scan every 45 s, open positions every 10 s, automatic purchases, unfinished orders, predictions, training, notifications |
| `signer` | Keeps the encrypted keys, checks and signs |
| `web` | Next.js. Speaks only to the API |

Bot and API use the same `core.py`, so both have the same rules. One Telegram account is one customer; the dashboard is opened with a link from the bot that
works once and for five minutes.

## A trade

1. **Preview**: token, safety report, amount, expected result, price impact, network fee. Valid for a short time and for this customer only.
2. **Order** is stored with an idempotency key, so a double click or a retry cannot buy twice.
3. **Limits**: amount, day, exposure, positions, cooldown, platform maximum, stops.
4. **Transaction** from Jupiter's `/swap/v2/build`, simulated, priority fee from the network.
5. **Signer**: checks the customer's signed authorisation, every instruction, and simulates the transaction through its own RPC. More spent or less received
   than agreed: refused.
6. The signed transaction is stored **before** it is sent, sent again until it is confirmed or its blockhash has expired.
7. **Booking** from the balances in the confirmed transaction. The receipt links to it.

After a crash `recover()` asks the blockchain what became of every unfinished order. An unclear result stays "in progress" until it is certain.

**Exits** (take-profit steps, stop-loss, trailing stop, maximum time, AI exit) are stored per position and carried out by the worker. They are no orders in
an order book: between two checks a price can fall through a stop, and the sale brings the price of that moment.

Value and profit of an open position use the market price. The amount of a sale depends on its price impact and appears in the preview.

## Safety rating

Checks of mint and freeze authority, token extensions, a real sell quote, liquidity, age, holders, organic volume and known bad wallets. Rules:
an essential check that could not be done means high risk and no automatic purchase; a single serious finding (among them: traded for less than an hour) cannot be balanced by passed checks; no token is rated below 10.
The rating finds known patterns. It cannot see intentions, and a token that passes can still lose everything.

## Predictions

Probability of up, down (more than 5 % within 60 minutes) and sideways. Each prediction is stored with its features and a hash chain before the result exists;
triggers forbid changes. The first model is a published formula. From 600 settled predictions a logistic model is trained regularly, and takes over only when it
beats the formula **walk-forward**, on data later than its training data. The dashboard shows hit rate, Brier score and calibration of all predictions, bad ones
included. Texts can be written by a local model through Ollama (`RI_LLM_URL`); it only words the numbers and decides nothing.

**Backtests** use the recorded market data of this installation, enter at the price after the signal, and subtract costs. They need some days of recording.

## Data sources

| Source | Use | Limit |
|---|---|---|
| Solana RPC | mint accounts, holders, balances, simulation, sending, confirmation | depends on the endpoint |
| Jupiter | swaps, quotes, prices, new and trending tokens | 5 requests in 10 s without a key, 10 with a free one |
| DexScreener | prices, volume, pools, paid promotion | 300/min |
| GeckoTerminal | pools, candles | 30/min |
| Birdeye | optional extra | depends on the key |

Each source has a rate limit, retries, a pause after repeated failures, and priority lanes: trades first, then customers, then scans. When one fails, the
others go on, and the dashboard names it.

**Capacity.** Jupiter's free limit is the narrowest point. Prices are asked for 50 tokens at once, but every swap needs its own requests. The free limit carries
a first group of customers, not hundreds of automatic traders; then a paid Jupiter plan and a dedicated RPC endpoint are needed.
