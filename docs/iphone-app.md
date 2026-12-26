# The independent iPhone app

A second edition of APEX AI that needs no PC. It is a folder of plain files. The data, the calculations and the paper account
are all on the phone. It has the same pages as the PC version.

## Two ways it can run

| Where the files are | Prices |
|---|---|
| A place that forbids outside connections, such as a private page on claude.ai | Real market data that was saved when the app was built. The app shows the date at the top of every page and marks each value as saved. |
| An ordinary web address with https | Live crypto, meme coins, sentiment and two news feeds, read by the phone itself. Stocks, funds and the other news come from the saved files, because their sources refuse requests from a web page. |

The app finds out by itself which case applies and says so. It never shows saved data as live.

## Differences from the PC version

- Alerts and automatic forecasts are checked only while the app is open. There are no push notifications.
- The analyst answers with fixed rules. There is no language model on the phone.
- Forecasts are refused without live prices, because they could not be judged fairly.
- Saved history has hourly, 4-hour, daily and weekly bars. 5 and 15 minutes need live prices.
- The last 15 backtests and 40 conversations are kept.
- Your data is stored in the browser. iPhones may delete that when a page was not opened for some days. As a private page on claude.ai the app
  therefore keeps a second copy in the private storage that belongs to the page and your account (`copy.ts`). On another host there is no such
  copy. **Settings › Your data** copies everything as text and restores it.

## The public address

`.github/workflows/site.yml` builds the app every hour, and after every change, and puts it on GitHub Pages. It collects the tables, news and
tokens each time and the price histories once a day (`scripts/collect.sh`). When a source does not answer, the job keeps the last collection
with its old date. `data/report.txt` on the site says what did not answer. The page asks search engines not to list it.

Anyone with the address can open the app. Your paper account and lists are not part of it: they are only in your own browser.

## Build it

```
# 1. Collect the public data (about 5 minutes, no keys, nothing personal). The first folder holds the last collection, if there is one.
PYTHON=backend/.venv/bin/python scripts/collect.sh data/previous frontend/phone/data
# 2. Only after a change to the rules or engines in Python: write the shared rules and the expected results again
backend/.venv/bin/python scripts/phone_rules.py
# 3. Build and test
cd frontend && npm test && npm run build:phone
cd ../tests/e2e && npm run test:phone
```

The result is `frontend/dist-phone`. It works in any folder of any web host.

## How it is made

`frontend/src/phone/` holds the engines in TypeScript and `server.ts`, which answers the same questions as the Python server, but
inside the page. The screens are the same files in both editions. `engine.test.ts` compares every engine with results that the
Python version calculated: indicators, scanner, backtests, order fills, token checks, news labels, market hours and forecasts.
