# 029 — Crypto and stock tables

**Status:** done
**Phase:** Interface
**Depends on:** 026

## Objective

List and compare markets.

## Technical requirements

- Sort, filter, search, sparkline, freshness
- Supply, exchange and risk information for crypto; delay label and indices for stocks

## Files affected

- `frontend/src/pages/Crypto.tsx`
- `frontend/src/pages/Stocks.tsx`
- `frontend/src/components/table/*`

## Implementation details

- One table component with column priorities; on a phone, rows become cards.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- No horizontal page overflow

## Test cases

- Sorting puts unknown values last

## Completion checklist

- [x] No horizontal page overflow
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
