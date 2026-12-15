#!/bin/bash
# a generic AI assistant prompt in a terminal
clear; printf '\n  \e[1;38;5;111mAI assistant\e[0m  \e[38;5;245m· keyboard tools connected\e[0m\n\n'
read -r -n 1 -s   # wait for the go
printf '  \e[38;5;245m>\e[0m '
for c in $(echo "Remind me to get the cake out of the oven in an hour." | sed 's/./&\n/g' | sed 's/ /_/'); do [ "$c" = "_" ] && c=" "; printf '%s' "$c"; sleep 0.025; done
printf '\n\n'; sleep 0.35
printf '  \e[38;5;114m●\e[0m Reminder set for \e[1m15:00\e[0m.\n'
printf '    At 15:00 I will write it on your keyboard.\n'
sleep 30
