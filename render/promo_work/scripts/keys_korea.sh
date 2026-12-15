#!/bin/bash
# The Gmail language scene: the language key, the language menu (America, Asia, Korea's
# flag), the first two Korean keys, and one close-up per other language
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/keys_korea}
mkdir -p $O
COMMON=("PK_WINDOW=-70,18,18,1.0,0.5,0.55,0.55" "PK_WINDOW_PANES=3,2,0.11,0.03,1.5,0.06" PK_PROPS= PK_DAY_WORLD=0.2 PK_LIGHT=0.15
  "PK_WINDOW_RGB=1.0,0.42,0.12" PK_WINDOW_FLOOR_GAIN=1.5 PK_COVE_RGB=0.08,0.08,0.08 PK_COVE_ENERGY=0.05 PK_WINDOW_BOARD_SHADOW=1
  PK_SIDE=both PK_STRENGTH=0.8)
r() {  # r <out> <cam> <aim> [press]
  [ -f $O/$1.png ] && return
  CAM="$2" /tmp/claude-0/s/228906983877/scratchpad/sunset/sun.sh $O/$1.png 64 1920 "${COMMON[@]}" PK_AIM_KEY=$3 ${4:+"PK_PRESS=$4"}
  echo "done $1 $(date +%T)"
}
r key_lang "promo/screens_l1 0.5 0.5 0.16 58 0 105" 9,0
r key_lang_down "promo/screens_l1 0.5 0.5 0.16 58 0 105" 9,0 "9,0:3.5"
MENU="0.5 0.5 0.55 58 0 105"
r key_menu_am "promo/screens_menu_am $MENU" 1,3
r key_menu_am_down "promo/screens_menu_am $MENU" 1,3 "0,5:3.5"
r key_menu_asia "promo/screens_menu_asia $MENU" 1,3
r key_menu_asia_down "promo/screens_menu_asia $MENU" 1,3 "2,3:3.5"
r key_ko_d "promo/screens_ko_KR 0.5 0.5 0.25 58 0 105" 2,3
r key_ko_d_down "promo/screens_ko_KR 0.5 0.5 0.25 58 0 105" 2,3 "2,3:3.5"
r key_ko_k "promo/screens_ko_KR 0.5 0.5 0.25 58 0 105" 7,3
r key_ko_k_down "promo/screens_ko_KR 0.5 0.5 0.25 58 0 105" 7,3 "7,3:3.5"
L="0.5 0.45 0.4 58 0 105"
r key_lang_el "promo/screens_el_GR $L" 7,3
r key_lang_ja "promo/screens_ja_JP $L" 2,3
r key_lang_hi "promo/screens_hi_IN $L" 7,3
r key_lang_mi "promo/screens_mi_NZ $L" 2,2
r key_lang_th "promo/screens_th_TH $L" 2,2
r key_lang_iu "promo/screens_iu_CA $L" 7,3
r key_lang_en "promo/screens_l1 $L" 2,2
echo all done
