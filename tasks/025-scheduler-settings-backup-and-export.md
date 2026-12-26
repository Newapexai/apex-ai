# 025 — Scheduler, settings, backup and export

**Status:** done
**Phase:** Platform services
**Depends on:** 013, 014, 015, 017, 021, 022

## Objective

Assemble the application.

## Technical requirements

- Background jobs with isolation
- Settings, API status, backup, export

## Files affected

- `backend/apex/scheduler.py`
- `backend/apex/main.py`
- `backend/apex/api/system.py`

## Implementation details

- Each job has its own interval, timeout and last result; one failing job does not stop others.
- Exports are CSV or JSON; cells that start with a formula character are escaped.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Clean start and stop
- Refresh intervals can be changed without a restart

## Test cases

- Job failure isolation
- Settings validation
- Export escaping

## Completion checklist

- [x] Clean start and stop
- [x] Refresh intervals can be changed without a restart
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
