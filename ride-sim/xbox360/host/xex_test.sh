#!/bin/bash
# Runs the finished default.xex on a PC: xex_run.c is a pretend console around Unicorn's PowerPC. It finds what stops the real program at the start, wrong
# addresses, wrong commands for the graphics chip and missing files. xenos.c draws the pictures as the chip would, compare.c checks them against the shaders' source.
# It says nothing about speed, and two things on the real chip are beyond it: which cache still holds old data, and three shader engines working side by side.
# Only a console proves that a console runs it.
#   host/xex_test.sh         everything, about five minutes on four cores
#   host/xex_test.sh start   what can go wrong at the start: TV outputs, missing files, a stopped chip, a crash
#   host/xex_test.sh ride    four rides through menus, places, machines, night and rain (a minute)
#   host/xex_test.sh look    a picture out of each of eight rides, drawn by the compiled shaders and by OpenGL from their source (three minutes); needs EGL
# Build first (../build.sh, same variables). UNICORN: the folder of Python's package unicorn 2 (pip install unicorn); found by itself if PYTHON has it.
cd "$(dirname "$0")/.."; X=$PWD; B=${TMPDIR_X360:-$X/build}; M=${MEDIA:-$X/Media}; SDK=${XSDK:-$HOME/xsdk}; G=${TOOLCHAIN:-$HOME/xsdk-gcc}; PY=${PYTHON:-python3}; T=$B/test/xex; what=${1:-all}
U=${UNICORN:-$($PY -c 'import os, unicorn; print(os.path.dirname(unicorn.__file__))')} || exit 1
mkdir -p "$T"; gcc -O3 -march=native -fopenmp -w -I"$U/include" -o "$T/xex_run" host/xex_run.c "$U"/lib/libunicorn.so.2 -Wl,-rpath,"$U/lib" -lm -lpthread || exit 1
$PY -I host/xex_open.py "$B/xex/ride360.xex" "$B/xex/ride360" "$SDK/imports/imports.txt" "$T" || exit 1; "$G/bin/powerpc-xsdk-elf-nm" -n "$B/xex/ride360" | grep -iE ' [tdbr] ' > "$T/symbols"
# folder NAME [setting=value ...]: a fresh folder of the game with these settings
folder() { rm -rf "${T:?}/$1"; mkdir -p "$T/$1"; cp "$B/xex/ride360.xex" "$T/$1/default.xex"; [ "$1" = nomedia ] || ln -s "$M" "$T/$1/Media"; $PY -I - "$T/$1/settings.bin" "${@:2}" <<'P'
import struct, sys
names = "fov stabil shake lens grain steer vol v_motor v_tyres v_wind v_world rumble hour hud_scale edge mount machine paint weather clock changing horizon drops blur invert assist drain mph hud hud_speed hud_battery hud_street hud_map hud_fps seen_help".split()
v = dict(zip(names, [118, .35, 1, .75, .5, 1, .85, 1, 1, .9, .9, .8, 17.2, 1, .05, 0, 0, 0, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 0, 0, 0])); v.update((k, float(x)) for k, x in (a.split("=") for a in sys.argv[2:]))
open(sys.argv[1], "wb").write(struct.pack(">2I15f20i6f", 0x52444C31, 172, *[v[k] for k in names[:15]], *[int(v[k]) for k in names[15:]], *[0] * 6))
P
}
run() { n=$1; shift; "$T/xex_run" "$T/image" "$T/imports" "$T/symbols" "$T/$n" "$@" > "$T/$n.txt" 2>&1; echo $? > "$T/$n.exit"; }
bad=0
# say NAME WANTED: no problem found, and the log has the wanted line
say() { r=good; [ "$(cat "$T/$1.exit")" = 0 ] && ! grep -q PROBLEM "$T/$1.txt" && grep -qE "$2" "$T/$1.txt" || { r="BAD, see $T/$1.txt"; bad=1; }; printf '%-10s %s: %s\n' "$1" "$r" "$(grep -E '^[0-9]+ problems' "$T/$1.txt" | tail -1)"; }
if [ $what = all ] || [ $what = start ]; then
	for n in crash hang nomedia i1080 i480 p480 p1080 small; do folder $n; done
	(run nomedia frames=60 real=40; run crash frames=60 crash=12 real=40; run hang frames=600 hang=60 seconds=60 scale=1 real=40) & (run i1080 frames=60 w=1920 h=1080 interlaced=1 real=50) & (run i480 frames=60 w=640 h=480 interlaced=1 wide=0 real=50) & (run p480 frames=60 w=640 h=480 wide=0 real=50) & wait
	(run p1080 frames=60 w=1920 h=1080 real=50) & (run small frames=60 less=64 real=50) & wait
	say nomedia 'STOP: The file Media/font.bin is missing'; say crash 'STOP: A fault in the program'; say hang 'STOP: The (graphics chip|display) stopped'; for n in i1080 i480 p480 p1080 small; do say $n 'log .*: Sky'; done
