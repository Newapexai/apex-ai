# 007 — DEX providers

**Status:** done
**Phase:** Data layer
**Depends on:** 004

## Objective

Parse DexScreener and GeckoTerminal.

## Technical requirements

- Boosts, profiles, pairs by token, search, trending pools, new pools, pool candles, holder information

## Files affected

- `backend/apex/providers/dex.py`

## Implementation details

- Normalise both into `DexPair` with chain, addresses, price, liquidity, volume, transactions, age and links.
- Batch token look-ups, 30 addresses per call.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- A pair seen by both providers normalises to the same key

## Test cases

- Contract tests for each endpoint
- Missing liquidity is unknown, not zero

## Completion checklist

- [x] A pair seen by both providers normalises to the same key
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
