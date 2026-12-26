# 042 — Windows setup and start scripts

**Status:** done
**Phase:** Mobile and delivery
**Depends on:** 041

## Objective

Start the app with a double-click.

## Technical requirements

- Setup, start, LAN start, update; no administrator rights

## Files affected

- `scripts/windows/*.bat`
- `scripts/*.sh`

## Implementation details

- Check Python and Node versions and explain what is missing.
- The app opens in the browser once the server answers.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Works in a path with spaces

## Test cases

- Shell versions run in CI-like conditions; batch files reviewed

## Completion checklist

- [x] Works in a path with spaces
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
