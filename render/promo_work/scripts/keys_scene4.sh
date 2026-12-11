#!/bin/bash
O=/tmp/claude-0/s/228906983877/scratchpad/story/keys
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
at() {  # at <out> <atlas> <press>: Alt+Tab framing
  [ -f $O/$1.png ] && return
  CAM="promo/$2 0.5 0.2 0.44 58 0 105" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=2,1 "PK_PRESS=$3"
  echo "done $1 $(date +%T)"
}
esc() {  # esc <out> <atlas>
  [ -f $O/$1.png ] && return
  CAM="promo/$2 0.5 0.5 0.16 58 0 105" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=0,0
  echo "done $1 $(date +%T)"
}
at key_AltTab_blendedit screens_blender_edit_mesh "4,2:3.5"
at key_AltTab_blendedit_down screens_blender_edit_mesh "4,2:3.5;1,0:3.5"
esc key_Esc_blendedit screens_blender_edit_mesh
esc key_Esc_gmail screens_gmail
esc key_Esc_excalidraw screens_excalidraw
echo all done
