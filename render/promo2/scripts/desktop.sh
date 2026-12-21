#!/bin/bash
# desktop.sh: the recording desktop (Xvfb, openbox, tint2 with the evening clock) on $DISPLAY.
# REC_SCALE=2: a 3840x2160 screen with the panel and title bars at twice the size, for the
# 4K clips (the configs in ~/.hidpi, written from the 1x ones); Qt apps then run with
# QT_SCALE_FACTOR=2 and capture with REC_SIZE=3840x2160.
# usage: source desktop.sh "<faketime clock>"
S=${REC_SCALE:-1}
REC_SIZE=$((1920 * S))x$((1080 * S)); export REC_SIZE
[ "$S" = 2 ] && [ ! -f $HOME/.hidpi/rc.xml ] && python3 "$(dirname "${BASH_SOURCE[0]}")/hidpi_configs.py"
if [ "$S" = 2 ]; then export QT_SCALE_FACTOR=2 XCURSOR_SIZE=48 XCURSOR_THEME=Adwaita; fi
pgrep -f "Xvfb $DISPLAY " >/dev/null || { Xvfb $DISPLAY -screen 0 ${REC_SIZE}x24 -nolisten tcp & sleep 2; }
if [ "$S" = 2 ]; then OBC=(--config-file $HOME/.hidpi/rc.xml); TRC=(-c $HOME/.hidpi/tint2rc); fi
pgrep -f "openbox.*$DISPLAY" >/dev/null || pgrep -x openbox >/dev/null || { openbox "${OBC[@]}" >/dev/null 2>&1 & sleep 1; }
pkill -x tint2; faketime -f "@${1:-2026-12-24 19:42:00}" tint2 "${TRC[@]}" >/dev/null 2>&1 & sleep 1
xsetroot -solid "#2a211b"
