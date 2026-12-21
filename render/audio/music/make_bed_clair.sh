#!/bin/bash
# The second promo's music: Clair de lune bars 1-26 played by the MuseScore General piano
# over a generated fire, 120 s. usage: make_bed_clair.sh <out.wav> [work dir]
# Needs fluidsynth, ffmpeg, the musescore-general-soundfont (MIT) and a Python with numpy + mido.
set -e
out=$1; W=${2:-$(mktemp -d)}; here=$(dirname "$0")
PY=${PY:-python3}
SF2=${SF2:-/usr/share/sounds/sf2/MuseScore_General_Full.sf2}
$PY "$here/perform_clair.py" "$here/recordings/debussy_Ste_Bergamesq_Clair.mid" "$W/clair_perf.mid" "$W/clair_notes.json"
$PY "$here/fire_crackle.py" "$W/fire.wav" 121
fluidsynth -ni -q -F "$W/piano.wav" -r 48000 -g 0.9 -o synth.reverb.room-size=0.62 \
  -o synth.reverb.level=0.55 -o synth.reverb.damp=0.35 -o synth.chorus.active=0 "$SF2" "$W/clair_perf.mid"
ffmpeg -v error -y -i "$W/piano.wav" -i "$W/fire.wav" -filter_complex \
  "[0:a]atrim=0:120,loudnorm=I=-18:TP=-2:LRA=9,aresample=48000[p];[1:a]volume=-26.5dB,afade=t=in:d=1.5[f];[p][f]amix=inputs=2:normalize=0,afade=t=out:st=116:d=4,atrim=0:120" \
  -c:a pcm_s16le "$out"
echo "$out (notes for the key animation: $W/clair_notes.json)"
