# Working on ReportIntel

This directory is a product of its own. The rules in the repository's root `CLAUDE.md` belong to APEX AI and do not apply here; change nothing outside
`reportintel/` for ReportIntel. Read `CURRENT_STATE.md` first.

## Commands

```bash
# backend/
uv venv --python 3.13 .venv && uv pip install -e '.[dev]'
./dev-services.sh                                   # PostgreSQL 5544 and Redis 6390 without Docker
.venv/bin/python -m pytest tests -q -n 4
.venv/bin/ruff check reportintel tests && .venv/bin/ruff format reportintel
.venv/bin/python -m reportintel api|bot|worker|signer|migrate|check
uv pip compile pyproject.toml --generate-hashes --python-version 3.13 --python-platform linux -o requirements.lock   # after a changed dependency

# web/
npm ci && npx tsc --noEmit && npx next build
cd ../backend && .venv/bin/python tests/stack.py node --test ../web/e2e/product.test.mjs     # browser test, needs the build
SHOTS=/tmp/shots …                                                                          # the same with screenshots

# the real deployment, in Docker, behind https (ports 80, 443, 8899)
docker compose build && deploy/test.sh
```

## Rules

- **Nothing invented reaches a customer.** Imitated services live only in `backend/tests/`. Unknown values stay unknown.
- **A trade exists when the blockchain says so.** Bookings come only from the balances of a confirmed transaction (`chain.read_fill`), never from a quote.
- **Only the signer touches keys.** API, bot and worker never see one. No endpoint returns a key, and there is no key export.
- The signer checks everything itself. Never move a check from the signer to its callers.
- Withdrawals go to the owner's address only. They need no subscription, no authorisation, and work during every stop and suspension.
- Exits and sales never ask for a subscription.
- Activation keys are stored as an HMAC. The code is shown once.
- `predictions` and `audit_log` are append-only, enforced by triggers.
- Amounts are integers (lamports, raw token units) or `Decimal`. No floats in bookings.
- No profit share and no fee beyond the subscription. If that ever changes, it must be visible in every preview.
- Requests that belong to a trade run in `lane(TRADE)`, scans in `lane(BACKGROUND)`: a scan must not slow down a stop-loss.
- Green and red mean price direction only.
