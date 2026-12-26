# 039 — iPhone layout

**Status:** done
**Phase:** Mobile and delivery
**Depends on:** 027, 028, 029, 030, 031, 032, 033, 034, 035, 036, 037, 038

## Objective

Build a dedicated phone experience.

## Technical requirements

- Bottom navigation, cards, touch charts, safe areas, no horizontal overflow

## Files affected

- `frontend/src/components/shell/MobileShell.tsx`

## Implementation details

- 44 px touch targets, 16 px inputs, respects the notch and home indicator.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Every page works at 390 and 360 px

## Test cases

- Overflow test on every route

## Completion checklist

- [x] Every page works at 390 and 360 px
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
