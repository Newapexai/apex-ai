#!/bin/bash
# Builds the Xbox 360 version and packs it.
#   ./build.sh media      converts map, models, textures and sounds of the PC version (some minutes, once)
#   ./build.sh            shaders, default.xex, zip
# XSDK       folder of github.com/xenosworks/xsdk, built with make        (default ~/xsdk)
# TOOLCHAIN  its compiler, built with tools/toolchain/build.sh            (default ~/xsdk-gcc)
# PYTHON     Python 3 with numpy, pillow, soundfile, zstandard, meshoptimizer, and with cmake and ninja on the path
set -e
cd "$(dirname "$0")"; X=$PWD; export MEDIA=${MEDIA:-$X/Media} TMPDIR_X360=${TMPDIR_X360:-$X/build}; PY=${PYTHON:-python3}; XSDK=${XSDK:-$HOME/xsdk}; TOOLCHAIN=${TOOLCHAIN:-$HOME/xsdk-gcc}; B=$TMPDIR_X360; OUT=${OUT:-$X/../build/Durlesti-Ride-Xbox360.zip}
mkdir -p "$B" "$MEDIA"
if [ "$1" = media ]; then $PY tools/textures.py; $PY tools/world.py; $PY tools/models.py; $PY tools/assets.py; exit; fi
$PY tools/shaders.py "$B/shaders"
cmake -S . -B "$B/xex" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$XSDK/cmake/xsdk.cmake" -DXSDK_TOOLCHAIN="$TOOLCHAIN" -DCMAKE_BUILD_TYPE=Release -DGEN="$B/shaders" > "$B/cmake.txt" || { cat "$B/cmake.txt"; exit 1; }
cmake --build "$B/xex"
for f in textures.pak height.bin ground.bin chunks.bin plants.bin trees.bin propmesh.bin props.bin horizon.bin roads.bin minmax.bin surron.bin g2m.bin g4.bin rider.bin sounds.pak font.bin credits.txt; do [ -s "$MEDIA/$f" ] || { echo "$f is missing in $MEDIA: run ./build.sh media first"; exit 1; }; done
$PY - "$B/xex/ride360.xex" "$MEDIA" "$OUT" "$XSDK" "$X" <<'P'
import os, sys, zipfile
xex, media, out, sdk, x = sys.argv[1:]; top = 'Durlesti Ride/'; os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out + '.part', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    z.write(xex, top + 'default.xex'); z.writestr(top + 'readme.txt', open(x + '/readme.txt', encoding='utf-8').read().replace('\n', '\r\n'))
    notes = '\n\n'.join(open(p, encoding='utf-8').read() for p in (sdk + '/LICENSE', sdk + '/THIRD_PARTY_NOTICES.md', x + '/../game/fonts/OFL.txt')); z.writestr(top + 'licences.txt', ('xsdk, the code it carries, and the Barlow typeface\n\n' + notes).replace('\n', '\r\n'))
    for f in sorted(os.listdir(media)): z.write(os.path.join(media, f), top + 'Media/' + f)
os.replace(out + '.part', out); print(out, os.path.getsize(out) >> 20, 'MB')
P
