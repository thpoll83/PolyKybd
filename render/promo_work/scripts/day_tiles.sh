#!/bin/bash
# Sharp day-view tiles for the zoomed overlay shots: each tile renders only the box its
# shot shows (PK_BORDER, fractions of the main day view, from promo_comp.py PK_ZOOM_DUMP
# plus 0.01 of margin) at a full-frame width that gives 1.5 output pixels per rendered
# pixel (2880 / box width). The maps come out at twice that (2x2 per pixel), so the
# compositor can draw the OLED pixel grid. promo_comp.py PK_DAY_TILES picks them up.
L=${SUN_SH:-/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh}
T=${T:-/tmp/claude-0/s/228906983877/scratchpad/story/tiles}
export CAM="promo/screens_layer1 0.5 0.5 0.7 58 0 50"
SUN=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
     "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1 PK_SIDE=both)
# name  x0 y0 x1 y1 (the shot's box)  [extra env]
TILES=(
  "cake 0.121 0.309 0.411 0.600"
  "web 0.127 0.413 0.291 0.577"
  "web_S 0.127 0.413 0.291 0.577 PK_PRESS=2,2:3.5 PK_PRESS_INVERT=0"
  "gimp 0.109 0.320 0.391 0.602"
  "gmail 0.138 0.331 0.360 0.554"
  "zeroad 0.142 0.289 0.394 0.542"
  "emoji 0.097 0.239 0.444 0.613"
)
args() {  # args <x0> <y0> <x1> <y1>: "Wf border" for the box
  python3 -c "
import sys, math
x0, y0, x1, y1 = map(float, sys.argv[1:5])
wf = int(math.ceil(2880 / (x1 - x0) / 16) * 16)
p = 0.01
print(wf, ','.join(f'{v:.4f}' for v in (max(0, x0 - p), max(0, y0 - p), min(1, x1 + p), min(1, y1 + p))))" "$@"
}
pass=${1:-all}
for t in "${TILES[@]}"; do
  set -- $t; name=$1; read wf border < <(args $2 $3 $4 $5); shift 5; extra=("$@")
  O=$T/$name; mkdir -p $O; echo "$border $wf" > $O/box.txt
  if [ "$pass" != off ]; then
    for m in uv id; do [ -f $O/$m.exr ] || $L $O/$m.exr 1 $wf "${SUN[@]}" "${extra[@]}" PK_MAP=$m PK_RGB= PK_EMIT= PK_GLOW=0 PK_BORDER=$border; done
  fi
  if [ "$pass" != maps ]; then
    [ -f $O/off.png ] || $L $O/off.png 64 $wf "${SUN[@]}" "${extra[@]}" PK_STRENGTH=0 PK_STATUS_STRENGTH=0 PK_BORDER=$border
  fi
  echo "$name $(date +%T)"
done
echo all done $(date +%T)
