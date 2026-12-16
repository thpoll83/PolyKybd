#!/bin/bash
# The promo video ("Every key is a screen") from this repo, end to end:
#
#   SC=<scratch folder> bash render/promo_work/scripts/build_promo.sh [out.mp4]
#
# Run it from the PolyKybd checkout, with PolyKybdHost and qmk_firmware beside it.
# 1. copies promo_work's clips, stills and board passes into the scratch layout
#    (README "Restore and render")
# 2. uses the sharp set when it is there (render/out/sharp78 or $SC/story: tiles/,
#    keys_hi/, layers_2560/ from sharp78_server.sh, about 30 min on a 32-core machine);
#    without it the zoomed overlay shots, the close-ups and the end shot come out softer
# 3. promo_prep.py, the music beds (organ finale, the chosen start), promo_comp.py
#    (RANGE=first,last: only those frames, for a check)
#
# Tools (env overrides): HOSTPY a Python with PyQt5 and PolyKybdHost's requirements;
# MUSICPY a Python with numpy and mido (plus fluidsynth, fluid-soundfont-gm and ffmpeg on
# PATH); BLENDERPY Blender 4.1's bundled Python with Pillow (render/docker/Dockerfile).
# The polykybd-render image has all three (MUSICPY defaults to its /opt/hostpy): docker run
# ... --entrypoint bash polykybd-render render/promo_work/scripts/build_promo.sh, with
# HOSTPY=/opt/hostpy/bin/python.
set -euo pipefail
: "${SC:?set SC to a scratch folder}"
SC=$(realpath -m "$SC")                              # the script changes into render/ below
REPO=$(pwd); W=$REPO/render/promo_work; S=$SC/story; D=$SC/desk
OUT=$(realpath -m "${1:-$SC/promo.mp4}")
HOSTPY=${HOSTPY:-../PolyKybdHost/.venv/bin/python}
case "$HOSTPY" in */*) HOSTPY=$(realpath -m "$HOSTPY") ;; esac
case "${MUSICPY:-}" in */*) MUSICPY=$(realpath -m "$MUSICPY") ;; esac
MUSICPY=${MUSICPY:-$([ -x /opt/hostpy/bin/python ] && echo /opt/hostpy/bin/python || echo python3)}
BLENDERPY=${BLENDERPY:-/opt/blender-4.1.1-linux-x64/4.1/python/bin/python3.11}
mkdir -p $S/keys $S/sun_hi $D/slots
[ -d $REPO/../PolyKybdHost ] && [ -d $REPO/../qmk_firmware ] || { echo "PolyKybdHost and qmk_firmware must sit beside PolyKybd" >&2; exit 1; }

# 1. the inputs kept in the repo
cp -n $W/clips/*.mp4 $D/slots/
cp -n $W/stills/*.jpg $S/keys/
cp -rn $W/passes/layers $W/passes/layers_hi $W/passes/sun $S/
cp -n $W/board_L1.json $S/
# the 5120 px day view: its base image (a JPG under the .png name; PIL reads it by content)
# and the whole-board maps at that size
cp -n $W/stills/sun_hi_off.jpg $S/sun_hi/off.png
ln -sf ../sun/uv.exr $S/sun_hi/uv.exr; ln -sf ../sun/id.exr $S/sun_hi/id.exr

# 2. the sharp set, if rendered
for d in $REPO/render/out/sharp78 $S; do
  [ -d $d/tiles ] && [ "$d" != "$S" ] && cp -rn $d/tiles $d/keys_hi $d/layers_2560 $S/ 2>/dev/null || true
done
STILLS=$S/keys
if ls $S/keys_hi/*.png > /dev/null 2>&1; then           # the 2880 close-ups over the 1920 ones
  mkdir -p $S/keys_all; ln -sf $S/keys/* $S/keys_all/; ln -sf $S/keys_hi/*.png $S/keys_all/
  rm -f $S/keys_all/key_logo.png                       # the re-aimed mark (stills/key_logo.jpg)
  STILLS=$S/keys_all
fi
TILES=$(ls -d $S/tiles/*/ 2>/dev/null | sed 's#/$##' | while read t; do [ -f $t/off.png ] && printf '%s;' $t; done || true)
NIGHT=$S/layers MAPS=$S/layers_hi NSS=2
[ -f $S/layers_2560/s1.exr ] && [ -f $S/layers_2560/uv.exr ] && { NIGHT=$S/layers_2560; MAPS=$S/layers_2560; NSS=1; }
echo "sharp tiles: ${TILES:-none}; night view: $NIGHT"

# 3. prep, music, video
PK_INTRO=2 PK_SKIP_LLD_CHECK=1 QT_QPA_PLATFORM=offscreen PYTHONPATH=../PolyKybdHost \
  $HOSTPY render/promo_prep.py $S/prep $S/board_L1.json
cd render
TOTAL=$($MUSICPY -c "import json; p = json.load(open('$S/prep/plan.json')); print(int(len(p['frames']) / p['fps'] * 10) / 10)")
PK_FINALE=organ $MUSICPY audio/music/make_bed_sf.py $S/prep/sounds.json $SC/bedsf.wav $TOTAL mix
PK_FINALE=organ $MUSICPY audio/music/make_bed_winter.py $S/prep/sounds.json \
  audio/music/recordings/vivaldi_winter_mvt1_usaf_band.ogg $SC/bedsf.wav audio/music/bed.wav $TOTAL
cd $REPO
NF=$($BLENDERPY -c "import json; print(len(json.load(open('$S/prep/plan.json'))['frames']))")
PK_HUD=0 PK_NIGHT_SS=$NSS PK_DAY_TILES="$TILES" PK_DAY_SS=1 PK_IDLE=$W/clips/idle_loop.mp4 \
  PK_GLYPH_GIF=$W/glyph_scripts_promo.gif PK_DAY=$S/sun_hi PK_DAY_RGB=0.350,0.688,0.945 \
  PK_STILLS=$STILLS PK_RANGE=${RANGE:-0,$NF} PK_MAPS=$MAPS PK_CLIPS=$D/slots \
  $BLENDERPY render/promo_comp.py $S/prep $NIGHT "$OUT"
echo "done: $OUT"
