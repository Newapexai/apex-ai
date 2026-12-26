# 036 — Performance lab page

**Status:** done
**Phase:** Interface
**Depends on:** 021, 026

## Objective

Show how well the forecasts did.

## Technical requirements

- Accuracy with interval, calibration chart, error, breakdowns, prediction log, integrity check

## Files affected

- `frontend/src/pages/Lab.tsx`

## Implementation details

- Say "not enough data" below 30 resolved predictions.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- AI is always shown beside the baseline

## Test cases

- Empty, few and many predictions

## Completion checklist

- [x] AI is always shown beside the baseline
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
