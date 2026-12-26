# Performance

**No frame rate in this document, because none was measured on a graphics card.** The game was built on a computer without one, where the picture is
calculated by the processor. Times from there say nothing about a GTX 1660 Ti. What can be counted exactly is the amount of work per frame, the memory
and the processor time of the simulation. For the frame rate of a real computer, use *Settings → Graphics → Run the benchmark*.

## Work per frame

All passes together (picture, depth and shadows), counted by the engine at 45 km/h, sun low at 18:00.

| Quality | Ring road: triangles | Draw calls | Forest track: triangles | Draw calls | Video memory |
|---|---|---|---|---|---|
| Extreme | 2.60 M | 1316 | 3.80 M | 1264 | 789 MB |
| Ultra | 2.15 M | 1151 | 3.34 M | 1166 | 788 MB |
| High | 1.72 M | 955 | 2.81 M | 1027 | 785 MB |
| Medium | 1.41 M | 794 | 2.21 M | 843 | 746 MB |
| Low | 1.24 M | 692 | 1.83 M | 757 | 737 MB |

The forest track is the heaviest place on the map. The main street in Chișinău needs 2.9 to 3.1 M triangles and about 1050 to 1180 draw calls on Extreme.
Video memory was counted at 640 × 360. At 1920 × 1080 the picture buffers add to it.

## Processor and memory

| | Value | How |
|---|---|---|
| Physics step, 120 per second | 0.05 to 0.09 ms | on the build computer |
| Main memory after 15 minutes and 4.5 km | 527 MB, not growing | without a picture |

## What keeps the work small

- FSR 2 calculates the picture at 77 % of the width and height on Extreme and enlarges it. *Automatic resolution* lowers this further when the frame rate drops.
- Trees have three visible detail levels and a flat picture in the distance. Their shadows use solid leaf shapes instead of transparent ones, which
  made the slowest view 17 times faster on the build computer.
- Machines and rider cast shadows with separate, lighter shapes.
- Terrain has distance-dependent detail, ground maps are loaded in tiles around the rider, and houses hide what is behind them.
- Reflections on the road are only calculated while it is wet, and volumetric fog only while there is some.

## Counting again

`count` after the play command prints the cost of every part of the picture:

```bash
godot --path game --fixed-fps 60 --resolution 640x360 -- play=3,surron,5,0,18,0,/tmp/out.png,4 count
```
