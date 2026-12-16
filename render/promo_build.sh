#!/bin/bash
# The promo video ("Every key is a screen"), end to end.
#
#   render/promo_build.sh [light width] [samples] [out dir]
#
# Defaults: 2560 256 render/out/promo_<width>. Run it from the PolyKybd checkout with
# PolyKybdHost (main) and qmk_firmware (PolyKybd) beside it, and polykybd-docs too for
# the glyph-script animation (the layout render/docker/ mounts; README "The promo video").
# It RESUMES: a layer already on disk is not rendered again.
#
#   1. board_L1.json: layer 1's keys (board_layer.py)
#   2. layers/: eden_view.py's night top view at <light width>; maps/: its uv / id maps at
#      1.5 x that width, so the zoomed shots stay sharp
#   3. idle/: the close-up passes of the idle loop and idle.mp4 (idle_gif.py)
#   4. promo_prep.py: every frame's keycap screens; promo_comp.py: the video
#
# Recorded desktop clips go in render/promo_clips/<clip>.mp4 (the ids are in
# promo_prep.py); a missing clip shows a card that names it.
#
# Environment: BLENDER (Blender 4.1, default blender on PATH), HOSTPY (Python with numpy,
# Pillow, openpyxl, fonttools), PK_GPU (OPTIX | CUDA | HIP | ONEAPI), SCENE.
set -euo pipefail
cd "$(dirname "$0")/.."
WIDTH=${1:-2560}; SAMPLES=${2:-256}; OUT=$(realpath -m "${3:-render/out/promo_${WIDTH}}")
MAPS_W=$(( WIDTH * 3 / 2 ))
BLENDER=${BLENDER:-blender}
BLENDER_BIN=$(readlink -f "$(command -v "$BLENDER")")
BPY=$(ls "$(dirname "$BLENDER_BIN")"/4.1/python/bin/python3.* 2>/dev/null | head -1)
[ -x "$BPY" ] || { echo "Blender 4.1's bundled Python not found beside $BLENDER_BIN" >&2; exit 2; }
if [ -z "${HOSTPY:-}" ]; then
    HOSTPY=../PolyKybdHost/.venv/bin/python
    [ -x "$HOSTPY" ] || HOSTPY=python3
