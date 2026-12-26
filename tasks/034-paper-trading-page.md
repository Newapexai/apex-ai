# 034 — Paper trading page

**Status:** done
**Phase:** Interface
**Depends on:** 017, 026

## Objective

Trade the virtual account.

## Technical requirements

- Order ticket with cost preview, positions, open orders, history, equity and drawdown charts, strategy results

## Files affected

- `frontend/src/pages/Paper.tsx`
- `frontend/src/components/OrderTicket.tsx`

## Implementation details

- The word "simulated" is on the ticket and the confirmation.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Preview equals the fill at the same quote

## Test cases

- Buy, sell, limit, cancel and reset end to end

## Completion checklist

- [x] Preview equals the fill at the same quote
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
