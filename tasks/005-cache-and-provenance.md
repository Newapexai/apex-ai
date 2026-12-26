# 005 — Cache and provenance

**Status:** done
**Phase:** Data layer
**Depends on:** 003, 004

## Objective

Cache responses with honest timestamps.

## Technical requirements

- Memory plus SQLite
- Single flight per key
- Stale-on-error with a maximum age

## Files affected

- `backend/apex/net/cache.py`
- `backend/apex/models.py`

## Implementation details

- `Cache.fetch(key, ttl, chain, max_stale)` walks a list of `(source, coroutine)` pairs and returns `Cached(value, provenance)`.
- `Provenance` has source, fetched_at, as_of, status, delay, note and synthetic.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Every cached value states where it came from and when
- After a restart without internet, the last values are still shown as `stale`

## Test cases

- Fallback order
- Stale value returned when all fail
- Concurrent calls make one upstream request

## Completion checklist

- [x] Every cached value states where it came from and when
- [x] After a restart without internet, the last values are still shown as `stale`
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
