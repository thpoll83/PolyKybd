#!/bin/bash
# the 5120 day view with S (2,2) held down 3.5 mm, for the Gmail star press in the overview
L=/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh
O=/tmp/claude-0/s/228906983877/scratchpad/story/sun_hi_S
export CAM="promo/screens_layer1 0.5 0.5 0.7 58 0 50"
SUN=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
     "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1 PK_SIDE=both
     "PK_PRESS=2,2:3.5" PK_PRESS_INVERT=0)
for m in uv id; do [ -f $O/$m.exr ] || $L $O/$m.exr 1 5120 "${SUN[@]}" PK_MAP=$m PK_RGB= PK_EMIT= PK_GLOW=0; echo "$m $(date +%T)"; done
# only the region around S (the Gmail overview's framing and more), pasted into sun_hi/off.png:
# a short render that survives the container's restarts
[ -f $O/off_crop.png ] || $L $O/off_crop.png 64 5120 "${SUN[@]}" PK_STRENGTH=0 PK_STATUS_STRENGTH=0 PK_BORDER=0.05,0.25,0.40,0.72
echo all done $(date +%T)
