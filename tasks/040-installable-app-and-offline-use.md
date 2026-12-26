# 040 — Installable app and offline use

**Status:** done
**Phase:** Mobile and delivery
**Depends on:** 039

## Objective

Make the app installable and useful without a connection.

## Technical requirements

- Manifest, icons, service worker, offline banner

## Files affected

- `frontend/public/manifest.webmanifest`
- `frontend/public/sw.js`

## Implementation details

- Shell is cache-first. API reads are network-first, with the last answer offline.
- Never cache private endpoints or changes.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Offline shows last data with its true age

## Test cases

- Reload offline shows the shell and the banner

## Completion checklist

- [x] Offline shows last data with its true age
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
