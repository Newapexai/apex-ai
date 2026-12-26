# 037 — Watchlists and alerts page

**Status:** done
**Phase:** Interface
**Depends on:** 022, 026

## Objective

Manage lists and alerts.

## Technical requirements

- Create, rename, delete, reorder; alert editor and history

## Files affected

- `frontend/src/pages/Watchlists.tsx`

## Implementation details

- Star button on every asset adds it to Favourites.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Works with touch

## Test cases

- Create a list, add an asset, create an alert

## Completion checklist

- [x] Works with touch
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
