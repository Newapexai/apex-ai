# 014 — Market scanner

**Status:** done
**Phase:** Intelligence engines
**Depends on:** 012

## Objective

Score unusual activity with visible reasons.

## Technical requirements

- Momentum, volume, breakout, trend change, volatility, divergence, liquidity, market-wide move
- Weights and thresholds configurable

## Files affected

- `backend/apex/scanner/engine.py`
- `backend/apex/scanner/service.py`

## Implementation details

- Each factor returns strength 0–1, direction, the measured value, the threshold and a sentence.
- Score is the weighted sum on a 0–100 scale; contributions add up to the score exactly.
- Factors without data are listed as unavailable and leave the maximum, not the score, lower.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- A user can recompute any score from what is shown

## Test cases

- Each factor fires on a constructed series and stays quiet on noise
- Contributions sum to the score

## Completion checklist

- [x] A user can recompute any score from what is shown
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
