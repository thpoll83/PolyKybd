#!/bin/bash
# the second promo's board view at 3840x2160 (about 15 min on 4 CPUs): light-group passes
# for fire_light.py, then the uv/id screen maps (rendered at 1920, written at 3840)
# usage: final_view.sh <out dir> [VAR=val ...]   (extra settings, e.g. PK_PRESS for a held-key view)
# VIEW_W=7680: twice the width, for the 4K build's close shots (about 4x the time)
F=${1:?out dir}; shift; mkdir -p $F/M
H=$(cd "$(dirname "$0")" && pwd)
COMMON=(PK_WINDOW= "PK_FIRE=-0.7,-0.2,0.10,120,0.2" PK_LIGHT=0.06 PK_LIGHT_RGB=0.5,0.6,1.0 PK_RGB=18,40
        PK_RGB_STUDIO=1 PK_EMIT=6 PK_GLOW=6 PK_EMIT_WHITE=1 "PK_TWIG=1.07,1.07,192,0.24" PK_CABLES=1 PK_CABLE_LOOP=0.06,0.0,0.006 PK_HOST_CABLE=-0.10,15,0.10
        PK_CHIP_FADE=4 PK_CHIP_AT=9.0,9.8 PK_CHIP_GLOW=0.03 PK_EDGE_AT=0.35,0.55 PK_EDGE_GAIN=1.6 "$@")
VW=${VIEW_W:-3840}
$H/fire.sh $F/img.png 64 $VW "${COMMON[@]}" PK_PASSES=$F
for m in uv id; do $H/fire.sh $F/M/$m.exr 1 $((VW / 2)) "${COMMON[@]}" PK_MAP=$m; done
