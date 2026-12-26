# 038 — Settings page

**Status:** done
**Phase:** Interface
**Depends on:** 025, 026

## Objective

Control the application.

## Technical requirements

- Theme, data sources, refresh, AI, notifications, paper trading, devices, backup, export

## Files affected

- `frontend/src/pages/Settings.tsx`

## Implementation details

- Shows whether a key is set, never its value.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Every control has an effect

## Test cases

- Change theme and refresh interval; download a backup

## Completion checklist

- [x] Every control has an effect
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
