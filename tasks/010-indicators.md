# 010 — Indicators

**Status:** done
**Phase:** Intelligence engines
**Depends on:** 001

## Objective

Implement technical indicators as pure functions.

## Technical requirements

- SMA, EMA, RSI, MACD, Bollinger, ATR, VWAP, volume average, OBV, Donchian
- Same length as the input, NaN during warm-up

## Files affected

- `backend/apex/quant/indicators.py`

## Implementation details

- Wilder smoothing for RSI and ATR; EMA seeded with the SMA.
- Every function is causal: output at *t* uses inputs up to *t*.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Values match published worked examples

## Test cases

- Reference values
- Causality: truncating the input does not change earlier outputs
- Flat, short and empty inputs

## Completion checklist

- [x] Values match published worked examples
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
