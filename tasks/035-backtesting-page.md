# 035 — Backtesting page

**Status:** done
**Phase:** Interface
**Depends on:** 018, 026

## Objective

Build and study strategies.

## Technical requirements

- Preset and custom rules, results, equity against benchmark, trade list, saved runs

## Files affected

- `frontend/src/pages/Backtest.tsx`

## Implementation details

- Rule builder writes the same JSON the API validates.
- Warn about few trades and in-sample tuning.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Invalid rules are explained next to the field

## Test cases

- Run a preset and a custom strategy end to end

## Completion checklist

- [x] Invalid rules are explained next to the field
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
