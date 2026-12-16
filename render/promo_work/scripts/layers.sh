#!/bin/bash
# Preview-quality layers of the Eden night top view (README "The Eden intro video"), 1280 wide
# (LRW=2560 O=<dir> PASSES="base ambient w c1 s1": the sharper set for the end shot, its
# EXRs at 5120 as the layers_hi maps; promo_comp.py PK_NIGHT_SS=1).
set -e
O=${O:-/tmp/claude-0/s/228906983877/scratchpad/story/layers}
cd ${REPO:-/home/user/PolyKybd}
export PATH="${BLENDER_DIR:-/tmp/blender-4.1.1-linux-x64}:$PATH"
export PK_EMIT=6000 PK_GLOW=15 PK_FLEX=1,0.15 PK_HIDE_ROLES="diffuser resin" \
  PK_PROFILE=stepped PK_DENT=0.3,2.5 PK_CASE_GLOW=80 PK_POWER_LED=0.15 PK_CASE_LEDS=30 \
  PK_INDICATOR_HAZE=200 PK_HAZE_RADIUS=0.02 PK_INDICATOR_RADIUS=0.006 PK_LOOK="AgX - High Contrast" \
  PK_ELEV=65 PK_SPLAY=0 PK_SPLAY_RIGHT=0 PK_GAP=38.5 PK_FLOOR=0.02,0.45
for p in ${PASSES:-uv id base ambient w c1 s1}; do
  [ -f $O/$p.exr ] || blender -b render/out/hero.blend --python render/eden_view.py -- $O/$p.exr 96 ${LRW:-1280} $p > $O/$p.log 2>&1
  echo "$p $(date +%T)"
done
