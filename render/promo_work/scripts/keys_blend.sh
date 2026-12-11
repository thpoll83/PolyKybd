#!/bin/bash
# scene 3 stills: Tab in GIMP (up/down), ESC with the GIMP and the Blender mark, Tab in Blender (up/down)
O=/tmp/claude-0/s/228906983877/scratchpad/story/keys
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> <atlas> <label> [press]
  [ -f $O/$1.png ] && return
  CAM="promo/$2 0.5 0.5 0.16 58 0 105" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=$3 ${4:+"PK_PRESS=$3:3.5"}
  echo "done $1 $(date +%T)"
}
r key_Tab_gimp screens_gimp 1,0
r key_Tab_gimp_down screens_gimp 1,0 1
r key_Esc_gimp screens_gimp 0,0
r key_Esc_blender screens_blender_object 0,0
r key_Tab_blender screens_blender_object 1,0
r key_Tab_blender_down screens_blender_object 1,0 1
echo all done
