export DISPLAY=:5
D=/tmp/claude-0/s/228906983877/scratchpad/desk
rec() {  # rec <id> <seconds>: record the screen in the background
    ffmpeg -loglevel error -y -f x11grab -framerate 30 -video_size 1920x1080 -draw_mouse 1 -i :5 \
        -t "$2" -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p "$D/clips/$1.mp4" &
    REC=$!
}
wait_rec() { wait $REC; }
win() { xdotool search --sync --onlyvisible --name "$1" | head -1; }
# thumbs <id>...: capture each window as it looks on top (raises each in turn)
thumbs() { for w in "$@"; do xdotool windowactivate --sync $w; sleep 1.2; import -window $w $D/thumbs/$w.png; done; }
# altswitch <clip> <from> <to> <to-title> <from-title> [<id>=<title> ...]: record the Alt+Tab
# switcher going from one window to the next, the target framed as the second tile
altswitch() {
    local clip=$1 from=$2 to=$3 tt=$4 ft=$5; shift 5
    local extra=(); for a in "$@"; do extra+=("$D/thumbs/${a%%=*}.png=${a#*=}"); done
    xdotool windowactivate --sync $from; sleep 1
    rm -f $D/sw.go
    SW_GO=$D/sw.go XDG_RUNTIME_DIR=/tmp/xdg-root /home/user/PolyKybdHost/.venv/bin/python $D/switcher.py 0.9 1 \
        "$D/thumbs/$from.png=$ft" "$D/thumbs/$to.png=$tt" "${extra[@]}" > $D/sw.log 2>&1 &
    local sw=$!
    until grep -q ready $D/sw.log 2>/dev/null; do sleep 0.1; done
    rec $clip 2.8; sleep 0.45
    touch $D/sw.go
    wait $sw
    xdotool windowactivate $to
    wait_rec
}
