# 028 — Charts and asset page

**Status:** done
**Phase:** Interface
**Depends on:** 026

## Objective

Give each asset a complete research page.

## Technical requirements

- Candles, volume, indicators, levels, statistics, news, risk, paper-trade entry

## Files affected

- `frontend/src/components/chart/*`
- `frontend/src/pages/Asset.tsx`

## Implementation details

- TradingView Lightweight Charts with attribution kept.
- RSI and MACD use their own panes; the main pane has one price axis.
- Forming candle is drawn hollow.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Works with touch and keyboard
- Chart disposes cleanly on navigation

## Test cases

- No console errors when switching interval quickly

## Completion checklist

- [x] Works with touch and keyboard
- [x] Chart disposes cleanly on navigation
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
