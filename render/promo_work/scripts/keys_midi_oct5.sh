#!/bin/bash
# The MIDI close-ups after OCT 5 (MI_OC4, matrix 8,5) is pressed: the same camera as
# keys_midi.sh, the legends of render/textures/promo/screens_layer8_oct5 (the firmware's
# MIDI legends at octave index 6). OCT 5 pressed, the layer at rest, and each note key of
# the Winter continuation pressed.
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_midi}
mkdir -p $O
CAMM="promo/screens_layer8_oct5 0.5 0.45 0.42 58 0 105"
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> [press]
  [ -f $O/$1.png ] && return
  CAM="$CAMM" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=7,4 ${2:+"PK_PRESS=$2"}
  echo "done $1 $(date +%T)"
}
r key_midi_o5_8_5 "8,5:3.5"
r key_midi_o5
for k in 6,2 6,3 7,4 6,5 6,6 7,6 7,7; do r key_midi_o5_${k/,/_} "$k:3.5"; done
echo all done
