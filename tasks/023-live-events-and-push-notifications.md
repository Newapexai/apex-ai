# 023 — Live events and push notifications

**Status:** done
**Phase:** Platform services
**Depends on:** 022

## Objective

Deliver alerts to open screens and the iPhone.

## Technical requirements

- Server-sent events
- Web Push with locally generated VAPID keys, no third-party account

## Files affected

- `backend/apex/events.py`
- `backend/apex/push.py`

## Implementation details

- Bounded queue per listener; slow listeners lose old events rather than blocking.
- Expired push subscriptions are removed.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Works without push configured

## Test cases

- Event fan-out
- 410 response removes the subscription

## Completion checklist

- [x] Works without push configured
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
