# 012 — Market service

**Status:** done
**Phase:** Data layer
**Depends on:** 005, 006, 008, 011

## Objective

Offer one interface for quotes, tables, candles and search.

## Technical requirements

- Fallback chain per data need
- Candle store with range backfill
- Asset registry and symbol resolution

## Files affected

- `backend/apex/market/service.py`
- `backend/apex/market/universe.py`
- `backend/apex/market/hours.py`

## Implementation details

- Symbol matches between providers are confirmed by price agreement before their candles are used.
- NYSE hours and holidays are computed, including half days.
- Series from different sources are never spliced.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Any one provider can be down without an empty page

## Test cases

- Outage of the first provider
- Wrong symbol match rejected
- Holiday calendar against known dates

## Completion checklist

- [x] Any one provider can be down without an empty page
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
