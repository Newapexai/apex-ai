# Changelog

## Riding simulator for the Xbox 360, 1.4 (`ride-sim/xbox360/`)

Version 1.3 still flashed on the console. "Test: hide" showed where: with the ground left out it stops. So the suspect of 1.3, numbers sent twice, was not the cause.

- The shape of the ground was read by the chip itself: its corner program took nine readings from textures for every corner. With a few of the heights misread, the
  model of the chip draws the same posts as the photo from the console. Why the console misreads them is not known, so nothing asks it to any more: the
  processor works out every square of ground, 33 x 33 corners, ahead of the ride, and hands it over finished, as houses and trees always were.
- Walls and windows at night read the height of the street in the same way. Their pixel programs do it now, from a picture a sixteenth of the size.
- The casing of the display on the handlebar cut through the display, so that half of it could vanish. Seen on a PC too, and fixed.
- `tools/shaders.py` refuses a corner program that reads a texture.
- The picture is the same as before: on a PC the two versions differ by a tenth of a grey step on average.
- `host/compare.c` looked for the lists of trees and grass where version 1.2 had them, and so reported differences in 1.3 that were not there.
- Not yet run on a real console in this version. The frame rate is still not known.

## Riding simulator for the Xbox 360, 1.3 (`ride-sim/xbox360/`)

Version 1.2 ran on a real console: the strips and spikes of 1.1 were gone, but wrong posts and black bands flashed in the street.

- Every draw of repeated things (poles, signs, trunks, leaves, grass, tree shadows) began by sending the chip its numbers twice, first with the last thing's list of
  places and then with its own. A console may still show the first. Each group of numbers now goes out once a draw. This was a suspect only, and version 1.4
  found another cause.
- Numbers that were zero from the start were never sent, and the dashboard's could stay in their place. Now all are sent at the first draw.
- What the loading threads write is in memory before they say so, and the lists of one picture no longer share pages of the chip's cache.
- Window panes flickered into their walls. Seen on a PC too, and fixed.
- Eaves and the tops of windows were black dashes, as nothing lit them from below. They now get light from the ground.
- New in Settings, "Test: hide": leaves one kind of thing out of the picture. If a fault goes with it, that is where to look.
- `host/xex_test.sh` now reports numbers that are sent twice. It finds 1761 in the first 62 pictures of version 1.2 and none in this one.
- Not yet run on a real console in this version. The frame rate is still not known.

## Riding simulator for the Xbox 360, 1.2 (`ride-sim/xbox360/`)

Version 1.1 started and rode on a real console, with a broken picture. Found and fixed:

- Black strips across the picture: the game gave the chip's corner programs only 32 of 128 registers. Back to 64 and 64, the setting xsdk's authors proved.
- Spikes out of the ground, a black road nearby and a white one far away: road textures took the places from which the ground reads its heights.
- Trees, signs, lights, rain and text from older pictures: the chip wasn't told that this memory had been written anew.
- Trees more than 115 m away, rain, splashes, dust, lamp glows and wires were missing or in the wrong place: a number that xsdk leaves to the game was never set.
- Trees and grass faded out too early, depending on the direction: xsdk's compiler works out the length of two-part vectors wrongly. Now avoided.
- Faster: the picture sizes are now ones for which the chip skips hidden pixels. It has less than half the shading to do in the city and about a quarter in the
  forest. If parts of the picture vanish, holding BACK while the game loads turns this off.
- New test: `host/xex_test.sh look` draws pictures with the console's compiled shaders on a model of the graphics chip and compares them with their source.
- The first and the third fault can't be shown on a PC, and the frame rate is still not measured. Both need a console.

## Riding simulator for the Xbox 360, 1.1 (`ride-sim/xbox360/`)

- Fixed: version 1.0 never started. It showed a black screen and went back to the dashboard, because of a wrong limit of 24 fixed numbers per shader;
  one of the wall shaders has 26. The screen that should have shown the reason failed too.
- Fixed: on interlaced outputs (480i, 1080i) the last picture was bigger than the memory for it.
- Fixed: at night the sound thread unpacked seconds of crickets at once, again and again while a place was loading. Loops now start at prepared places.
- If something stops the game, it says why on the screen until a button is pressed. Crashes are caught and written into `default.log` as well.
- `default.log` names every step of the start and every shader, so the last line shows where a stop happened.
- New test: `host/xex_test.sh` runs the finished `default.xex` on a pretend console, through its start, five kinds of TV output, menus and rides.
- Not yet run on a real console in this version. The frame rate is still not measured.

## Riding simulator for the Xbox 360, 1.0 (`ride-sim/xbox360/`)

- The game rewritten in C with xsdk, as `default.xex` with a folder `Media`, for modded consoles (RGH or JTAG).
- The whole map, the three machines and the rider, all sounds, seven kinds of weather, day and night, four camera mounts, menus and settings.
- Controller with analogue triggers and rumble.
- Wheelies: hold B and give gas. The game keeps the longest one of each machine.
- The picture size follows the graphics chip's time, to stay at 30 pictures a second.
- Tests: the same rides on a PC and on an emulated PowerPC give the same results; no memory errors or races found.
- Not tested on a real console. The frame rate is worked out, not measured.

