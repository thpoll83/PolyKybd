"""The promo's background music with a real recording at the start: Vivaldi, The Four
Seasons, Winter (L'Inverno), 1st movement, played by The United States Air Force Band
(a work of the US federal government: public domain; Wikimedia Commons file
"Vivaldi Winter mvt 1 Allegro non molto - The USAF Concert.ogg").

From 5 s (after the title) to Für Elise the recording plays from REC_AT seconds in, at
the loudness of the other beds and about 60% under the 0 A.D. fight. Winter is in F minor
and Für Elise in A minor, so the recording fades out in the second before the piano;
from there the sampled bed (make_bed_sf.py: the strings on A and E under the piano, the
build and the final chord) takes over.

    python make_bed_winter.py <sounds.json> <recording> <sampled bed.wav> <out.wav> <total_s> [rec_at=60] [through]

"through": Winter plays on through the MIDI scene (no Für Elise) to the finale's build."""
import json
import subprocess
import sys
import wave

import numpy as np

SR = 48000
snd = json.load(open(sys.argv[1]))
REC, BED, OUT, TOTAL = sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5])
REC_AT = sys.argv[6] if len(sys.argv) > 6 else "handover"
# "handover": the recording's beat at HANDOVER_REC lands on the MIDI scene's first note, and
# the keyboard's phrase (audio/midi/winter_cont.json) carries on in its pulse
HANDOVER_REC = 129.48
THROUGH = len(sys.argv) > 7 and sys.argv[7] == "through"    # Winter on through the MIDI scene
zd = sorted(s["t"] for s in snd if "zeroad" in s.get("path", "") and "day_" not in s.get("path", ""))
pi = sorted(s["t"] for s in snd if "piano" in s.get("path", ""))
_ph = [s for s in snd if s.get("midi_phrase")]          # the MIDI scene's phrase (one sound file)
if not pi and _ph:
    pi = [_ph[0]["t"], _ph[0]["t"] + _ph[0]["dur"] - 1.6]
FIGHT0, FIGHT1 = zd[0], zd[-1]
P0 = pi[0]
START = 1.0                                  # Winter comes in under the intro
HIT = max(s["t"] for s in snd if s.get("sound") == "key" and s.get("key") == "0,0")
BUILD = HIT - 8.0
HANDOVER = REC_AT == "handover"
REC_AT = HANDOVER_REC - (P0 - START) if HANDOVER else float(REC_AT)
END = BUILD + 0.3 if THROUGH else (P0 + 0.3 if HANDOVER else P0)   # where the recording has faded out
XF = 0.35 if HANDOVER else 1.2               # the crossfade into what follows


def read(path):
    with wave.open(path) as f:
        return np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64).reshape(-1, 2) / 32768


n = int((TOTAL + 1) * SR)
t = np.arange(n) / SR
bed = np.zeros((n, 2))
b_ = read(BED)
bed[:min(n, len(b_))] = b_[:n]

# the recording, from REC_AT, decoded to 48 kHz stereo
pcm = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(REC_AT), "-i", REC, "-t", str(END - START + 1.0),
                      "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"], check=True, capture_output=True).stdout
rec = np.frombuffer(pcm, np.int16).astype(np.float64).reshape(-1, 2) / 32768
seg = np.zeros((n, 2))
i0 = int(START * SR)
k = min(len(rec), n - i0)
seg[i0:i0 + k] = rec[:k]
# loudness as the other beds (the body's RMS at about -20.7 dB before the mix gain)
body = seg[(t > START + 1) & (t < END - 1.5)]
seg *= 0.092 / max(np.sqrt((body ** 2).mean()), 1e-9)
pts = [(0, 0), (START, 0), (START + 3.0, 0.06), (START + 7.0, 0.35), (START + 12.0, 1.0),   # slow, soft
       (FIGHT0 - 0.3, 1.0), (FIGHT0 + 0.4, 0.6), (FIGHT1, 0.6), (FIGHT1 + 1.5, 1.0),
       (END - XF, 1.0), (END, 0.0), (TOTAL, 0.0)]
seg *= np.interp(t, [p[0] for p in pts], [p[1] for p in pts])[:, None]
# the sampled bed only from the piano on, faded in under the recording's fade out
bed *= np.interp(t, [0, END - XF, END, TOTAL], [0, 0, 1, 1])[:, None]
out = np.tanh((seg + bed) / 0.95) * 0.95
with wave.open(OUT, "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"winter from {REC_AT:.1f} s of the recording, {START:.1f}-{END:.2f} s in the video; sampled bed after")
