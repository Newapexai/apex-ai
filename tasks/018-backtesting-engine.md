# 018 — Backtesting engine

**Status:** done
**Phase:** Simulated trading
**Depends on:** 010, 011, 012

## Objective

Test rule-based strategies on history without look-ahead.

## Technical requirements

- Multiple assets, date range, custom indicators, entry and exit conditions, stops, fees, slippage
- Return, drawdown, Sharpe, win rate, average trade, benchmark

## Files affected

- `backend/apex/backtest/strategy.py`
- `backend/apex/backtest/engine.py`
- `backend/apex/backtest/service.py`

## Implementation details

- Signals on the close of bar *t* fill at the open of *t+1*.
- Stops use the bar's range; gaps fill at the open; if stop and target are both touched the stop wins.
- Benchmark is equal-weight buy and hold with the same costs.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Adding future bars never changes past trades

## Test cases

- Truncation test for look-ahead
- Hand-calculated trade
- Gap through a stop

## Completion checklist

- [x] Adding future bars never changes past trades
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
