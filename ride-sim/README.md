# Durlești Ride

An electric riding simulator for Windows, seen through an action camera on the rider's chest. It has three machines (Sur-Ron Light Bee X,
KuKirin G2 Master, KuKirin G4) and one real place: 4.1 × 4.1 km of Durlești, the western edge of Chișinău and the forest between them.

There is also a version for the Xbox 360, with wheelies: see [xbox360/](xbox360/README.md).

It is a separate project that shares this repository. It does not use anything from the finance app, and the app does not use anything from here.

## Play

Unpack the Windows build and start `ride.exe`. It needs a graphics card with Vulkan 1.2 and about 2 GB of video memory.

| | Keyboard | Gamepad |
|---|---|---|
| Gas | W | right trigger |
| Brakes, hold to push back | S | left trigger |
| Steer | A D | left stick |
| Rear brake alone | Space | A |
| Weight back / forward | Shift / Ctrl | left stick |
| Look, look behind | mouse, V | right stick, LB |
| Camera mount | C | Y |
| Power mode, lights | M, L | RB, X |
| Back to the road | R | Back |
| Display, map, picture | H, Tab, F12 | D-pad up (map) |

## Frame rate

The target is 60 fps at 1080p on a GTX 1660 Ti with an i7-4790. **This has not been measured**: the game was built on a computer without a
graphics card. Run *Settings → Graphics → Run the benchmark*. It rides a fixed route for 60 seconds and shows the average, the slowest 1 %,
the graphics card time and the resolution it used.

- *Automatic resolution* holds the chosen frame rate by lowering the 3D resolution (FSR 2). It never removes detail.
- If the benchmark stays under 60 with the resolution at its lowest, choose the next lower quality.
- What the computer has to draw is known exactly; see [docs/performance.md](docs/performance.md).

## How it is made

| Folder | Content |
|---|---|
| `game/` | Godot 4.7 project. `src/` scripts, `shaders/`, `tests/` |
| `game/world`, `game/tex`, `game/models`, `game/snd` | Generated files |
| `tools/world` | Turns open map data into terrain, streets, houses, fences and plants |
| `tools/models` | Builds the machines and the rider |
| `tools/textures`, `tools/plants`, `tools/props`, `tools/audio` | Build surfaces, trees, street furniture and all sounds |

Everything under "Generated files" can be built again with these tools. The raw data is not in the repository: `tools/world/download` fetches the
map data, `tools/textures/fetch_scans.py` and `tools/plants/fetch_leaves.py` fetch the photoscans. Machines, rider, buildings, trees and sounds are
made by the tools; the surfaces of ground, walls, roofs and bark and the single leaves come from photoscans in the public domain (CC0).

```bash
# surfaces, leaves and the pictures of distant trees (needs Python with numpy, scipy, opencv-python and pillow)
python tools/textures/fetch_scans.py /tmp/scans && python tools/plants/fetch_leaves.py /tmp/leaves
SCANS=/tmp/scans python tools/textures/build.py
SCANS=/tmp/scans LEAVES=/tmp/leaves python tools/plants/leaves.py && python tools/plants/trees.py
godot --headless --path game --import && godot --path game res://src/dev_impostor.tscn && python tools/plants/impostors.py

godot --path game                                             # play from source (import first: godot --headless --path game --import)
godot --path game --headless res://tests/ride_test.tscn       # physics tests
godot --path game --headless --fixed-fps 60 res://tests/smoke_test.tscn   # every menu, machine, place, camera and weather
godot --path game --headless --fixed-fps 60 res://tests/matrix_test.tscn  # 126 rides: every machine, place, weather, day and night
godot --path game --export-release Windows ../build/win/ride.exe          # needs a display, because it compiles the shaders
```

## What is real and what is not

Real, from open data: terrain heights, streets and their names, building outlines, forest and tree cover, power line, the wide landscape on the horizon.
Filled in by rules: house fronts, roof types, yards, fences, plants inside gardens, cracks and patches in the asphalt, street furniture.

The machines follow the makers' published dimensions and performance and photographs of them. They are not made or approved by the makers.
Sur-Ron and KuKirin are trademarks of their owners.

## Sources

Map data © OpenStreetMap contributors and Overture Maps Foundation, ODbL · Copernicus DEM GLO-30 © DLR e.V. 2010–2014 and © Airbus Defence and
Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA · canopy height by Meta and World Resources Institute, CC BY 4.0 ·
ESA WorldCover 2021, CC BY 4.0 · contains modified Copernicus Sentinel data 2025 · Barlow typeface, SIL Open Font License · Godot Engine, MIT.
Photoscans from Poly Haven (polyhaven.com), CC0, by Amal Kumar, Charlotte Baglioni, Dario Barresi, Dimitrios Savva, eye-candy.xyz, James Ray Cock,
Jenelle van Heerden, Matterfield, Rico Cilliers and Rob Tuytel.
The generated map files in `game/world` are a derived database under the ODbL.
