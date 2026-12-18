#!/bin/bash
# the second promo's assistant prompt: an AI assistant with the keyboard's tools (the
# PolyKybdHost MCP server) asks the board for snow; the tool call is the real one
clear; printf '\n  \e[1;38;5;111mAI assistant\e[0m  \e[38;5;245m· keyboard tools connected\e[0m\n\n'
read -r -n 1 -s   # wait for the go
printf '  \e[38;5;245m>\e[0m '
for c in $(echo "Let it snow on my keyboard." | sed 's/./&\n/g' | sed 's/ /_/'); do [ "$c" = "_" ] && c=" "; printf '%s' "$c"; sleep 0.09; done
printf '\n\n'; sleep 0.5
printf '  \e[38;5;245m●\e[0m \e[1mscreen_effect\e[0m\e[38;5;245m(effect: "custom", seconds: 300,\e[0m\n'
printf '  \e[38;5;245m    spec: { per_key: true, count: 40, vx: -0.5, vy: 1.25, jitter: 0.5, drift: 1,\e[0m\n'
printf '  \e[38;5;245m            halo: false, sprites: [ #  #  ##  #.#.#/.###./##.##/.###./#.#.# ] })\e[0m\n'
sleep 0.6
printf '  \e[38;5;245m  ⎿  snowing on 72 keys for 5 min\e[0m\n\n'; sleep 0.5
printf '  \e[38;5;114m●\e[0m It is snowing on your keycaps now: a light blizzard with small crystals.\n'
printf '    The keys keep working while it snows.\n'
sleep 30
