# 009 — Upstream simulator

**Status:** done
**Phase:** Data layer
**Depends on:** 006, 007, 008

## Objective

Provide a synthetic upstream for tests and offline development.

## Technical requirements

- Answers in each provider's real format
- Deterministic and continuous over time
- Everything is flagged synthetic

## Files affected

- `backend/apex/testing/simulator.py`

## Implementation details

- An `httpx.MockTransport` handler routes by host.
- Prices are a deterministic function of asset and time, so tables, candles and quotes agree.
- Fault switches simulate outages, 429s and malformed bodies.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Impossible to reach in live mode
- Database file is separate

## Test cases

- Candle and ticker prices agree
- The same time gives the same price

## Completion checklist

- [x] Impossible to reach in live mode
- [x] Database file is separate
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
