#!/bin/bash
# up_all.sh: the whole recording desktop after a container restart (up.sh, then Blender,
# Firefox with the stand-in inbox and Excalidraw, Klipper)
D=/tmp/claude-0/s/228906983877/scratchpad/desk
export DISPLAY=:5
timeout 150 $D/up.sh
grep -q mail.google.com /etc/hosts || echo "127.0.0.1 mail.google.com" >> /etc/hosts
pgrep -f "python3 serve.py" >/dev/null || (cd /tmp/fakemail && setsid nohup python3 serve.py > serve.log 2>&1 < /dev/null &)
pgrep -f "blender-4.1.1-linux-x64/blender /root" >/dev/null || (cd /root/Models; setsid nohup /tmp/blender-4.1.1-linux-x64/blender /root/Models/suzanne.blend > $D/blender.log 2>&1 < /dev/null &)
pgrep -f "ff/firefox/firefox" >/dev/null || (cd /tmp; setsid nohup /tmp/ff/firefox/firefox --no-remote --profile /tmp/ffprof --width 1260 --height 740 "https://mail.google.com/mail/u/0/#inbox" "https://excalidraw.com/" > $D/firefox.log 2>&1 < /dev/null &)
sleep 30
B=$(xdotool search --onlyvisible --name "Blender 4" | head -1); echo $B > $D/bid
wmctrl -i -r $B -b remove,maximized_vert,maximized_horz; sleep 0.5
xdotool windowsize $B 1180 680; xdotool windowmove $B 368 175
X=$(xdotool search --onlyvisible --name "Mozilla Firefox" | head -1); echo $X > $D/xid
xdotool windowmove $X 328 150
[ -f /tmp/dbus.addr ] && pgrep -x klipper >/dev/null || bash /home/user/PolyKybd/render/promo_work/scripts/klipper.sh
echo "B=$B X=$X"
