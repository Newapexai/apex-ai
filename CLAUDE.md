# Working on APEX AI

Read `CURRENT_STATE.md` first, then the task file you are working on. Load other docs only when needed.

## Commands

```bash
# backend (from backend/)
uv venv --python 3.13 .venv && uv pip install -r requirements-dev.txt     # or: python -m venv / pip
.venv/bin/python -m apex                      # http://127.0.0.1:8787, live data
APEX_DATA_MODE=simulated .venv/bin/python -m apex   # synthetic upstreams, separate database
.venv/bin/python -m apex --lan                # plus https on port 8788 for paired devices
.venv/bin/python -m apex.testing.demo         # five weeks of example use in the simulated database
.venv/bin/python -m pytest -n 4               # tests live in ../tests/backend; run one pytest at a time
.venv/bin/ruff check apex ../tests/backend ../scripts

# frontend (from frontend/)
npm ci && npm run dev                         # http://127.0.0.1:5173, proxies /api to 8787
npm run check && npm test && npm run build

# end to end (from tests/e2e) — starts its own backend in simulated mode
npm ci && npm test
npm run screenshots                           # rewrites ../../screenshots

# from the project root
backend/.venv/bin/python scripts/check_providers.py   # real requests to every data source
python scripts/package.py                             # zip for another PC, without data and keys
```

## Phone edition

`frontend/src/phone/` is a port of the Python engines for the app that needs no PC (`docs/iphone-app.md`). A change to an engine or to a rule
in Python needs the same change there; run `scripts/phone_rules.py` and `npm test` to see whether both still agree.

## Rules

- **Never add real trading**, exchange authentication, wallets or signing.
- **Never add a paid service**, or a free one that needs a payment card.
- **Never present synthetic data as real.** Anything from the simulator has `synthetic: true`.
- Every value from a provider goes through `net/cache.py` and leaves the backend with a `Provenance`.
- Money in `paper/` is `Decimal`, stored as TEXT. Do not introduce floats there.
- Backtests: a signal on bar *t* fills at the open of bar *t+1*. `test_backtest.py` proves it; keep it passing.
- `predictions` rows are append-only, enforced by SQLite triggers. Do not add an UPDATE path.
- Provider keys come from `.env` only and are never sent to the browser.
- Accent colour is brass; green and red are reserved for price direction.

## Task workflow

Task files are in `tasks/`. `python scripts/tasks.py done 012` marks one complete and regenerates `TASKS.md`.
After each task: run its tests, update `CHANGELOG.md`, and refresh `CURRENT_STATE.md`.
