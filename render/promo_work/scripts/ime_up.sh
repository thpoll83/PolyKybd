#!/bin/bash
# ibus with the Hangul engine on the recording desktop, and Firefox restarted to use it
# (after up_all.sh: Klipper's dbus-launch session is in /tmp/dbus.env)
D=/tmp/claude-0/s/228906983877/scratchpad/desk
export DISPLAY=:5
. /tmp/dbus.env
pgrep -x ibus-daemon >/dev/null || ibus-daemon -drx 2>>$D/ibus.log
sleep 4
ibus engine hangul
pkill -f "ff/firefox/firefox"; sleep 2
(cd /tmp; GTK_IM_MODULE=ibus XMODIFIERS=@im=ibus QT_IM_MODULE=ibus setsid nohup /tmp/ff/firefox/firefox --no-remote --profile /tmp/ffprof --width 1260 --height 740 "https://mail.google.com/mail/u/0/#inbox" "https://excalidraw.com/" > $D/firefox.log 2>&1 < /dev/null &)
sleep 12
X=$(xdotool search --onlyvisible --name "Mozilla Firefox" | head -1); echo $X > $D/xid; xdotool windowmove $X 328 150
echo "engine: $(ibus engine)"
