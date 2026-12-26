# 030 — Meme coin page

**Status:** done
**Phase:** Interface
**Depends on:** 015, 026

## Objective

Research DEX tokens with risk first.

## Technical requirements

- Risk and activity side by side, flags with evidence, filters, detail view

## Files affected

- `frontend/src/pages/Memes.tsx`

## Implementation details

- Risk appears before activity in reading order.
- External links open in a new tab without a referrer.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Warnings are readable without colour

## Test cases

- Filter by risk and chain

## Completion checklist

- [x] Warnings are readable without colour
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
