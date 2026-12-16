#!/bin/bash
# The taskbar clock turning 15:00, recorded on a desktop at 3x (5760x3240, tint2rc_3x: the
# panel and its fonts 3x) so the close crop is only scaled 2x, not 6x: the bottom-right
# 960x540, the clock turning at frame 29 of 57 as the 1x clip did.
D=/tmp/claude-0/s/228906983877/scratchpad/desk
S=$(dirname "$0")
export DISPLAY=:6
pgrep -f "Xvfb :6" >/dev/null || { Xvfb :6 -screen 0 5760x3240x24 -nolisten tcp & sleep 2; }
hsetroot -fill $S/wallpaper.jpg
pgrep -x openbox >/dev/null || { openbox & sleep 1.5; }
cd /tmp; faketime -f "@2026-12-07 14:59:57" tint2 -c $S/tint2rc_3x & T=$!; sleep 1.5
ffmpeg -loglevel error -y -f x11grab -framerate 30 -video_size 960x540 -draw_mouse 0 -i :6+4800,2700 -t 3.5 \
  -c:v libx264 -crf 12 -pix_fmt yuv420p $D/clips/clock_raw3x.mp4
kill $T
# the frame where the clock turns (44 here) - 29 = the first frame kept
ffmpeg -loglevel error -y -i $D/clips/clock_raw3x.mp4 -vf "trim=start_frame=15:end_frame=72,setpts=PTS-STARTPTS,scale=1920:1080:flags=lanczos" \
  -c:v libx264 -crf 16 -pix_fmt yuv420p $D/slots/clock_jump.mp4
