# 011 — Risk, statistics and levels

**Status:** done
**Phase:** Intelligence engines
**Depends on:** 010

## Objective

Implement risk metrics and support/resistance estimates.

## Technical requirements

- Volatility, correlation, maximum drawdown, Sharpe, Sortino, risk/reward, swing levels, market regime

## Files affected

- `backend/apex/quant/risk.py`
- `backend/apex/quant/levels.py`
- `backend/apex/quant/snapshot.py`

## Implementation details

- Annualise with 365 days for crypto and 252 for stocks.
- Levels cluster confirmed swing points within a volatility-sized tolerance and count touches.
- `snapshot()` bundles all measures for one asset.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Undefined results are `None`, for example Sharpe with zero variance

## Test cases

- Hand-calculated drawdown and Sharpe
- Correlation of a series with itself is 1

## Completion checklist

- [x] Undefined results are `None`, for example Sharpe with zero variance
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
