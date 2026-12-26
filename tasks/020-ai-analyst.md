# 020 — AI analyst

**Status:** done
**Phase:** AI
**Depends on:** 019

## Objective

Answer market questions with facts, calculations and interpretation kept apart.

## Technical requirements

- Explain moves, compare, summarise news, explain indicators and risk, review the paper portfolio, read scanner results, scenarios

## Files affected

- `backend/apex/ai/analyst.py`
- `backend/apex/ai/grounding.py`
- `backend/apex/api/analyst.py`

## Implementation details

- Intent and assets are detected by rules.
- The deterministic report always comes first; the model adds an interpretation that cites evidence numbers.
- After generation, every number in the text is checked against the packet; the rest are listed as unverified.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Useful answer with no model
- Unsupported numbers are visibly flagged

## Test cases

- Each intent
- Grounding catches an invented price
- News text cannot inject instructions into the report

## Completion checklist

- [x] Useful answer with no model
- [x] Unsupported numbers are visibly flagged
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
