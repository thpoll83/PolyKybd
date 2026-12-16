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
import os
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
START = 0.0                                  # Winter from the first frame, under the metronome
HIT = max(s["t"] for s in snd if s.get("sound") == "key" and s.get("key") == "0,0")
BUILD = HIT - 8.0
HANDOVER = REC_AT == "handover"
REC_AT = HANDOVER_REC - (P0 - START) if HANDOVER else float(REC_AT)
END = BUILD + 0.3 if THROUGH else (P0 + 0.3 if HANDOVER else P0)   # where the recording has faded out
XF = 0.35 if HANDOVER else 1.2               # the crossfade into what follows
# the recording plays on at full level for MIDI_HOLD s under the keyboard's first notes,
# then fades out over MIDI_FADE s
MIDI_HOLD = float(os.environ.get("PK_MIDI_HOLD", "1.5"))
MIDI_FADE = float(os.environ.get("PK_MIDI_FADE", "2.5"))
if HANDOVER and not THROUGH:
    END, XF = P0 + MIDI_HOLD + MIDI_FADE, MIDI_FADE
# "start over": after the keyboard's phrase Winter begins again from its opening (the
# recording's first notes at REST_REC s), timed so its eighths land on the hit; it grows
# under the build and stops on the hit
FINALE = os.environ.get("PK_FINALE", "close")   # "rec": Winter's own last bars on the hit
RESTART = os.environ.get("PK_RESTART", "1") == "1" and HANDOVER and not THROUGH and FINALE not in (
    "recfull", "epic", "piano", "organ")       # these finales have their own run-up
REC_FINAL, REC_LAST_IN = 188.42, 5.0          # its final chord; its last bars start this long before the hit
REST_REC, REST_STEP = 1.70, 0.3725           # the first note; the opening's eighth
PH_END = _ph[0]["t"] + _ph[0]["dur"] - 1.6 if _ph else P0
if FINALE == "recfull":                       # Winter's last bars from the phrase's end on
    REC_LAST_IN = HIT - PH_END - 0.9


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
body = seg[(t > START + 1) & (t < min(END - 1.5, P0))]
seg *= 0.092 / max(np.sqrt((body ** 2).mean()), 1e-9)
# almost silent under the metronome, then a quick 0.3 s ramp to 80% on a note onset of the
# recording (PK_MUSIC_IN: 3.47 s in the video, its loudest opening note; 3.98 and 4.72 are
# the next strong ones), where the metronome stops (promo_comp.py PK_TICK_UNTIL, the same
# value), and on to full 1.53 s later
MUSIC_IN = float(os.environ.get("PK_MUSIC_IN", "6.94"))
MUSIC_IN_LEVEL = float(os.environ.get("PK_MUSIC_IN_LEVEL", "0.5"))     # the level reached on that note
MUSIC_IN_RAMP = float(os.environ.get("PK_MUSIC_IN_RAMP", "2.0"))      # seconds of the rise up to that note
pts = [(START, 0), (START + MUSIC_IN - MUSIC_IN_RAMP, 0.01), (START + MUSIC_IN, MUSIC_IN_LEVEL),
       (START + MUSIC_IN + 1.53, 1.0),
       (FIGHT0 - 0.3, 1.0), (FIGHT0 + 0.4, 0.6), (FIGHT1, 0.6), (FIGHT1 + 1.5, 1.0),
       (END - XF, 1.0), (END, 0.0), (TOTAL, 0.0)]
seg *= np.interp(t, [p[0] for p in pts], [p[1] for p in pts])[:, None]
# the sampled bed only from the piano on, faded in under the recording's fade out
bed *= np.interp(t, [0, END - XF, END, TOTAL], [0, 0, 1, 1])[:, None]
if RESTART:
    T0 = HIT - REST_STEP * np.floor((HIT - PH_END - 0.6) / REST_STEP)   # the opening's first note
    pre = 0.1
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(REST_REC - pre), "-i", REC, "-t", str(HIT - T0 + 1.0),
                          "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"], check=True, capture_output=True).stdout
    r2 = np.frombuffer(pcm, np.int16).astype(np.float64).reshape(-1, 2) / 32768
    s2 = np.zeros((n, 2))
    j0 = int((T0 - pre) * SR)
    k = min(len(r2), n - j0)
    s2[j0:j0 + k] = r2[:k]
    last = s2[(t > HIT - 3.0) & (t < HIT)]                  # its loudest part, just before the hit
    s2 *= 0.11 / max(np.sqrt((last ** 2).mean()), 1e-9)
    s2 *= np.interp(t, [0, T0 - pre, T0 - pre + 0.05, HIT - 3.0, HIT - 0.05, HIT + 0.35, TOTAL + 1],
                    [0, 0, 0.35, 1, 1, 0, 0])[:, None]                  # it starts soft again
    if FINALE == "rec":                   # the opening hands over to the last bars below
        s2 *= np.interp(t, [0, HIT - REC_LAST_IN - 0.5, HIT - REC_LAST_IN + 0.5, TOTAL + 1], [1, 1, 0, 0])[:, None]
    seg += s2
    print(f"start over: Winter's opening from {T0:.2f} s (phrase ends {PH_END:.2f} s), out on the hit {HIT:.2f} s")
if FINALE in ("rec", "recfull"):
    # Winter's own ending: its last bars (the cadence on C, then F minor at REC_FINAL s of the
    # recording), the final chord on the key press, ringing out to the last frame
    a0 = REC_FINAL - REC_LAST_IN - 0.5
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a0), "-i", REC, "-t", str(TOTAL - HIT + REC_LAST_IN + 1.0),
                          "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"], check=True, capture_output=True).stdout
    r3 = np.frombuffer(pcm, np.int16).astype(np.float64).reshape(-1, 2) / 32768
    s3 = np.zeros((n, 2))
    j0 = int((HIT - REC_LAST_IN - 0.5) * SR)
    k = min(len(r3), n - j0)
    s3[j0:j0 + k] = r3[:k]
    pre_hit = s3[(t > HIT - REC_LAST_IN + 0.5) & (t < HIT)]
    s3 *= 0.12 / max(np.sqrt((pre_hit ** 2).mean()), 1e-9)
    s3 *= np.interp(t, [0, HIT - REC_LAST_IN - 0.5, HIT - REC_LAST_IN + 0.5, TOTAL - 0.2, TOTAL + 1],
                    [0, 0, 1, 1, 0])[:, None]
    seg += s3
    print(f"Winter's last bars from {a0:.2f} s of the recording, its final chord on the hit {HIT:.2f} s")
out = np.tanh((seg + bed) / 0.95) * 0.95
with wave.open(OUT, "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"winter from {REC_AT:.1f} s of the recording, {START:.1f}-{END:.2f} s in the video; sampled bed after")
