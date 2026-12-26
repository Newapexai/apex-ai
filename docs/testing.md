# Testing

```bash
cd backend  && .venv/bin/python -m pytest -n 4         # about 10 seconds
cd frontend && npm run check && npm test && npm run build
cd tests/e2e && npm ci && npm test                      # about a minute, needs frontend/dist
cd tests/e2e && npm run screenshots                     # writes screenshots/
backend/.venv/bin/python scripts/check_providers.py     # real requests to every data source
```

- **Backend tests** use a simulator that answers in the format of each provider, so parsing, caching and fallbacks are the real code. Calculations are compared with values
  worked out separately. The look-ahead test changes future prices and requires identical earlier trades.
- **Phone edition**: `npm run test:phone` in `tests/e2e` runs 34 tests of the independent iPhone app without any connection to the outside.
- **Browser tests** run the built app against its own server on port 8799 with its own data folder: once as a desktop, once with the size, touch and user agent of an iPhone 15.
  Every page is checked for console errors, sideways scrolling and accessibility (axe, WCAG 2 A and AA).
- Both use invented data. Only `check_providers.py` shows whether the real sources still answer as expected.

Last full run, 26 December 2026: 361 backend tests on Python 3.12, 3.13 and 3.14, 17 frontend tests, 63 browser tests (3 of them take the
screenshots). All passed. On the same day the app ran on real data, see [data-providers.md](data-providers.md).

## Not covered

- **A real iPhone.** The phone tests use Chromium. With a WebKit build installed, `WEBKIT=1 npm test` uses Safari's engine.
- **A real Windows PC.** `setup.bat`, `start.bat`, `start-iphone.bat` and all backend tests were run with the official Windows build of Python 3.13 under Wine.
