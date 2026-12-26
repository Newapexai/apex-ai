# 045 — Live provider verification

**Status:** done
**Phase:** Verification
**Depends on:** 012, 013, 015

## Objective

Check every provider against its real endpoint.

## Technical requirements

- Script that reports each endpoint as working, changed or unreachable

## Files affected

- `scripts/check_providers.py`
- `docs/data-providers.md`

## Implementation details

- Checks the fields the parsers use, not only the status code.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Results are recorded with a date

## Test cases

- Run against live providers

## Completion checklist

- [x] Results are recorded with a date
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
