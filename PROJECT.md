# APEX AI — Project definition

A personal, local-first market-intelligence terminal: crypto, meme coins, US stocks, news, a market
scanner, an optional local AI analyst, simulated ("paper") trading, backtesting and a lab that measures
whether the AI's calls are any good.

- **One private user.** Primary platform: Windows PC. Secondary: iPhone, connecting to the PC.
- **Recurring cost: €0.** Every dependency is open source, every data source has a free tier, and nothing
  needs a payment card.
- **Never trades real money.** No exchange login, wallet, signing or transfer code exists in this repository.

## Product rules

1. **Provenance on everything.** Every market number carries its source, the time it was fetched and a
   freshness state (`live`, `delayed`, `cached`, `stale`). The UI shows it.
2. **Four kinds of statement, never mixed.** Verified fact · Calculation · Interpretation · Unknown. The
   analyst, scanner and meme engine all label output this way.
3. **No fake data disguised as real.** Test data exists only in `simulated` mode, lives in a separate
   database file, and puts a permanent banner on every screen.
4. **Works without AI.** All analysis has a deterministic path. Ollama adds interpretation, not facts.
5. **Works without any single provider.** Each data need has a fallback chain; if everything fails the
   last good value is shown with its age.
6. **No promises.** Scores describe activity and risk; they never claim a future profit.

## Modules

| Module | Backend | Frontend |
|---|---|---|
| A Dashboard | `api/dashboard.py` | `pages/Dashboard.tsx` |
| B Crypto | `market/`, `providers/` | `pages/Crypto.tsx`, `pages/Asset.tsx` |
| C Meme coins | `memes/` | `pages/Memes.tsx` |
| D Stocks | `market/`, `providers/` | `pages/Stocks.tsx`, `pages/Asset.tsx` |
| E Quant engine | `quant/` | used everywhere |
| F Scanner | `scanner/` | `pages/Scanner.tsx` |
| G AI analyst | `ai/` | `components/analyst/`, `pages/Analyst.tsx` |
| H News | `news/` | `pages/News.tsx` |
| I Paper trading | `paper/` | `pages/Paper.tsx` |
| J Backtesting | `backtest/` | `pages/Backtest.tsx` |
| K AI performance lab | `lab/` | `pages/Lab.tsx` |
| L Watchlists and alerts | `alerts/` | `pages/Watchlists.tsx` |
| M Settings | `api/system.py` | `pages/Settings.tsx` |
