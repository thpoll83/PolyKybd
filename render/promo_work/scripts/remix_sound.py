"""The promo's sound alone: promo_comp.py's sound section (from "total = ..." to the 16-bit
mix) run without the pictures, for a quick listen or to put a new mix on a finished video.

    cd render && <Blender 4.1 python> promo_work/scripts/remix_sound.py <prep dir> promo_comp.py out.wav
    ffmpeg -i video.mp4 -i out.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest new.mp4

PK_TICK_UNTIL and
PK_TICK_END_GAIN work as in promo_comp.py, and audio/music/bed.wav is the bed it mixes."""
import json, math, os, sys, wave
import numpy as np
PREP, SRC, OUT = sys.argv[1:4]
RENDER = os.path.dirname(os.path.abspath(SRC))
plan = json.load(open(os.path.join(PREP, "plan.json")))
FPS, FRAMES, KLE = plan["fps"], plan["frames"], plan["kle"]
SOUNDS = json.load(open(os.path.join(PREP, "sounds.json")))
R0, R1 = 0, len(FRAMES)
lines = open(SRC).read().split("\n")
a = next(i for i, l in enumerate(lines) if l.startswith("total = len(FRAMES)"))
b = next(i for i, l in enumerate(lines) if l.startswith("st = (np.stack"))
exec("\n".join(lines[a:b + 1]), globals())
with wave.open(OUT, "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(st.tobytes())
print("wrote", OUT)
