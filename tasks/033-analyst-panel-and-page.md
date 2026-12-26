# 033 — Analyst panel and page

**Status:** done
**Phase:** Interface
**Depends on:** 020, 026

## Objective

Talk to the analyst from any screen.

## Technical requirements

- Right panel on desktop, full page on phone, streaming, history, context of the current page

## Files affected

- `frontend/src/components/analyst/*`
- `frontend/src/pages/Analyst.tsx`

## Implementation details

- Render facts, calculations, interpretation and unknowns as separate blocks.
- Unverified numbers are underlined and listed.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Clear state when no model is available

## Test cases

- Streaming renders incrementally
- Stop button works

## Completion checklist

- [x] Clear state when no model is available
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
