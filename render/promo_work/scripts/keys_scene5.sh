#!/bin/bash
O=/tmp/claude-0/s/228906983877/scratchpad/story/keys
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> <cam> <aim> [press]
  [ -f $O/$1.png ] && return
  CAM="$2" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=$3 ${4:+"PK_PRESS=$4"}
  echo "done $1 $(date +%T)"
}
r key_AltTab_excalidraw "promo/screens_excalidraw 0.5 0.2 0.44 58 0 105" 2,1 "4,2:3.5"
r key_AltTab_excalidraw_down "promo/screens_excalidraw 0.5 0.2 0.44 58 0 105" 2,1 "4,2:3.5;1,0:3.5"
r key_Esc_zeroad "promo/screens_zeroad 0.5 0.5 0.16 58 0 105" 0,0
r key_Ctrl1_zeroad "promo/screens_zeroad_ctrl 1.45 0.4 0.47 58 0 105" 2,0 "4,0:3.5"
r key_Ctrl1_zeroad_down "promo/screens_zeroad_ctrl 1.45 0.4 0.47 58 0 105" 2,0 "4,0:3.5;0,1:3.5"
echo all done
