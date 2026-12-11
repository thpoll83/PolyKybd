#!/bin/bash
# up.sh: the recording desktop after a container restart: :5 with openbox, tint2, the
# wallpaper and Breeze cursor, the file manager on KStars data, GIMP (1100x630 at 412,264)
D=/tmp/claude-0/s/228906983877/scratchpad/desk
export DISPLAY=:5
setsid bash $D/start.sh > $D/start.log 2>&1 < /dev/null
hsetroot -fill /tmp/claude-0/s/228906983877/scratchpad/wallpaper/wall.jpg
printf "Xcursor.theme: breeze_cursors\nXcursor.size: 24\n" | xrdb -merge
pgrep -x pcmanfm >/dev/null || (cd /tmp; setsid nohup sudo -u demo env DISPLAY=:5 HOME=/home/demo XDG_RUNTIME_DIR=/tmp/xdg-demo \
    pcmanfm /tmp/Projects/kstars/kstars/data > $D/pcm.log 2>&1 &)
pgrep -f "gimp -n" >/dev/null || (cd /tmp; setsid nohup gimp -n /tmp/Pictures/galaxy-ngc4302.xcf > $D/gimp.log 2>&1 &)
until xdotool search --onlyvisible --class "gimp" >/dev/null 2>&1 && xdotool search --onlyvisible --name "^data$" >/dev/null 2>&1; do sleep 1; done
sleep 3
G=$(xdotool search --onlyvisible --class "gimp" | head -1); F=$(xdotool search --onlyvisible --name "^data$" | head -1)
echo $G > $D/gid; echo $F > $D/fid
xdotool windowsize $G 1100 630; xdotool windowmove $G 410 200
xdotool windowactivate --sync $G; xdotool mousemove 1300 600; xdotool key shift+ctrl+j
xdotool windowactivate --sync $F
echo "G=$G F=$F"
