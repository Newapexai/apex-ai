# 043 — End-to-end tests and screenshots

**Status:** done
**Phase:** Verification
**Depends on:** 039, 040

## Objective

Prove that the screens work.

## Technical requirements

- Playwright on desktop and iPhone sizes
- Console errors fail the test

## Files affected

- `tests/e2e/*`
- `screenshots/*`

## Implementation details

- Backend runs in simulated mode with a temporary database.
- Screenshots show the simulated-data banner.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- All routes load without console errors or overflow

## Test cases

- Navigation, trading, backtest, alerts, offline

## Completion checklist

- [x] All routes load without console errors or overflow
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
