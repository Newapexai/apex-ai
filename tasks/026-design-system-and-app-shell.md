# 026 — Design system and app shell

**Status:** done
**Phase:** Interface
**Depends on:** 025

## Objective

Build the visual foundation.

## Technical requirements

- Charcoal theme, compact panels, collapsible left navigation, right analyst panel, bottom activity panel
- Loading, empty, error and offline states

## Files affected

- `frontend/src/index.css`
- `frontend/src/components/ui/*`
- `frontend/src/components/shell/*`
- `frontend/src/lib/*`

## Implementation details

- Self-hosted Archivo with tabular numerals.
- Brass accent; green and red only for direction, always with a sign.
- Provenance chip and the four statement marks are shared components.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Usable from 360 px to ultrawide
- Keyboard focus is always visible

## Test cases

- Formatters for tiny prices, large caps, ages
- Freshness chip states

## Completion checklist

- [x] Usable from 360 px to ultrawide
- [x] Keyboard focus is always visible
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
