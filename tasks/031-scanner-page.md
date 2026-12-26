# 031 — Scanner page

**Status:** done
**Phase:** Interface
**Depends on:** 014, 026

## Objective

Show what is unusual and why.

## Technical requirements

- Ranked list, contribution bar per factor, thresholds, run status

## Files affected

- `frontend/src/pages/Scanner.tsx`

## Implementation details

- The breakdown lists value, threshold, weight and points for each factor.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Points shown add up to the score shown

## Test cases

- Sum check in the end-to-end test

## Completion checklist

- [x] Points shown add up to the score shown
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
