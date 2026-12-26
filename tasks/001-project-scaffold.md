# 001 — Project scaffold

**Status:** done
**Phase:** Foundation
**Depends on:** none

## Objective

Create the repository layout, Python environment and frontend toolchain.

## Technical requirements

- Python 3.11 or newer, Node 20 or newer
- Only free, open-source dependencies, pinned

## Files affected

- `backend/requirements.txt`
- `backend/requirements-dev.txt`
- `backend/pyproject.toml`
- `frontend/package.json`
- `frontend/vite.config.ts`
- `.gitignore`

## Implementation details

- Backend is one package, `apex`, run with `python -m apex`.
- Vite proxies `/api` to port 8787 in development; in production FastAPI serves `frontend/dist`.

Conventions that apply to every task are in `CLAUDE.md`; the layer rules are in `docs/architecture.md`.

## Acceptance criteria

- Both toolchains install from a clean checkout
- `pytest`, `ruff`, `tsc` and `vite build` all run

## Test cases

- Install in a clean environment and import `apex`

## Completion checklist

- [x] Both toolchains install from a clean checkout
- [x] `pytest`, `ruff`, `tsc` and `vite build` all run
- [x] Tests listed above exist and pass
- [x] Linters pass
- [x] CHANGELOG.md updated
