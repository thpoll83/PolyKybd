#!/bin/bash
# build4k.sh <work dir> [part ...]: the second promo at 3840x2160, built in parts, then joined.
#
# <work dir> holds what promo2_comp.py reads for the 1080p build (assets.npz, bed_clair.wav,
# bedtest/clair_notes.json) plus the 4K inputs:
#   clips4k/              the desktop clips recorded at REC_SCALE=2 (3840x2160)
#   look/F4K7             the 3840 board view (final_view.sh)
#   look/F8K              the 7680 board view (strips.sh), for the close shots
#   look/press_patches7.npz  press patches built on the 3840 view (repeated 2x2 on the 7680 one)
# Parts go to <work dir>/out4k/<part>.mp4. Each is written to <part>.tmp.mp4 and renamed only
# when its frame count is right, so a rerun skips finished parts and redoes a cut-off one.
# With no part names it builds every missing part, then joins them with the music into
# <work dir>/out4k/promo2_4k.mp4. "join" alone runs only the join.
#
# Measured on 4 CPUs and 15 GB: the 7680 view needs about 11.3 GB and 14-15 s per frame, so
# run those parts alone; a 3840 part needs about 5 GB and 2-4 s per frame (two fit side by
# side; never beside a Blender render). Each part is cut to stay under about 90 min, so a
# 2 h task limit or a container restart loses at most one part.
V=${1:?work dir}; shift; O=$V/out4k; mkdir -p $O
PY=/tmp/blender-4.1.1-linux-x64/4.1/python/bin/python3.11
H=$(cd "$(dirname "$0")" && pwd)
PARTS=(p0a p0b p1 p2 p3 p4 p5 p6a p6a2 p6b p6c p7)
declare -A A B VIEW
while read n a b v; do A[$n]=$a; B[$n]=$b; VIEW[$n]=$v; done <<'P'
p0a 0 510 lo
p0b 510 1020 lo
p1 1020 1188 lo
p2 1188 1590 hi
p3 1590 1737 lo
p4 1737 1992 hi
p5 1992 2457 lo
p6a 2457 2632 hi
p6a2 2632 2810 hi
p6b 2810 2986 hi
p6c 2986 3162 hi
p7 3162 3600 lo
P
# MIDI 0-1020, assistant clip, snow (hi), Settings clip, legends grow (hi), macro editor,
# greetings (hi, four parts), ending and end card

join() {
  : > $O/list.txt
  for p in "${PARTS[@]}"; do
    [ -f $O/$p.mp4 ] || { echo "missing $p"; return 1; }
    echo "file '$O/$p.mp4'" >> $O/list.txt
  done
  ffmpeg -v error -y -f concat -safe 0 -i $O/list.txt -i $V/bed_clair.wav -map 0:v -map 1:a \
    -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart $O/promo2_4k.mp4 || return 1
  ffprobe -v error -count_packets -select_streams v \
    -show_entries stream=nb_read_packets,width,height -of csv=p=0 $O/promo2_4k.mp4
}

[ "$1" = join ] && { join; exit; }
ALL=0; [ $# -eq 0 ] && { set -- "${PARTS[@]}"; ALL=1; }
cd $H/../..
for n in "$@"; do
  [ -n "${A[$n]}" ] || { echo "no part $n"; exit 1; }
  [ -f $O/$n.mp4 ] && { echo "$n exists"; continue; }
  if [ ${VIEW[$n]} = hi ]; then VW=$V/look/F8K; else VW=$V/look/F4K7; fi
  PK_SCALE=2 PK_RANGE=${A[$n]},${B[$n]} PK_PRESSES=$V/look/press_patches7.npz nice -n 5 $PY promo2_comp.py \
    $VW $VW/M $V/assets.npz $V/clips4k $V/bedtest/clair_notes.json $V/bed_clair.wav $O/$n.tmp.mp4 > $O/$n.log 2>&1 \
    && [ "$(ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames -of csv=p=0 $O/$n.tmp.mp4)" = $((${B[$n]} - ${A[$n]})) ] \
    && mv $O/$n.tmp.mp4 $O/$n.mp4 && echo "$n done" || { echo "$n FAILED (see $O/$n.log)"; exit 1; }
done
if [ $ALL = 1 ]; then join; fi
