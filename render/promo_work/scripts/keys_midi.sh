#!/bin/bash
# RW=<width> renders at that width (2880 for a sharper close-up, 1.5 rendered pixels per output pixel)
# The MIDI close-ups: the right half on the MIDI layer (screens_layer8), at rest and with
# each note key of the Für Elise and Spring phrases pressed (its display inverted, the key down)
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_midi}
mkdir -p $O
CAMM=${CAMM:-"promo/screens_layer8 0.5 0.45 0.42 58 0 105"}
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> [press]
  [ -f $O/$1.png ] && return
  CAM="$CAMM" ${SUN_SH:-/tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh} $O/$1.png 64 ${RW:-1920} "${COMMON[@]}" PK_AIM_KEY=7,4 ${2:+"PK_PRESS=$2"}
  echo "done $1 $(date +%T)"
}
r key_midi
[ -n "$ONLY_REST" ] && exit 0
# 6,5 (C#5): the Spring phrase in A major; 6,2 6,3 7,7 (A♭4 B♭4 F5): the Winter continuation
for k in 7,6 6,6 7,3 7,5 7,4 7,2 6,5 6,2 6,3 7,7; do r key_midi_${k/,/_} "$k:3.5"; done
echo all done
