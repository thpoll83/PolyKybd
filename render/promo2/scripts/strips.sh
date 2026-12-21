#!/bin/bash
# strips.sh <out dir>: the 7680 board view in four horizontal strips (each 1080 rows plus 135
# rows of overlap, about 15 min and 7 GB), each in <out>/s<k>, then stitch_strips.py joins
# their passes into <out>. A strip already rendered is skipped, so a rerun resumes.
F=${1:?out dir}; H=$(cd "$(dirname "$0")" && pwd)
for k in 0 1 2 3; do
  [ -f $F/s$k/Combined_legends0001.exr ] && continue
  B=$(python3 -c "k=$k; print(f'0,{max(0, k/4 - 1/32)},1,{min(1, (k+1)/4 + 1/32)}')")
  rm -rf $F/s$k; VIEW_W=7680 NO_MAPS=1 $H/final_view.sh $F/s$k PK_BORDER=$B || exit 1
  [ -f $F/s$k/Combined_legends0001.exr ] || { echo "strip $k failed"; exit 1; }
done
/tmp/blender-4.1.1-linux-x64/4.1/python/bin/python3.11 $H/../stitch_strips.py $F 4320 4
