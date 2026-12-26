# 044 — Local model validation

**Status:** done
**Phase:** Verification
**Depends on:** 033

## Objective

Test the analyst with a real local model.

## Technical requirements

- Real Ollama and a small open model

## Files affected

- `docs/ai.md`

## Implementation details

- Measure speed and grounding with a small model; record the findings.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Streaming, citations and the grounding check work with a real model

## Test cases

- Ask for an analysis and a forecast

## Completion checklist

- [x] Streaming, citations and the grounding check work with a real model
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
