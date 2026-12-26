# APEX AI

*My own trading AI*

**iPhone app: <https://newapexai.github.io/apex-ai/>** — open it in Safari, tap Share, then **Add to Home Screen**. It needs no PC.
Trading is simulated only. Nothing here is investment advice.

A private market terminal for your own PC: crypto, meme coins, US stocks, news, a market scanner, an analyst that
shows its evidence, paper trading, backtesting, and a lab that measures whether forecasts are any good. Your iPhone
can use the same app over your home network.

- **€0 a month.** Free data sources without a payment card, open-source software, no hosting.
- **No real trading.** There is no code for exchange accounts, wallets, orders with real money or transfers.
- **Private.** Everything runs and stays on your PC.

![Dashboard with real market data](screenshots/real-dashboard.png)

*Taken on 26 December 2026 with real data. In `screenshots/`, files that start with `real-` show real markets; the others show
invented data, which the yellow bar says on every screen.*

## Start on Windows

1. Install Python 3.12, 3.13 or 3.14 (64-bit) from <https://www.python.org/downloads/>. Tick **Add python.exe to PATH**.
2. Extract the zip file completely, for example to `C:\APEX-AI`.
3. Double-click **`setup.bat`**. It takes a few minutes the first time and needs no administrator rights.
4. Double-click **`start.bat`**. The app opens at <http://127.0.0.1:8787>.

Keep the black window open while you use the app. Closing it stops the app; your data stays.
On macOS or Linux use `./setup.sh` and `./start.sh`.

The first start needs up to a minute to load prices and news. The scanner shows the coins soon after that and the stocks after
about five minutes, because it stays below the limits of the free sources.

## Use it on the iPhone

Start with **`start-iphone.bat`** instead, open **Settings › Devices** on the PC and scan the two codes.
[docs/iphone-access.md](docs/iphone-access.md) has every step, and a free way to connect from outside your home.

There is also an edition for the iPhone that needs no PC at all: [docs/iphone-app.md](docs/iphone-app.md).

## Optional: a local AI model

Everything works without AI. With [Ollama](https://ollama.com) installed, a model on your PC adds a written reading to
each analysis. Install it, then run one command in a terminal:

```
ollama pull qwen3:4b
```

[docs/ai.md](docs/ai.md) says which model fits your PC and what to expect from it.

## Try it without internet

Set `APEX_DATA_MODE=simulated` in `.env`. The app then uses invented markets, keeps them in a separate database and says
so on every screen. To fill that database with five weeks of example trades and forecasts:

```
cd backend
.venv\Scripts\python.exe -m apex.testing.demo
```

## Your data

Everything is in the folder `data`. **Settings › Backup and export** makes a backup and exports CSV files.
To restore a backup, close the app and replace `data\apex.db` with it; delete `apex.db-wal` and `apex.db-shm` if they are there. To update, extract
the new version over the old one and run `setup.bat` again; `data`, `certs` and `.env` are not part of the zip, so they stay.

## If something does not work

| Problem | What to do |
|---|---|
| "Another program uses port 8787" | Set `APEX_PORT=8790` in `.env`. |
| A price says *stale* or *cached* | The source does not answer. The last known value is shown with its age. **Settings › Data sources** says why. |
| Every source is down | Check the connection. To test each source: `backend\.venv\Scripts\python.exe scripts\check_providers.py` |
| The iPhone cannot connect | See the list at the end of [docs/iphone-access.md](docs/iphone-access.md). |
| The PC sleeps | Alerts and paper orders are checked only while the app runs. |

## For development

Python (FastAPI, pandas, SQLite) in `backend/`, React and TypeScript in `frontend/`. Commands are in [CLAUDE.md](CLAUDE.md).
`frontend/dist` is included, so Node.js is only needed to change the interface.

[Architecture](docs/architecture.md) · [Data sources](docs/data-providers.md) · [Security](docs/security.md) ·
[Testing](docs/testing.md) · [Local AI](docs/ai.md) · [iPhone](docs/iphone-access.md) · [Tasks](TASKS.md)

Not investment advice. Scores and forecasts describe data; they do not predict profit.