## Riding simulator 0.1 (separate project in `ride-sim/`)

- An electric riding simulator for Windows, made with Godot. It shares the repository with APEX AI and nothing else.
- One real place: 4.1 × 4.1 km of Durlești and western Chișinău, built from open map data.
- Three machines: Sur-Ron Light Bee X, KuKirin G2 Master, KuKirin G4, with their own physics, sounds and displays.
- Action-camera view with four mounts, day and night, seven kinds of weather, five quality levels and a built-in benchmark.
- Photoscanned surfaces and leaves (Poly Haven, CC0) for asphalt, earth, gravel, paving, walls, roofs, bark, branches and grass.
- Motion blur follows the distance of every point. Before, it smeared the whole picture, even the sky, as soon as the machine moved.
- The handlebar camera sits in front of the display, and the camera opens up under a grey sky.
- Tests for the riding physics and for every menu, machine, place and camera.
- Not measured: the frame rate on a real graphics card.

## 1.1.0

### Independent iPhone app
- A second edition that needs no PC: all engines run on the phone, checked against the results of the Python version.
- Live crypto, meme coins, sentiment and two news feeds where the host allows outside connections. Otherwise real saved data, marked with its date on every page.
- Paper account, watchlists, alerts, forecasts, backtests and questions are kept on the phone, with backup and restore as text.
- On claude.ai a second, private copy brings the account back when the phone deleted its browser data.
- An hourly job on GitHub renews the saved data and publishes the app on GitHub Pages.
- `scripts/phone_data.py` collects the public data, `scripts/phone_rules.py` writes the shared rules, `npm run build:phone` builds the app.

## 1.0.0 (in development)

### Backend
- Data layer: rate-limited provider clients with circuit breakers, cache with fallback chains, provenance on every value.
- Providers: Binance, Coinbase, Kraken, CoinGecko, CoinPaprika, CoinCap, DexScreener, GeckoTerminal, Yahoo Finance, Stooq, Alpha Vantage, alternative.me, RSS feeds, GDELT.
- Engines: indicators and risk measures, market scanner, news, meme-coin risk, paper trading, backtesting.
- AI: numbered evidence, rule-based readings, optional local model through Ollama, check of every number in the model's text.
- Forecast lab: append-only record with a hash chain, scoring against a rule-based baseline and a no-change reference.
- Alerts with web push, pairing of devices, protection against DNS rebinding and cross-site requests.
- HTTP API, live events, background jobs, backup and export.
- Simulator that stands in for every provider, for tests and for trying the app offline. Its data is always marked.

### Interface
- Twelve pages for the desktop with a side menu, analyst panel and activity bar; a separate layout with bottom navigation for the iPhone.
- Installable app with offline view of the last values, and notifications.
- Every value shows its source and age. Facts, calculations, interpretations and unknowns are marked differently.

### Access
- A second, encrypted entrance for paired devices (port 8788) beside the one for this PC (port 8787).
- The app makes and renews its own certificate. The authority is limited to this PC and home-network addresses.
- Pairing with a code or by scanning it; removing a device ends its access at once.

### Delivery
- `setup.bat`, `start.bat`, `start-iphone.bat`, and shell versions. A second start opens the running app.
- `scripts/check_providers.py` tests every data source with the app's own parsers.
- `python -m apex.testing.demo` fills the simulated database with five weeks of example use.

### Fixed during testing
- The tamper check reported unchanged forecasts, because SQLite returned 0 as 0.0.
- Simulated stock orders never filled, because the trading calendar ignored the simulated clock.
- The win rate was shown as 1% instead of 80%.
- Many open tabs used up all browser connections.
- A removed device kept its live stream until it closed the page.
- Opening the certificate link in the installed app replaced the stored start page.
- The setup script overlooked programs that crash, because Windows reports those with a negative number.
- Enter in the search was lost when the first answer took longer than a moment.

### Changed after the first run with real data
- Stock tables come from Yahoo Finance alone and cover 100 companies. Nasdaq and the CNBC feed are gone, because they refuse programs.
- The analyst compared today's move with yesterday's market and called a market-wide fall "specific to this asset". It now compares the same period.
- The volatility index showed 0.00% after a holiday, although its change was not known. It now shows a dash.
- The scanner dropped every remaining stock after one refusal by a source. It now waits and carries on, and the first scan shows the coins early.
- Coins that Binance does not list get their history from Coinbase or Kraken, after a check of the price.
- Frozen prices of delisted pairs are ignored, and new stablecoins are no longer scanned.
- Pages that found a source busy load again by themselves. One missing asset no longer empties the correlation table.
- While the exchange is closed, stock prices are not requested again and again.
- Today's bar was missing from charts for up to half an hour after a restart.
- Meme coins: repeated signals pushed the price columns off the screen.
- News opens with market stories; everything else is under "All stories".
- Search finds US stocks outside the table.
