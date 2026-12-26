# 003 — SQLite database and migrations

**Status:** done
**Phase:** Foundation
**Depends on:** 002

## Objective

Persist everything locally with safe schema upgrades.

## Technical requirements

- WAL mode, foreign keys on, busy timeout
- Numbered SQL migrations applied once, in a transaction

## Files affected

- `backend/apex/db.py`
- `backend/apex/migrations/*.sql`

## Implementation details

- One `Database` class with `query`, `one`, `execute` and a `transaction()` context manager guarded by a re-entrant lock.
- `PRAGMA user_version` records the applied migration.
- `backup()` uses the SQLite online backup API.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Restarting keeps data
- A failing transaction leaves no partial rows

## Test cases

- Fresh and repeated migration
- Rollback on exception
- Backup file opens and contains the data

## Completion checklist

- [x] Restarting keeps data
- [x] A failing transaction leaves no partial rows
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
