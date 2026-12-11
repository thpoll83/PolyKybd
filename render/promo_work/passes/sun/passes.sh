#!/bin/bash
# the sunset look's passes for the promo, both halves, camera at 58 degrees
L=/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh
O=/tmp/claude-0/s/228906983877/scratchpad/story/sun
export CAM="promo/screens_layer1 0.5 0.5 0.7 58 0 50"
SUN=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
     "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1 PK_SIDE=both)
[ -f $O/cal/lit.png ] || $L $O/cal/lit.png 24 960 "${SUN[@]}"
[ -f $O/cal/off.png ] || $L $O/cal/off.png 24 960 "${SUN[@]}" PK_STRENGTH=0 PK_STATUS_STRENGTH=0
for m in uv id; do [ -f $O/cal/$m.exr ] || $L $O/cal/$m.exr 1 960 "${SUN[@]}" PK_MAP=$m PK_RGB= PK_EMIT= PK_GLOW=0; done
echo cal done $(date +%T)
[ -f $O/off.png ] || $L $O/off.png 64 2560 "${SUN[@]}" PK_STRENGTH=0 PK_STATUS_STRENGTH=0
for m in uv id; do [ -f $O/$m.exr ] || $L $O/$m.exr 1 2560 "${SUN[@]}" PK_MAP=$m PK_RGB= PK_EMIT= PK_GLOW=0; done
echo all done $(date +%T)
