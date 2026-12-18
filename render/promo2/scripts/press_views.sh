#!/bin/bash
# the four held-key views of the second promo: final_view.sh with a quarter of the keys held
# 3.5 mm down, by (row, column) parity, so a held key's neighbours are all up. promo2_comp.py
# takes a held key from its class's view. usage: press_views.sh <out dir>  (P00 P01 P10 P11)
O=${1:?out dir}
H=$(cd "$(dirname "$0")" && pwd)
cd "$H/../.."
for cls in 00 01 10 11; do
  P=$(python3 -c "
import json; j=json.load(open('textures/promo/screens_layer1.json'))
print(';'.join(f'{l}:3.5' for l in j['keys'] if ''.join(str(int(v) % 2) for v in l.split(','))=='$cls'))")
  $H/final_view.sh $O/P$cls "PK_PRESS=$P" PK_PRESS_INVERT=0
done
