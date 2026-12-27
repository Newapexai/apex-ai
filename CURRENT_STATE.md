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
1.1 rode there with a broken picture; 1.2 was better, but wrong posts and black bands flashed; 1.3 removes the strongest suspect and smaller faults
(`CHANGELOG.md`). `host/test.sh`, `host/test.sh check` and `host/xex_test.sh` (the real `default.xex` on a pretend console, pictures included) passed for
1.2; for 1.3 the full run is not finished yet. Not verified: 1.3 on a real console, and the frame rate. Next step: a photo and `default.log` from the first run of 1.3; if something still
flashes, which line of Settings, "Test: hide" makes it stop.

## Decisions
See `docs/architecture.md`, `docs/data-providers.md` and `docs/security.md`.
