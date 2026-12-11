#!/bin/bash
# a virtual 1920x1080 desktop on :5: openbox, a tint2 taskbar with a clock at 14:00
export DISPLAY=:5
pgrep -f "Xvfb :5" >/dev/null || { Xvfb :5 -screen 0 1920x1080x24 -nolisten tcp & sleep 2; }
xsetroot -solid "#20242c"
pgrep openbox >/dev/null || { openbox & sleep 1; }
pgrep tint2 >/dev/null || { faketime -f "@2026-12-07 14:00:00" tint2 & sleep 1; }
