# 017 — Paper trading service

**Status:** done
**Phase:** Simulated trading
**Depends on:** 012, 016

## Objective

Execute simulated orders against market data.

## Technical requirements

- Market and limit orders, configurable fee and slippage, cancel, reset, equity history

## Files affected

- `backend/apex/paper/service.py`
- `backend/apex/api/paper.py`

## Implementation details

- Market orders need a fresh quote; stock orders placed when the market is closed wait for the open.
- Slippage is fixed basis points plus a size term based on daily volume.
- Equity is recorded on a schedule and after each fill.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- No order fills on stale data
- Strictly simulated; no exchange code

## Test cases

- Limit order fills only when touched
- Stale quote refused
- Equity and drawdown series

## Completion checklist

- [x] No order fills on stale data
- [x] Strictly simulated; no exchange code
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
