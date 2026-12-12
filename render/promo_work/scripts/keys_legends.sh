#!/bin/bash
# Re-render every close-up that shows Esc, Ctrl or Alt after the legend change
# (Esc in the 19px mid face, Ctrl and Alt as words), plus the plain "1" press for 0 A.D.
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_new}
mkdir -p $O
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> <cam> <aim> [press]
  [ -f $O/$1.png ] && return
  CAM="$2" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=$3 ${4:+"PK_PRESS=$4"}
  echo "done $1 $(date +%T)"
}
at() { r $1 "promo/$2 0.5 0.2 0.44 58 0 105" 2,1 "4,2:3.5"; r ${1}_down "promo/$2 0.5 0.2 0.44 58 0 105" 2,1 "4,2:3.5;1,0:3.5"; }
esc() { r $1 "promo/$2 0.5 0.5 0.16 58 0 105" 0,0; }
at key_AltTab_l1 screens_l1
esc key_Esc_gimp screens_gimp
at key_AltTab_gimp screens_gimp
esc key_Esc_blender screens_blender_object
at key_AltTab_blendedit screens_blender_edit_mesh
esc key_Esc_blendedit screens_blender_edit_mesh
esc key_Esc_gmail screens_gmail
esc key_Esc_excalidraw screens_excalidraw
at key_AltTab_excalidraw screens_excalidraw
r key_1_zeroad "promo/screens_zeroad 0.5 0.5 0.16 58 0 105" 0,1
r key_1_zeroad_down "promo/screens_zeroad 0.5 0.5 0.16 58 0 105" 0,1 "0,1:3.5"
at key_AltTab_zeroad screens_zeroad
r key_SuperV "promo/screens_kde_hints 0.5 0.6 0.42 58 0 105" 3,3 "4,1:3.5"
r key_SuperV_down "promo/screens_kde_hints 0.5 0.6 0.42 58 0 105" 3,3 "4,1:3.5;3,5:3.5"
at key_AltTab_gmail screens_gmail
r key_IntlE "promo/screens_intl_e 0.5 0.4 0.47 58 0 105" 2,3 "4,3:3.5"
r key_IntlE_down "promo/screens_intl_e 0.5 0.4 0.47 58 0 105" 2,3 "4,3:3.5;0,2:3.5"
echo all done
