# 019 — Ollama client and evidence packets

**Status:** done
**Phase:** AI
**Depends on:** 012, 013, 014

## Objective

Prepare grounded context for a local model.

## Technical requirements

- Detect Ollama, list models, stream chat, recommend a model for the machine's memory
- AI stays optional

## Files affected

- `backend/apex/ai/ollama.py`
- `backend/apex/ai/evidence.py`

## Implementation details

- An evidence packet is a numbered list of facts, calculations and unknowns, each with source and time.
- Only the packet and the question are sent to the model.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- With Ollama stopped, status says so and nothing else fails

## Test cases

- Streaming parser
- Packet contains only values that were fetched

## Completion checklist

- [x] With Ollama stopped, status says so and nothing else fails
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
