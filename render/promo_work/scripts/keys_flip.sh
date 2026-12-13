#!/bin/bash
# The overlay change inside the key close-up: S under GIMP's overlay (then key_S_blender),
# E under Blender's object mode (then key_E_blendedit), at the same framing
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_flip}
mkdir -p $O
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() { [ -f $O/$1.png ] && return; CAM="$2" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=$3; echo "done $1 $(date +%T)"; }
r key_S_gimp "promo/screens_gimp 0.5 0.5 0.16 58 0 105" 2,2
r key_E_blender "promo/screens_blender_object 0.5 0.5 0.16 58 0 105" 1,3
echo all done
