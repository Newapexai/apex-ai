# 015 — Meme coin research engine

**Status:** done
**Phase:** Intelligence engines
**Depends on:** 007, 005

## Objective

Discover DEX tokens and flag risk.

## Technical requirements

- Rising volume, liquidity changes, price moves, new listings, volatility, suspicious trading, holder concentration

## Files affected

- `backend/apex/memes/engine.py`
- `backend/apex/memes/service.py`

## Implementation details

- Separate activity and risk scores; popularity never lowers risk.
- Snapshots are stored to measure change over time.
- Paid boosts are labelled as promotion.
- Risk flags name the evidence and its threshold.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- No buy control anywhere in this module
- Unknown data is listed as unknown

## Test cases

- No-sells pair flagged as possible honeypot
- Liquidity drop detected from snapshots
- Copycat symbol detected

## Completion checklist

- [x] No buy control anywhere in this module
- [x] Unknown data is listed as unknown
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
