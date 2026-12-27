# Durlești Ride for the Xbox 360

The riding simulator rewritten in C for the Xbox 360, with the map, machines, surfaces and sounds of the PC version. It is built with
[xsdk](https://github.com/xenosworks/xsdk), a free SDK without any Microsoft material. The result is `default.xex` with a folder `Media`. It is not
signed by Microsoft, so it only starts on a modded console (RGH or JTAG). How to start and play it: [readme.txt](readme.txt).

| Folder | Content |
|---|---|
| `src/` | The game. Only `plat_x360.c` and `gfx_x360.c` know the console |
| `shaders/` | Shaders in GLSL; `tools/shaders.py` makes the variants |
| `tools/` | Turns the files in `../game` into `Media/`: big-endian, DXT textures, thinned models |
| `host/` | Tests on a PC: the same game with OpenGL, or adding up everything it would send to the graphics chip; and a pretend console, graphics chip included, that runs the finished `default.xex` |

## Build

```bash
XSDK=~/xsdk TOOLCHAIN=~/xsdk-gcc ./build.sh media     # converts the PC version's files, some minutes, once
XSDK=~/xsdk TOOLCHAIN=~/xsdk-gcc ./build.sh           # ../build/Durlesti-Ride-Xbox360.zip
```

## Test

```bash
host/test.sh          # riding physics and wheelies; three rides on this PC and on an emulated big-endian PowerPC must give the same sums
host/test.sh check    # memory errors and races between threads
host/xex_test.sh      # runs the finished default.xex itself; needs `pip install unicorn` (GPL 2, a test tool, not part of the game)
host/test.sh play 5 2,A 5 2,A 5 60,rt=1@street     # a scripted ride with pictures and sound
```

`host/xex_test.sh` exists because version 1.0 passed the other two and still went back to the dashboard on the first real console: a limit in
`gfx_x360.c`, which they don't run, stopped it at its first shader, and the message screen failed as well. The pretend console runs the real
file's machine code with its own kernel, display, sound, controller and a checker for the graphics chip's commands.

Version 1.1 then started and rode on the console, with a broken picture. So the pretend console got a graphics chip too, `host/xenos.c`: it runs the
compiled shader programs and draws what the chip would. `host/compare.c` takes the same picture's data, draws it with OpenGL from the shaders' source
and says which shader differs. `host/xex_test.sh look` does that for eight rides. It shows three of the five faults of version 1.1. (`shot=` and `file=` of `host/xex_run.c`
save any picture, `xenos` draws it again and lists its draws.)

What the model can't show: a cache on the chip that still holds old data, and the three shader engines working side by side. Two faults of 1.1 were of that kind.
Versions 1.2 and 1.3 ran on the console without those, but wrong posts and black bands still flashed, and stopped when the ground was hidden. The ground's corner
program read its heights from a texture. With a few of those reads made to fail, the model draws the same posts. Since 1.4 the processor works the corners out
(`net_run()` in `src/ground.c`). The console stays the real test, and version 1.4 has not run on one yet. If something is still wrong there,
Settings, "Test: hide" leaves out one kind of thing after another until the fault goes with it. `default.log` next to `default.xex` names every step of the start and every
shader the first time the chip has finished with it, so the last line shows where a stop happened.

## What xsdk needs from the game

- No textures in vertex programs. xsdk allows them, but see above; `tools/shaders.py` stops at one.
- Each group of four numbers, and of three places of vertices, only once between two draws (`ready()` and `send()` in `gfx_x360.c`). xsdk writes a group at each call,
  so a mesh and its list of places are streams 0 and 3, which are not in one group.
- `gpu_wrote` after every write to memory the chip reads, the per-picture ring included.
- `gl_VertexIndex` counts from a constant that the caller must set, just after the instance constant (`ready()` in `gfx_x360.c`).
- `length`, `distance` and `normalize` of a `vec2` also count the register's other two numbers. `tools/shaders.py` puts its own in their place.
- The coarse depth test works only for widths of whole 160s. Without it the chip shades every hidden pixel.

## What is known about speed, and what is not

**The frame rate has not been measured on a console.** The target is 30 pictures a second, 33 ms each, at 1280 × 720. The table of times that stood
here for versions 1.0 and 1.1 was too low: it left out the pixels that are hidden or see-through, and the chip shades those as well. What is counted
now, on the model of the chip, is the shader steps of one picture:

| Picture | 1.1, 1216 wide | 1.2, 1120 wide |
|---|---|---|
| City street, noon | 312 million | 139 million |
| Ring road | 305 million | 142 million |
| Forest, rain | 671 million | 178 million |

The chip's published limit is 24 000 million steps a second. How much of it a real picture reaches is not known. Shadow maps, corners, textures and the processor's
share come on top. If the chip needs more than 31 ms, the game makes the 3D picture smaller, down to 800 × 448, then thins the plants. Every 20 seconds it writes the
pictures per second, the chip's and the processor's time into `default.log`.

Memory, counted: textures 173 MB, vertices 82 MB, the rest up to 80 MB, of the console's 512 MB.
