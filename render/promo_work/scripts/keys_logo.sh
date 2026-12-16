#!/bin/bash
# The end: the PolyKybd mark alone on the ESC display, the rest of the board dark
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_logo}
mkdir -p $O
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
# FY 0.61 (was 0.72): the mark sat 9% of the frame low; RW=2880 for the sharp end shot
CAM="promo/screens_logo 0.5 ${FY:-0.61} 0.1 58 0 105" ${SUN_SH:-/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh} $O/key_logo.png 64 ${RW:-1920} "${COMMON[@]}" PK_AIM_KEY=0,0
echo "all done"
