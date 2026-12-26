# 006 — Crypto market providers

**Status:** done
**Phase:** Data layer
**Depends on:** 004

## Objective

Parse the free crypto market APIs.

## Technical requirements

- CoinGecko, CoinPaprika, CoinCap, Binance, Coinbase, Kraken, alternative.me
- Parsing only: no fallback logic, no storage

## Files affected

- `backend/apex/providers/crypto.py`

## Implementation details

- Return domain models (`CoinRow`, `Candle`, `GlobalStats`).
- Reject rows with non-finite or non-positive prices.
- Paginate long candle ranges.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Missing fields become `None`, never zero

## Test cases

- One contract test per endpoint using the provider's real response shape
- Malformed rows are dropped

## Completion checklist

- [x] Missing fields become `None`, never zero
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
