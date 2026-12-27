# Durlești Ride for the Xbox 360

The riding simulator rewritten in C for the Xbox 360, with the map, machines, surfaces and sounds of the PC version. It is built with
[xsdk](https://github.com/xenosworks/xsdk), a free SDK without any Microsoft material. The result is `default.xex` with a folder `Media`. It is not
signed by Microsoft, so it only starts on a modded console (RGH or JTAG). How to start and play it: [readme.txt](readme.txt).

| Folder | Content |
|---|---|
| `src/` | The game. Only `plat_x360.c` and `gfx_x360.c` know the console |
| `shaders/` | Shaders in GLSL; `tools/shaders.py` makes the variants |
| `tools/` | Turns the files in `../game` into `Media/`: big-endian, DXT textures, thinned models |
| `host/` | Tests on a PC: the same game with OpenGL, or adding up everything it would send to the graphics chip; and a pretend console that runs the finished `default.xex` |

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
file's machine code with its own kernel, display, sound, controller and a checker for the graphics chip's commands. It draws nothing.

The console stays the real test. Version 1.1 has not run on one yet. `default.log` next to `default.xex` names every step of the start and every
shader the first time the chip has finished with it, so the last line shows where a stop happened.

## What is known about speed, and what is not

**The frame rate has not been measured on a console.** The target is 30 pictures a second, 33 ms each, at 1280 × 720. What was done instead: count
the pixels every shader fills in a picture, compile the shaders with xsdk, and work out the time with the speeds xsdk's authors measured on a console.

| Picture | Pixels | Vertices, at most |
|---|---|---|
| Village street, wheelie | 11 ms | 3 ms |
| Follow camera | 13 ms | 3 ms |
| City street | 15 ms | 3 ms |
| Forest | 12 ms | 2 ms |
| Village, heavy rain | 14 ms | 3 ms |
| City, heavy rain at night | 20 ms | 3 ms |

Shadow maps and the processor's share come on top and are not fully counted. If the chip needs more than 31 ms, the game makes the 3D picture smaller,
then thins the plants. Every 20 seconds it writes the pictures per second, the chip's and the processor's time into `default.log`.

Memory, counted: textures 173 MB, vertices 82 MB, the rest up to 80 MB, of the console's 512 MB.
