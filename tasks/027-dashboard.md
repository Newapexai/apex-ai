# 027 — Dashboard

**Status:** done
**Phase:** Interface
**Depends on:** 026

## Objective

Show the state of the markets and the paper account on one screen.

## Technical requirements

- Portfolio, BTC and ETH, crypto and stock overview, trending, gainers and losers, unusual volume, volatility, sentiment, alerts, news
- All widgets can be hidden, moved and resized

## Files affected

- `backend/apex/api/dashboard.py`
- `frontend/src/pages/Dashboard.tsx`
- `frontend/src/widgets/*`

## Implementation details

- Layout is stored in the database, separately for desktop and mobile.
- Each widget loads and fails on its own.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- One failing source affects one widget

## Test cases

- Reorder, hide, resize and restore persist after reload

## Completion checklist

- [x] One failing source affects one widget
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
