# Current state

**Completed:** all tasks, 001 to 046, and the independent iPhone app (1.1.0). Backend 361 tests, frontend 70, browser 60 for the PC version
and 34 for the phone edition, all passing on 26 December 2026.
**In progress:** nothing. The iPhone app is rebuilt every hour by `.github/workflows/site.yml` and published on GitHub Pages.
**Next exact action:** none. For new work, add a task file and run `python scripts/tasks.py`.
**Unresolved errors:** none known.
**Not verified:** a real iPhone, a real Windows PC (Wine only), Tailscale with a real account, push delivery to a real device,
three news feeds (Yahoo Finance, Investing.com, GlobeNewswire), and CoinCap, Stooq and Alpha Vantage, which need a personal key.

## Riding simulator
`ride-sim/` is a separate project (Godot 4.7, Windows). It uses nothing from the app, and the app uses nothing from it. Start with
`ride-sim/README.md`. Its physics test, smoke test and ride matrix (126 rides) pass on 26 December 2026. Not verified: a real Windows PC and the frame rate on a real
graphics card (`ride-sim/docs/performance.md`).

`ride-sim/xbox360/` is the version for the Xbox 360 (C, xsdk). Start with its `README.md`. Version 1.0 failed to start on a real console;
1.1 rode there with a broken picture; in 1.2 and 1.3 posts and black bands flashed, and hiding the ground stopped them. In 1.4 the processor works out
the ground's shape instead of the graphics chip (`CHANGELOG.md`). `host/test.sh`, `host/test.sh check` and `host/xex_test.sh` (the real `default.xex` on a
pretend console, pictures included) all passed on 27 December 2026 for the file that was handed over as 1.4. Not verified: 1.4 on a real console, and the frame rate. Next step: what the
first run of 1.4 looks like there, and its `default.log`.

## Decisions
See `docs/architecture.md`, `docs/data-providers.md` and `docs/security.md`.
