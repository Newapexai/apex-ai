# 022 — Watchlists and alerts

**Status:** done
**Phase:** Platform services
**Depends on:** 012, 013, 014

## Objective

Let the user follow assets and be told about changes.

## Technical requirements

- Several watchlists, favourites
- Price, volume, volatility, news and scanner alerts with cool-down

## Files affected

- `backend/apex/alerts/service.py`
- `backend/apex/api/watchlists.py`

## Implementation details

- Alerts evaluate only on fresh data.
- An alert fires on crossing, not on every check; one-shot or repeating.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- No alert fires from stale or missing data

## Test cases

- Crossing logic
- Cool-down
- News keyword match

## Completion checklist

- [x] No alert fires from stale or missing data
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
