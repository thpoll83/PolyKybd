#!/bin/bash
# fire.sh out.png samples width [VAR=val ...]: the fireside look, both halves
out=$1 smp=$2 w=$3; shift 3
cd "$(dirname "$0")/../.."
env PK_SPLAY=0 PK_SPLAY_RIGHT=0 PK_SIDE=both PK_STRENGTH=1.2 PK_TINT=0.2,0.55,1.0 PK_STATUS=_l1 \
  PK_NO_SEEN_THROUGH=1 PK_NO_GLOSS_LIGHTS=1 PK_RASTER=0.86,1 PK_DENT=0.3,2.5 PK_WINDOW_BOARD_SHADOW=1 \
  PK_DAY_WORLD=0.02 PK_COVE_RGB=0.12,0.09,0.07 PK_COVE_ENERGY=0.02 PK_WINDOW_PANES=0 PK_PROPS= \
  PK_LED=0 \
  "$@" /tmp/blender-4.1.1-linux-x64/blender -b out/hero.blend --python closeup_view.py -- "$out" "$smp" "$w" \
  ${CAM:-promo/screens_layer1 0.5 0.5 0.7 65 0 50} > "${out%.png}.log" 2>&1
ls "$out"; grep -A5 Traceback "${out%.png}.log" | head
