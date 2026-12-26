# Operation

## Needed

| | |
|---|---|
| Server | Linux with Docker, 2 CPUs, 4 GB memory, 40 GB disk. Ports 80 and 443 open, nothing else but SSH |
| Domain | An A record to the server. Caddy gets the certificate by itself |
| Telegram | A bot from @BotFather: token and name. Your own numeric id |
| Solana RPC | An endpoint of your own (Helius, Triton, QuickNode and others have free tiers). Free public ones refuse single requests: `publicnode.com` does not list the tokens of a wallet, and Solana's own one limits the list of holders. The script therefore always adds a second address; a refused request goes to the next one |
| Jupiter | A free key from portal.jup.ag |
| Stripe | Optional. Crypto services need Stripe's approval. Without it you hand out activation keys |

## First start

On a fresh Ubuntu or Debian server, as root, one line does everything below up to the check. Running it again updates the program.

```bash
curl -fsSL https://raw.githubusercontent.com/Newapexai/apex-ai/claude/jolly-fermat-o2501g/reportintel/deploy/install.sh -o install.sh && bash install.sh
```

By hand, with Docker already installed:

```bash
python3 scripts/setup.py
```

It asks for the domain, the bot token, your Telegram id, the RPC address, the Jupiter key and the Stripe keys, and checks the token with Telegram. To change
something later, edit `.env` and run `docker compose up -d`. Never change the secrets it created.

**Copy `RI_SIGNER_MASTER_KEY` from `.env.signer` to a safe place offline now.** Without it a backup of the trading wallets is worthless.

```bash
docker compose up -d --build
docker compose exec api python -m reportintel check
```

`check` must end with "Everything that was checked works." It sends nothing. It builds real swaps, applies the signer's rules to them and simulates them on
mainnet. Then:

1. `/start` in Telegram, `/dashboard`, Administration: set up the second factor.
2. Administration → Plans: check prices and limits. Keys: generate one, `/activate` it.
3. Connect Phantom, create a trading wallet, sign small limits, send 0.05 SOL, buy, sell, withdraw. **Do this before the first customer does.**
4. Stripe: webhook `https://<domain>/api/stripe/webhook` with the events `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
   `charge.refunded` and `charge.dispute.created`; its secret into `.env`; `docker compose up -d`. Pay once in test mode.
5. Add terms, privacy policy and imprint (docs/LEGAL.md).

## On your own Windows PC

For trying it yourself. Bot, trades and stop-loss work only while the PC is on, awake and online. The dashboard opens in the PC's browser, not on a phone.
Needs Windows 10 or 11 (64 bit) and 8 GB of memory.

1. PowerShell as administrator: `wsl --install -d Ubuntu-24.04`, restart, choose a user name and password in the Ubuntu window.
2. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/), start it, Settings → Resources → WSL integration → switch on Ubuntu-24.04.
3. In the Ubuntu window, with `sudo`: the installer line from above. As the domain enter `localhost`.
4. Phantom as an extension in Chrome, Edge or Brave. In Telegram Desktop send `/dashboard`, copy the link into that browser.
5. Windows settings → Power: never sleep. Docker Desktop → Settings → General: start with Windows.

The trading wallets are in Docker's storage on this PC, their copies in `/opt/reportintel/reportintel/backups` inside Ubuntu. "Reset to factory defaults" in Docker
Desktop or removing Ubuntu deletes them. Withdraw your SOL before such steps, and keep the master key somewhere else.

To open it to phones and customers later: point the domain to your address, forward the ports 80 and 443 in the router to the PC, then
`python3 scripts/setup.py --change-domain app.example.com && docker compose up -d`. Secrets and wallets stay.

## Daily

```bash
docker compose ps
docker compose logs -f --tail 100 worker             # JSON lines
docker compose --profile monitoring up -d            # Prometheus with alert rules on 127.0.0.1:9090 of the server
```

Administration → System shows each process, each data source and the last errors. Prometheus shows alerts; to be woken by them, connect Alertmanager or let an
outside service watch `https://<domain>/api/health`.

## Update

```bash
git pull && docker compose build && docker compose up -d
```

The database is migrated before the new version starts. Open orders are taken up again after the restart.

## Backups

`backups/postgres` gets one dump a day (30 days). `backups/signer` gets the encrypted wallets after each new wallet, each ended authorisation and every hour. Both are on the same disk:
**copy `backups/` to another machine every day**, for example with `restic` or `rsync`, and keep `.env` and `.env.signer` somewhere else than the copies.

Restore on a new server: copy the project, `.env`, `.env.signer` and `backups/`, then

```bash
docker compose up -d --build --wait postgres
docker compose exec -T postgres pg_restore -U postgres -d reportintel --clean --if-exists --no-owner --role=reportintel < backups/postgres/reportintel-DATE.dump
docker compose run --rm --no-deps --entrypoint sh signer -c 'rm -f /data/signer.db*; cp /backups/signer-latest.db /data/signer.db'
docker compose up -d
```

The signer does not start when the master key does not belong to the database, or when the backup holds more wallets than the database (then the restore is
missing). It never replaces a fuller backup with an emptier one. Try the restore once before you have customers.
