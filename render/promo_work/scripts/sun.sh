#!/bin/bash
# sun.sh out.png samples width [extra env as VAR=val ...]: the sunset look, left half close-up
out=$1 smp=$2 w=$3; shift 3
cd ${REPO:-/home/user/PolyKybd}/render
env PK_SPLAY=0 PK_SPLAY_RIGHT=0 PK_COVE_RGB=0.45,0.45,0.45 PK_STRENGTH=1.6 PK_TINT=0.2,0.55,1.0 PK_STATUS=_l1 \
  PK_NO_SEEN_THROUGH=1 PK_NO_GLOSS_LIGHTS=1 PK_RASTER=0.86,1 PK_DENT=0.3,2.5 PK_WINDOW_BOARD_SHADOW=0 \
  PK_DAY_WORLD=0.12 PK_LIGHT=0.1 PK_COVE_ENERGY=0.05 \
  "PK_WINDOW=-70,12,9,2.5,0.5,0.4,0.6;12,16,3,2.0,0.5" "PK_WINDOW_PANES=2,2,0.09,0.03,1.5;0" PK_WINDOW_FLOOR_GAIN=2.5 \
  "PK_WINDOW_RGB=1.0,0.5,0.2" "PK_PROPS=1,-0.31,0.5,0.2,0.3,0,block;1,1.37,0.5,0.2,0.3,0,block" \
  PK_RGB=360,228 PK_RGB_STUDIO=1 PK_EMIT=10 PK_GLOW=6 PK_LED=0 \
  "$@" ${BLENDER_BIN:-/tmp/blender-4.1.1-linux-x64/blender} -b out/hero.blend --python closeup_view.py -- "$out" "$smp" "$w" \
  ${CAM:-promo/screens_layer1 0.45 0.55 1.0 70 0 105} > "${out%.png}.log" 2>&1
ls "$out"; grep -A5 Traceback "${out%.png}.log" | head
