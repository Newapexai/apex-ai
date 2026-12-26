# 016 — Paper trading ledger

**Status:** done
**Phase:** Simulated trading
**Depends on:** 003

## Objective

Keep exact simulated accounts.

## Technical requirements

- Decimal arithmetic
- Orders, fills, positions, cash ledger
- Average cost, realised and unrealised P/L, fees

## Files affected

- `backend/apex/paper/ledger.py`

## Implementation details

- Pure accounting functions over stored fills; positions can be rebuilt from fills.
- Open buy orders reserve cash, open sells reserve quantity.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Cash plus positions at cost minus realised P/L always equals the starting balance

## Test cases

- Property test over random order sequences
- Cannot oversell or overspend

## Completion checklist

- [x] Cash plus positions at cost minus realised P/L always equals the starting balance
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
