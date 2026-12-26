# Performance

**No frame rate in this document, because none was measured on a graphics card.** The game was built on a computer without one, where the picture is
calculated by the processor. Times from there say nothing about a GTX 1660 Ti. What can be counted exactly is the amount of work per frame, the memory
and the processor time of the simulation. For the frame rate of a real computer, use *Settings → Graphics → Run the benchmark*.

## Work per frame

All passes together (picture, depth and shadows), counted by the engine at 45 km/h, sun low at 18:00.

| Quality | Ring road: triangles | Draw calls | Forest track: triangles | Draw calls | Video memory |
|---|---|---|---|---|---|
| Extreme | 2.62 M | 1317 | 3.79 M | 1210 | 786 MB |
| Ultra | 2.22 M | 1184 | 3.33 M | 1131 | 788 MB |
| High | 1.85 M | 1017 | 2.82 M | 1002 | 779 MB |
| Medium | 1.45 M | 781 | 2.15 M | 866 | 745 MB |
| Low | 1.19 M | 654 | 1.81 M | 715 | 730 MB |

The forest track is the heaviest place on the map. The streets in Chișinău need 2.0 to 3.4 M triangles and about 1000 to 1240 draw calls on Extreme.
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
