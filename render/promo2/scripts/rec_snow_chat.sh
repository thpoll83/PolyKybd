#!/bin/bash
# records promo2 clip snow_chat (6 s): term_snow.sh in xterm on the :5 desktop, evening clock
export DISPLAY=${DISPLAY:-:5}
OUT=${OUT:-/tmp/claude-0/s/228906983877/scratchpad/v2/clips}; mkdir -p $OUT
HERE=$(cd "$(dirname "$0")" && pwd)
source "$HERE/desktop.sh" "2026-12-24 19:42:00"     # REC_SCALE=2: the 4K desktop
LC_ALL=C.UTF-8 LANG=C.UTF-8 xterm -u8 -fa "DejaVu Sans Mono" -fs $((15 * S + S / 2)) -bg "#16181d" -fg "#d6d6d6" -geometry 96x18+$((260 * S))+$((300 * S)) -T "assistant" -e bash "$HERE/term_snow.sh" & XT=$!
sleep 1.5
W=$(xdotool search --sync --onlyvisible --name assistant | head -1); xdotool windowactivate --sync $W
ffmpeg -loglevel error -y -f x11grab -framerate 30 -video_size $REC_SIZE -draw_mouse 0 -i $DISPLAY -t 6.5 \
  -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p $OUT/snow_chat.mp4 &
REC=$!; sleep 0.4; xdotool type --window $W g; wait $REC
pkill -f term_snow.sh; kill $XT 2>/dev/null
echo $OUT/snow_chat.mp4
