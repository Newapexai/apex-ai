# 008 — Stock providers

**Status:** done
**Phase:** Data layer
**Depends on:** 004

## Objective

Parse the free US stock sources.

## Technical requirements

- Yahoo chart, spark and search, Stooq CSV, Alpha Vantage daily (Nasdaq was removed in task 045: it refuses programs)

## Files affected

- `backend/apex/providers/stocks.py`

## Implementation details

- Prices are split-adjusted where the source supports it; the note records dividend handling.
- Mark all US equity quotes as delayed by 15 minutes unless the source says otherwise.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Works with no keys configured
- Stooq and Alpha Vantage join the chain only when a key is set

## Test cases

- Contract tests, including Stooq's key-required HTML page

## Completion checklist

- [x] Works with no keys configured
- [x] Stooq and Alpha Vantage join the chain only when a key is set
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
