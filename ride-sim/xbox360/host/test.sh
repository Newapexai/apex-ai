#!/bin/bash
# Tests on a PC. Needs gcc, powerpc-linux-gnu-gcc, qemu-ppc and a Media folder (../build.sh media).
#   host/test.sh             riding physics and wheelies, then three rides on this PC and on an emulated PowerPC: every sum must agree
#   host/test.sh check       the same game built to stop at memory errors, then at races between threads
#   host/test.sh play STEP.. draws a ride with the PC's OpenGL (steps: top of play.c), pictures and sound in build/test/play
set -e
cd "$(dirname "$0")/../src"; X=$(cd .. && pwd); B=${TMPDIR_X360:-$X/build}/test; export MEDIA=${MEDIA:-$X/Media}; G=$B/shaders; PY=${PYTHON:-python3}; mkdir -p "$B"
$PY ../tools/shaders.py "$G"
GAME="base.c plat.c pak.c ground.c roads.c chunks.c plants.c props.c ride.c bike.c sky.c cam.c fx.c scene.c ui.c sound.c main.c ../host/plat_host.c ../host/play.c"; F="-std=gnu17 -O2 -g -ffp-contract=off -Wno-misleading-indentation -I$G"
if [ "$1" = play ]; then shift; gcc $F -o "$B/play_gl" $GAME ../host/gfx_gl.c -lEGL -lGL -lm -lpthread; mkdir -p "$B/play"; SAVES=$B/play SHADER_DIR=$G exec "$B/play_gl" "$B/play" "$@"; fi
if [ "$1" = check ]; then
	for k in address,undefined thread; do
		gcc -std=gnu17 -g -O1 -Wno-misleading-indentation -I"$G" -fsanitize=$k -fno-omit-frame-pointer -o "$B/check" $GAME ../host/gfx_sum.c -lm -lpthread; mkdir -p "$B/c1" "$B/c2"; rm -f "$B"/c?/settings.bin; export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1
		SAVES=$B/c1 SUMS=$B/c1/sums.txt "$B/check" "$B/c1" 5 2,A 5 2,A 5 60,rt=1,B 60,rt=.5,w=5,hour=23 2,Y 6 2,Y 6 2,Y 40,rt=1,lx=.6 40,K 20,rt=1,X 2,S 5 2,U 5 2,A 5@end > "$B/c1/log.txt" 2>&1 & a=$!
		SAVES=$B/c2 SUMS=$B/c2/sums.txt "$B/check" "$B/c2" 5 2,D 5 2,A 6 2,D 5 2,D 5 2,A 6 2,B 6 2,U 5 2,A 5 7,D 3 7,D 3 7,D 2,A 5 60,rt=1,w=6,hour=1 30,rt=1,B,U@end > "$B/c2/log.txt" 2>&1 & b=$!
		wait $a && wait $b && echo "$k: nothing found" || { echo "$k: see $B/c1/log.txt and $B/c2/log.txt"; exit 1; }
	done; exit
fi
gcc -std=gnu17 -O2 -DWHEELIES -o "$B/ride" ../host/ride_test.c ride.c base.c -lm
gcc $F -DNO_CREW -o "$B/pc" $GAME ../host/gfx_sum.c -lm -lpthread & powerpc-linux-gnu-gcc $F -DNO_CREW -static -o "$B/ppc" $GAME ../host/gfx_sum.c -lm -lpthread & wait
bad=0; "$B/ride" > "$B/ride.txt" || bad=1; tail -1 "$B/ride.txt"
one() { n=$1; shift; mkdir -p "$B/$n.pc" "$B/$n.ppc"; rm -f "$B/$n".*/settings.bin; for k in pc ppc; do r=; [ $k = ppc ] && r=qemu-ppc; SAVES=$B/$n.$k SUMS=$B/$n.$k/sums.txt timeout 300 $r "$B/$k" "$B/$n.$k" "$@" > "$B/$n.$k/log.txt" 2>&1 & done; wait; echo "== $n"; $PY ../host/same.py "$B/$n.pc" "$B/$n.ppc"; }
one street 5 2,A 5 2,A 5 40,rt=1,B 30,rt=.5 3,w=5,hour=23@end > "$B/1.txt" 2>&1 & a=$!
one city 5 2,A 5 7,D 2,A 5 40,rt=1 20,rt=.5,w=4,hour=22@end > "$B/2.txt" 2>&1 & b=$!
wait $a || bad=1; wait $b || bad=1; one forest 5 2,D 5 2,A 6 2,D 5 2,A 6 2,B 6 2,U 5 2,A 5 7,D 3 7,D 3 7,D 2,A 5 40,rt=1 20,rt=1,B@end > "$B/3.txt" 2>&1 || bad=1
cat "$B/1.txt" "$B/2.txt" "$B/3.txt"; [ $bad = 0 ] && echo "ALL GOOD" || { echo "SOMETHING FAILED"; exit 1; }