fi
case "$HOSTPY" in */*) HOSTPY=$(realpath -m "$HOSTPY") ;; esac   # the music step runs from render/
SCENE=${SCENE:-render/out/hero.blend}
[ -f "$SCENE" ] || { echo "no scene at $SCENE (render/README.md: blender_scene.py builds it)" >&2; exit 2; }
mkdir -p "$OUT/layers" "$OUT/maps" "$OUT/idle"
say() { echo "$(date +%T) $*"; }

say "1/4 layer 1's keys"
[ -f "$OUT/board_L1.json" ] || PYTHONPATH=../PolyKybdHost QT_QPA_PLATFORM=offscreen \
    "$HOSTPY" render/board_layer.py _L1 "$OUT/board_L1.json"

say "2/4 the night top view: layers at $WIDTH px, maps at $MAPS_W px, $SAMPLES samples"
(
export PK_EMIT=6000 PK_GLOW=15 PK_FLEX=1,0.15 PK_HIDE_ROLES="diffuser resin" \
  PK_PROFILE=stepped PK_DENT=0.3,2.5 PK_CASE_GLOW=80 PK_POWER_LED=0.15 PK_CASE_LEDS=30 \
  PK_INDICATOR_HAZE=200 PK_HAZE_RADIUS=0.02 PK_INDICATOR_RADIUS=0.006 PK_LOOK="AgX - High Contrast" \
  PK_ELEV=65 PK_SPLAY=0 PK_SPLAY_RIGHT=0 PK_GAP=38.5 PK_FLOOR=0.02,0.45
for p in base ambient w c1 s1; do
    [ -f "$OUT/layers/$p.exr" ] || "$BLENDER" -b "$SCENE" --python render/eden_view.py -- \
        "$OUT/layers/$p.exr" "$SAMPLES" "$WIDTH" "$p" > "$OUT/layers/$p.log" 2>&1
    say "   $p"
done
for p in uv id; do
    [ -f "$OUT/maps/$p.exr" ] || "$BLENDER" -b "$SCENE" --python render/eden_view.py -- \
        "$OUT/maps/$p.exr" 1 "$MAPS_W" "$p" > "$OUT/maps/$p.log" 2>&1
    say "   $p"
done
)

say "3/4 the idle loop's close-up passes"
(
IDLE=(PK_CHIP=1 PK_RASTER=0.70,keep PK_CHIP_FADE=4 PK_EDGE_AT=0.35,0.55 PK_EDGE_GAIN=1.60 PK_CHIP_AT=9.0,9.8
      PK_CHIP_GLOW=0.015 PK_SPLAY=0 PK_BLOOM=0.5,-0.2 PK_RGB_EASE=0.15 PK_WORLD=0.1 PK_RGB=360,228 PK_EMIT=10
      PK_GLOW=6 PK_FLEX=1,0.15 PK_LED=0 PK_POWER_LED=0.15 "PK_LOOK=AgX - High Contrast" PK_STATUS=_l1
      PK_TINT=0.0,0.2,1.0)
CAM=(screens_idle_photo 0.45 0.58 0.10 81 0 29)
I="$OUT/idle"
cd render
[ -f "$I/lit.png" ] || env "${IDLE[@]}" PK_STRENGTH=1.6 "$BLENDER" -b "../$SCENE" --python closeup_view.py -- "$I/lit.png" "$SAMPLES" 1920 "${CAM[@]}" > "$I/lit.log" 2>&1
[ -f "$I/off.png" ] || env "${IDLE[@]}" PK_STRENGTH=0 "$BLENDER" -b "../$SCENE" --python closeup_view.py -- "$I/off.png" "$SAMPLES" 1920 "${CAM[@]}" > "$I/off.log" 2>&1
[ -f "$I/dark.png" ] || env "${IDLE[@]}" PK_STRENGTH=0 PK_EMIT=0 PK_GLOW=0 PK_LED=0 "$BLENDER" -b "../$SCENE" --python closeup_view.py -- "$I/dark.png" "$SAMPLES" 1920 "${CAM[@]}" > "$I/dark.log" 2>&1
for m in uv id; do
    [ -f "$I/$m.exr" ] || env "${IDLE[@]}" PK_STRENGTH=1.6 PK_MAP=$m "$BLENDER" -b "../$SCENE" --python closeup_view.py -- "$I/$m.exr" 1 1920 "${CAM[@]}" > "$I/$m.log" 2>&1
done
echo screens_idle_photo > "$I/atlas.txt"
rm -f "$I"/*.blend "$I"/*.blend1
[ -f "$I/idle.mp4" ] || "$BPY" idle_gif.py "$I" "$I/idle.mp4" 30 1920 > "$I/idle_gif.log" 2>&1
)

say "4/4 the screens, the music and the video"
PK_SKIP_LLD_CHECK=1 QT_QPA_PLATFORM=offscreen PYTHONPATH=../PolyKybdHost \
    "$HOSTPY" render/promo_prep.py "$OUT/prep" "$OUT/board_L1.json"
# the music bed promo_prep.py's soundtrack plays (audio/music/bed.wav, not in git): the
# sampled bed, then the Winter recording over it (render/README.md "The promo video")
TOTAL=$("$HOSTPY" -c "import json; p = json.load(open('$OUT/prep/plan.json')); print(int(len(p['frames']) / p['fps'] * 10) / 10)")
(cd render && PK_FINALE=organ "$HOSTPY" audio/music/make_bed_sf.py "$OUT/prep/sounds.json" "$OUT/bedsf.wav" "$TOTAL" mix \
    && PK_FINALE=organ "$HOSTPY" audio/music/make_bed_winter.py "$OUT/prep/sounds.json" \
        audio/music/recordings/vivaldi_winter_mvt1_usaf_band.ogg "$OUT/bedsf.wav" audio/music/bed.wav "$TOTAL")
PK_MAPS="$OUT/maps" PK_IDLE="${PK_IDLE:-$OUT/idle/idle.mp4}" \
    "$BPY" render/promo_comp.py "$OUT/prep" "$OUT/layers" "$OUT/promo_${WIDTH}.mp4"
say "done: $OUT/promo_${WIDTH}.mp4"
