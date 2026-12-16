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
# the marker only when every output is there (sharp78_server.sh publishes on it)
missing=0
for t in cake web web_S gimp gmail zeroad emoji; do for f in off.png uv.exr id.exr; do
  [ -s $OUT/tiles/$t/$f ] || { echo "MISSING tiles/$t/$f"; missing=1; }; done; done
for k in key_AltTab_l1 key_AltTab_l1_down key_AltTab_gimp key_AltTab_gimp_down key_midi key_midi_o2 key_midi_o2_8_2 \
         key_midi_o2_6_2 key_midi_o2_6_3 key_midi_o2_7_4 key_midi_o2_6_5 key_midi_o2_7_5 key_midi_o2_6_6 key_midi_o2_7_6 key_midi_o2_7_7; do
  [ -s $OUT/keys_hi/$k.png ] || { echo "MISSING keys_hi/$k.png"; missing=1; }; done
for p in uv id base ambient w c1 s1; do [ -s $OUT/layers_2560/$p.exr ] || { echo "MISSING layers_2560/$p.exr"; missing=1; }; done
[ $missing = 0 ] || { echo "renders incomplete: rerun to resume" >&2; exit 1; }
date +"SHARP78 DONE %T"
