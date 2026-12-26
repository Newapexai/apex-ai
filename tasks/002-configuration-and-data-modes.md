# 002 — Configuration and data modes

**Status:** done
**Phase:** Foundation
**Depends on:** 001

## Objective

Load settings from the environment and define `live` and `simulated` modes.

## Technical requirements

- Settings come from `.env` or environment variables with prefix `APEX_`
- Unknown values fail at start with a readable message

## Files affected

- `backend/apex/config.py`
- `.env.example`

## Implementation details

- `Settings` (pydantic-settings) holds host, port, data mode, data directory, optional provider keys, allowed hosts, TLS paths and the Ollama URL.
- The database file name depends on the mode, so simulated data can never enter the live database.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Live is the default
- Keys are `SecretStr` and never appear in logs or responses

## Test cases

- Mode selects the right database path
- `repr(settings)` does not contain a key

## Completion checklist

- [x] Live is the default
- [x] Keys are `SecretStr` and never appear in logs or responses
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
