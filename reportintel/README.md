# ReportIntel

Solana market intelligence and authorised trading, controlled from Telegram, with a web dashboard. A product of its own: it shares nothing with the APEX AI
project in this repository and can be moved to another repository as it is.

- **Telegram bot**: every command and button carries out a real operation (scanner, analysis, buying, selling, exits, emergency stop, subscription).
- **Trading on Solana mainnet** through Jupiter, from a separate trading wallet per customer, within limits the customer signs in Phantom, or with the
  customer's own wallet, where Phantom signs every trade.
- **Scanner and safety check** from Jupiter, DexScreener, GeckoTerminal, Birdeye (optional) and the blockchain itself. What is unknown is shown as unknown.
- **Predictions** that can be checked: each one is stored before the result is known, cannot be changed afterwards, and is settled with the real price.
- **Subscriptions with activation keys** and Stripe. No share of profits, no hidden fee.
- **Administration** with a second factor: keys, plans, promo codes, customers, system state, platform-wide stop.

## Start

You need a server with Docker, a domain that points to it, a bot token from [@BotFather](https://t.me/BotFather), and a Solana RPC endpoint.

```bash
python3 scripts/setup.py --domain app.example.com    # writes .env and .env.signer with random secrets
nano .env                                            # Telegram, RPC, Jupiter key, Stripe
docker compose up -d --build
docker compose exec api python -m reportintel check  # asks every outside service real questions
```

Then write `/start` to the bot. The person whose id is in `RI_TELEGRAM_ADMIN_IDS` sees the administration in the dashboard, where the first activation key
is made. All steps, updates, backups and restoring: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

**Before customers trade real money:** read [docs/LEGAL.md](docs/LEGAL.md), have the check above pass, and make the first trades yourself with amounts you
can lose.

## Documents

| | |
|---|---|
| [CURRENT_STATE.md](CURRENT_STATE.md) | What was tested how, and what is still open |
| [TASKS.md](TASKS.md) | Master checklist |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Processes, data, trading, predictions, data sources |
| [docs/SECURITY.md](docs/SECURITY.md) | Threats, protection, review, remaining risks |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Operation from the first start to restoring a backup |
| [docs/LEGAL.md](docs/LEGAL.md) | Risks, fees, permissions, and what a lawyer has to look at |
