# 041 — Secure iPhone access

**Status:** done
**Phase:** Mobile and delivery
**Depends on:** 024, 040

## Objective

Connect the iPhone over the local network with HTTPS.

## Technical requirements

- Local certificate authority, QR pairing, remote access guide with no hosting cost

## Files affected

- `scripts/make_cert.py`
- `docs/iphone-access.md`

## Implementation details

- The CA key stays on the PC; the certificate covers the PC's names and addresses.
- Remote access through Tailscale's free personal plan.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- LAN mode refuses to start without TLS unless explicitly overridden

## Test cases

- TLS server verified against the generated CA

## Completion checklist

- [x] LAN mode refuses to start without TLS unless explicitly overridden
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
