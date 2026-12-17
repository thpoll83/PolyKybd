#!/bin/bash
# records promo2 clip card_macros (11 s): a holiday card in Mousepad, each greeting typed
# in one burst the way a macro key sends it (printable ASCII only, as macros are), the
# same :5 evening desktop as snow_chat
export DISPLAY=:5
OUT=${OUT:-/tmp/claude-0/s/228906983877/scratchpad/v2/clips}; mkdir -p $OUT
pgrep -f "Xvfb :5" >/dev/null || { Xvfb :5 -screen 0 1920x1080x24 -nolisten tcp & sleep 2; }
pgrep -x openbox >/dev/null || { openbox >/dev/null 2>&1 & sleep 1; }
pkill -x tint2; faketime -f "@2026-12-24 19:47:00" tint2 >/dev/null 2>&1 & sleep 1
xsetroot -solid "#2a211b"
pkill -x xterm; pkill -x mousepad; sleep 0.5
# as the plain user `poly` (useradd -m poly; xhost +SI:localuser:poly): no root warning, a
# home-folder title, and the font from ~poly/.config/glib-2.0/settings/keyfile (keyfile backend)
F="/home/poly/Christmas card.txt"; printf 'Dear family,\n\n' > "$F"; chown poly:poly "$F"
mkdir -p /tmp/xdg-poly; chown poly:poly /tmp/xdg-poly; chmod 700 /tmp/xdg-poly
runuser -u poly -- env DISPLAY=:5 HOME=/home/poly XDG_RUNTIME_DIR=/tmp/xdg-poly GSETTINGS_BACKEND=keyfile \
  mousepad "$F" >/dev/null 2>&1 &
W=$(xdotool search --sync --onlyvisible --class mousepad | head -1)
xdotool windowsize $W 1100 640 windowmove $W 410 200; xdotool windowactivate --sync $W
xdotool key ctrl+End; sleep 1
ffmpeg -loglevel error -y -f x11grab -framerate 30 -video_size 1920x1080 -draw_mouse 0 -i :5 -t 11 \
  -c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p $OUT/card_macros.mp4 &
REC=$!; sleep 0.8
for g in "Merry Christmas!" "Frohe Weihnachten!" "Feliz Navidad!" "Buon Natale!" "God Jul!" "Vrolijk kerstfeest!"; do
  xdotool type --delay 9 "$g"; xdotool key Return; sleep 1.45
done
wait $REC
echo $OUT/card_macros.mp4
