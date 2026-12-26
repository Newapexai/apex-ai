# 024 — Access control

**Status:** done
**Phase:** Platform services
**Depends on:** 003

## Objective

Keep the app private.

## Technical requirements

- Loopback only by default
- Pairing code for other devices
- Host and origin checks, security headers

## Files affected

- `backend/apex/security.py`
- `backend/apex/api/access.py`

## Implementation details

- Loopback is trusted only without forwarding headers and with a local Host, so a reverse proxy is not trusted by accident.
- Codes are single use, expire after five minutes and are rate limited. Only a hash of the session token is stored.
- HttpOnly, SameSite=Strict cookie.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- An unpaired device sees only the pairing page

## Test cases

- DNS rebinding host refused
- Cross-origin POST refused
- Code reuse and brute force refused
- Revoked device refused

## Completion checklist

- [x] An unpaired device sees only the pairing page
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
