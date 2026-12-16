#!/bin/bash
# Runs INSIDE the polykybd-render image (see sharp78_server.sh): the v78 sharp renders into
# render/out/sharp78/: tiles/ (day_tiles.sh), keys_hi/ (2880-wide close-ups) and
# layers_2560/ (the night top view's layers WITH their own uv/id maps, so they need
# nothing from the other machine). Resumes: finished files are skipped.
set -u
# docker run --user leaves HOME at /, which Blender cannot write to
{ [ -n "${HOME:-}" ] && [ -w "$HOME" ]; } || export HOME=$(mktemp -d /tmp/home.XXXXXX)
export REPO=/work/PolyKybd BLENDER_BIN=blender BLENDER_DIR=/opt/blender-4.1.1-linux-x64
P=$REPO/render/promo_work/scripts
OUT=$REPO/render/out/sharp78
export SUN_SH=$P/sun.sh
mkdir -p $OUT/tiles $OUT/keys_hi $OUT/layers_2560
cd $REPO/render
date +"start %T"
T=$OUT/tiles bash $P/day_tiles.sh
for t in $OUT/tiles/*/; do [ -f $t/off.png ] || echo "MISSING ${t}off.png"; done
echo "2,2" > $OUT/tiles/web_S/press.txt
O=$OUT/keys_hi RW=2880 bash $P/keys_alttab.sh
O=$OUT/keys_hi RW=2880 ONLY_REST=1 bash $P/keys_midi.sh
O=$OUT/keys_hi RW=2880 bash $P/keys_midi_oct2.sh
O=$OUT/layers_2560 LRW=2560 PASSES="uv id base ambient w c1 s1" bash $P/layers.sh
date +"SHARP78 DONE %T"
