# 021 — AI performance lab

**Status:** done
**Phase:** AI
**Depends on:** 012, 020

## Objective

Measure whether the forecasts are any good.

## Technical requirements

- Record every prediction, resolve it later, never edit it
- Accuracy, error, calibration, by asset, timeframe and market condition

## Files affected

- `backend/apex/lab/service.py`
- `backend/apex/api/trading.py`

## Implementation details

- SQLite triggers block updates and deletes; each row includes the hash of the one before.
- Outcomes live in a separate table.
- A rule-based baseline is recorded beside the AI. The error of a no-change forecast is computed on the same predictions as a reference.
- Accuracy is shown with a confidence interval and sample size.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Changing a stored prediction is refused by the database and detected by the hash chain

## Test cases

- Update and delete refused
- Resolution uses the first close after the due time
- Brier score and calibration bins

## Completion checklist

- [x] Changing a stored prediction is refused by the database and detected by the hash chain
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
