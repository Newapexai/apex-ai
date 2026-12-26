# Master checklist

`[x]` built and tested with imitated outside services. `live` says whether it was also checked against the real service; the list of what is missing is in
[CURRENT_STATE.md](CURRENT_STATE.md).

| # | Task | State | Tested by |
|---|---|---|---|
| 1 | Architecture and project structure | [x] | – |
| 2 | Database, migrations, append-only tables | [x] | `test_ai.py`, `test_trading.py` |
| 3 | Accounts, login from Telegram, sessions, second factor for administrators | [x] | `test_api.py`, browser test |
| 4 | Activation keys: create, activate, extend, change plan, expire, revoke, promo codes | [x] | `test_licensing.py`, browser test |
| 5 | Data sources with cache, limits, retries, fallback | [x] | `test_market.py` |
| 6 | Scanner, trending tokens, narratives | [x] | `test_market.py`, browser test |
| 7 | Safety check | [x] | `test_market.py` |
| 8 | Analysis: score, probabilities, scenarios, confidence, explanation | [x] | `test_ai.py` |
| 9 | Prediction record, training with walk-forward comparison, backtests | [x] | `test_ai.py` |
| 10 | Telegram bot, notifications | [x] | `test_bot.py`, browser test |
| 11 | Wallets: Phantom, separate trading wallet, signed limits, withdrawal | [x] | `test_trading.py`, browser test |
| 12 | Trading through Jupiter, isolated signer | [x] | `test_trading.py`, browser test |
| 13 | Positions, exit rules, automatic purchases, emergency stop | [x] | `test_trading.py`, browser test |
| 14 | Dashboard | [x] | browser test, desktop and phone width |
| 15 | Live updates and charts | [x] | browser test |
| 16 | Administration | [x] | `test_api.py`, browser test |
| 17 | Stripe payments | [x] | `test_licensing.py`, `test_api.py`, browser test |
| 18 | Tests | [x] | pytest, 17 browser steps, `deploy/test.sh` |
| 19 | Security review | [x] by the developer | [docs/SECURITY.md](docs/SECURITY.md). An independent audit is open |
| 20 | Deployment: images, https, backups, monitoring | [x] tested on one machine | `deploy/test.sh`, restore included. Not yet on your server |
