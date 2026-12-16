#!/bin/bash
O=/tmp/claude-0/s/228906983877/scratchpad/story/keys
for kv in P:6,5 N:8,2 A:2,1 K:7,3 Y:6,1; do
  k=${kv%%:*}; lab=${kv#*:}
  [ -f $O/key_$k.png ] && continue
  CAM="promo/screens_gimp 0.5 0.5 0.16 58 0 105" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/key_$k.png 64 1920 \
    "PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15 \
    "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1 \
    PK_SIDE=both PK_AIM_KEY=$lab PK_STRENGTH=0.8
  echo "done $k $(date +%T)"
done
echo all done