fi
if [ $what = all ] || [ $what = ride ]; then
	A=1000 B_=2000 dn=2 up=1; go="3:$A,5:0,8:$A,10:0"; folder street; folder city machine=1 hour=23 weather=5 hud_map=1 hud_fps=1; folder forest machine=2 weather=4 mount=2 hour=10 blur=2; folder ring paint=1 mount=3 weather=0 hour=22.5
	run street real=62 frames=2000 "pad=3:10,4:0,6:$dn,7:0,9:$A,10:0,12:$dn,13:0,15:$A,16:0,18:$B_,19:0,21:$up,22:0,24:$A,25:0,28:$A,29:0,32:0:255,70:$B_:255,110:0:120:0:15000,125:0:0:255,135:8000,137:0:200,145:4000:255,147:0:255:0:-20000,170:200,172:10,174:0,176:$dn,178:0,180:$A,182:0" &
	run city real=62 frames=2000 guide=90 "pad=3:$A,4:0,6:$dn,7:0,9:$A,10:0,14:0:255,60:1:200,62:0:200:0:20000,80:0:0:255,90:100:200,110:20,112:0:255" &
	run forest real=62 frames=2000 "pad=3:$A,4:0,6:$dn,7:0,8:$dn,9:0,10:$dn,11:0,13:$A,14:0,18:0:255,60:$B_:255,90:0:255:0:-9000,110:8000,112:0:200" &
	run ring real=62 frames=2000 "pad=3:$A,4:0,6:$dn,7:0,8:$dn,9:0,10:$dn,11:0,12:$dn,13:0,14:$dn,15:0,17:$A,18:0,22:0:255,70:1,72:0:255:0:12000,100:0:0:255" & wait
	for n in street city forest ring; do say $n 'ready after'; grep -E "ready after" "$T/$n.txt" | tail -1 | cut -c1-100; done
	cat "$T"/{street,city,forest,ring}/default.log | sed -n 's/^chip: //p' | sort -u > "$T/used"; sed -n '/shader_rows\[\]/,$s/^\t{ "\([a-z_]*\)".*/\1/p' "$B/shaders/shader_table.h" | sort > "$T/all"; echo "$(wc -l < "$T/used") of $(wc -l < "$T/all") shaders used; not: $(comm -13 "$T/used" "$T/all" | tr '\n' ' ')"
fi
if [ $what = all ] || [ $what = look ]; then
	sed -n '/^#define BUILD_A/,/^};/p' src/gfx.h > "$T/layouts.h"; gcc -O3 -march=native -fopenmp -w -DLAYOUTS="\"$T/layouts.h\"" -o "$T/compare" host/compare.c -lEGL -lGL -lm || exit 1; export OMP_NUM_THREADS=1; rm -f "$T"/l?.pic* "$T"/l?.names
	# to N: through the menu to the Nth place, then full gas
	to() { local p="3:1000,4:0,6:2,7:0" t=8 i; for ((i = 0; i < $1; i++)); do p="$p,$t:2,$((t + 1)):0"; t=$((t + 2)); done; echo "$p,$t:1000,$((t + 1)):0,$((t + 6)):0:255"; }
	# picture NAME WHICH PAD [setting=value ...]
	picture() { local n=$1 w=$2 p=$3; shift 3; folder $n seen_help=1 "$@"; run $n real=300 frames=2000 "$w" "file=$T/$n.pic" "pad=$p" held=$([ $n = l8 ] && echo 20 || echo 0); $PY -I host/frame_names.py "$T/$n.pic.frame" "$B/xex/ride360_shaders.h" > "$T/$n.names" && "$T/compare" "$T/$n.pic.frame" "$T/$n.names" "$B/shaders" "$T/$n" > "$T/$n.cmp" 2>&1 || echo "SOMETHING DIFFERS" >> "$T/$n.cmp"; }
	picture l1 shot=100 "$(to 0)" weather=1 hour=13 & picture l2 first=terrain_road_w+30 "$(to 4)" machine=2 weather=4 hour=15 & picture l3 first=terrain_road_n+30 "$(to 4)" weather=0 hour=23 mount=2 & picture l4 shot=100 "$(to 2)" machine=2 weather=4 hour=10 mount=2 & wait
	picture l5 shot=100 "$(to 0)" machine=1 weather=5 hour=23 & picture l6 first=puff+4 "$(to 5)" machine=1 hour=12 mount=3 & picture l7 first=d_tree 0:0 & picture l8 shot=100 "3:1000,5:0,8:1000,10:0,14:0:255" hud_map=1 & wait
	for n in l1 l2 l3 l4 l5 l6 l7 l8; do say $n 'picture .* drawn: .* 0 not-a-numbers'; grep -q 'both the same' "$T/$n.cmp" && ! grep -q DIFFERS "$T/$n.cmp" || { bad=1; echo "           BAD, see $T/$n.cmp and ${n}_*_diff.ppm beside it"; grep DIFFERS "$T/$n.cmp" | head -4; }; done
	grep -q 'coarse depth off' "$T/l8.txt" || { bad=1; echo "           BAD: BACK, held while loading, did nothing"; }
	awk '{ print $1, $3 }' "$T"/l?.names | sort -u > "$T/drawn"; $PY -I - "$B/xex/ride360_shaders.h" "$T/drawn" <<'P'
import re, sys
every = {(str(int(m[2] == 'frag')), m[1]) for m in re.finditer(r'(\w+)_(vert|frag)_container\[', open(sys.argv[1]).read())}; seen = {tuple(l.split()) for l in open(sys.argv[2])}
print(f"{len(every & seen)} of {len(every)} programs compared; not: {' '.join(sorted(n for k, n in every - seen))}")
P
fi
[ $bad = 0 ] && echo "ALL GOOD" || { echo "SOMETHING FAILED"; exit 1; }
