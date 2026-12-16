#!/bin/bash
# RW=<width> renders at that width (2880 for a sharper close-up, 1.5 rendered pixels per output pixel)
# Alt held, Tab tapped: framed on both keys (Tab 1,0 and Alt 4,2)
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys}
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8 PK_AIM_KEY=2,1)
r() {  # r <out> <atlas> <press>
  [ -f $O/$1.png ] && return
  CAM="promo/$2 0.5 0.2 0.44 58 0 105" ${SUN_SH:-/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh} $O/$1.png 64 ${RW:-1920} "${COMMON[@]}" "PK_PRESS=$3"
  echo "done $1 $(date +%T)"
}
r key_AltTab_l1 screens_layer1 "4,2:3.5"
r key_AltTab_l1_down screens_layer1 "4,2:3.5;1,0:3.5"
r key_AltTab_gimp screens_gimp "4,2:3.5"
r key_AltTab_gimp_down screens_gimp "4,2:3.5;1,0:3.5"
echo all done
