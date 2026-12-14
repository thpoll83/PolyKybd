"""The promo's background music played by sampled instruments (FluidR3 GM soundfont, MIT
licence, Debian package fluid-soundfont-gm) through FluidSynth, instead of synthesized
tones (make_bed.py). Same timeline, chords and cues as make_bed.py, read from the plan's
sounds.json:

  piano    a piano in broken chords over strings; piano octaves in the build
  vivaldi  in the manner of a Vivaldi concerto: string-orchestra ritornelli (loud, then
           echoed soft) and violin solo episodes, chords falling by fifths; tremolo in the
           build; a Baroque close (two short E chords, then A minor) with timpani

Both: silent under the title, about 60% under the 0 A.D. fight, under Für Elise only the
strings on A and E, the build over the last 8 s before the key press that brings up the
PolyKybd mark, the final chord on that press, cut short before the end.

    python make_bed_sf.py <sounds.json> <out.wav> <total_s> <piano|vivaldi>
Needs fluidsynth on the PATH and mido (pip) in the Python that runs it."""
import json
import os
import subprocess
import sys
import tempfile
import wave

import mido
import numpy as np

SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
SR = 48000
snd = json.load(open(sys.argv[1]))
OUT, TOTAL, STYLE = sys.argv[2], float(sys.argv[3]), sys.argv[4]
zd = sorted(s["t"] for s in snd if "zeroad" in s.get("path", "") and "day_" not in s.get("path", ""))
pi = sorted(s["t"] for s in snd if "piano" in s.get("path", ""))
_ph = [s for s in snd if s.get("midi_phrase")]          # the MIDI scene's phrase (one sound file)
if not pi and _ph:
    pi = [_ph[0]["t"], _ph[0]["t"] + _ph[0]["dur"] - 1.6]
FIGHT0, FIGHT1 = zd[0], zd[-1]
P0, P1 = pi[0], pi[-1] + 1.6
HIT = max(s["t"] for s in snd if s.get("sound") == "key" and s.get("key") == "0,0")
BEAT, BAR, START = 0.5, 2.0, 5.0
BUILD = HIT - 8.0

CH = {"Am": [57, 60, 64, 69], "F": [53, 57, 60, 65], "Dm": [50, 57, 62, 65], "E": [52, 59, 64, 68],
      "G": [55, 59, 62, 67], "C": [55, 60, 64, 67]}
ROOT = {"Am": 45, "F": 41, "Dm": 38, "E": 40, "G": 43, "C": 36}
LOOP = ["Am", "F", "Dm", "E"]


def chord_at(x):
    if x >= BUILD:
        left = HIT - x
        return "F" if left > 6 else "Dm" if left > 4 else "F" if left > 2 else "E"
    if P0 - 4.0 <= x < P0:
        return "E"
    return LOOP[int(max(x - START, 0) // 4.0) % 4]


def under_piano(x):
    return P0 <= x < P1 + 0.5


# ---- the notes: (time s, duration s, channel, midi note, velocity) ------------------------
EV = []
PROGRAMS = {}


def inst(ch, program, pan=64, vol=100):
    PROGRAMS[ch] = (program, pan, vol)


def note(at, dur, ch, m, vel):
    if at < 0 or at >= TOTAL:
        return
    EV.append((at, max(dur, 0.03), ch, int(m), int(np.clip(vel, 1, 127))))


def strings_hold(at, dur, notes, vel, ch=7):
    for m in notes:
        note(at, dur, ch, m, vel)


if STYLE == "piano":
    inst(0, 0, 64, 110)            # acoustic grand
    inst(7, 49, 64, 90)            # slow strings
    inst(3, 42, 44, 90)            # cello
    inst(5, 47, 64, 110)           # timpani
    PAT = [0, 2, 1, 3, 2, 1, 3, 2]
    for b in np.arange(START, BUILD - 0.01, BEAT / 2):
        if under_piano(b) or under_piano(b + 1.5):
            continue
        q = int(round((b - START) / (BEAT / 2)))
        every = 2 if b < 25.4 else 1
        if q % every:
            continue
        k = q // every
        nm = chord_at(b)
        note(b, 1.2, 0, CH[nm][PAT[k % 8]] + 12, 62 if k % 4 == 0 else 50)
        if abs((b - START) % 4.0) < 0.01:
            note(b, 3.8, 0, ROOT[nm] + 12, 58)
    for b0 in np.arange(15.6 - (15.6 - START) % 4.0, BUILD - 0.01, 4.0):
        if under_piano(b0) or under_piano(b0 + 3.9):
            continue
        nm = chord_at(b0 + 0.01)
        strings_hold(b0, 4.05, CH[nm][:3] + [ROOT[nm] + 12], 48)
        if b0 > 25:
            note(b0, 4.05, 3, ROOT[nm] + 12, 55)
    strings_hold(P0 - 4.0, 4.1, [52, 59, 64, 68], 55)       # E into Für Elise
    strings_hold(P1 - 0.3, BUILD - P1 + 0.6, [41, 53, 60], 62)   # F and C after the phrase, into the build
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 2):
        nm = chord_at(b)
        g = (b - BUILD) / (HIT - BUILD)
        note(b, 0.5, 0, ROOT[nm] + 24, 60 + 45 * g)
        note(b + BEAT / 4, 0.4, 0, ROOT[nm] + 36, 50 + 45 * g)
    for b0 in np.arange(BUILD, HIT - 0.01, BAR):
        nm = chord_at(b0 + 0.01)
        g = (b0 - BUILD) / (HIT - BUILD)
        strings_hold(b0, BAR + 0.05, CH[nm] + [ROOT[nm] + 12], 55 + 50 * g)
        note(b0, BAR + 0.05, 3, ROOT[nm] + 12, 60 + 45 * g)
    for i, b in enumerate(np.arange(HIT - 2.0, HIT - 0.01, 0.0625)):   # a timpani roll into the hit
        note(b, 0.06, 5, 45, 40 + 70 * i / 32)
    # the hit: low A octaves on the piano, A minor in the strings and cello, the timpani
    for m in (33, 45, 57, 60, 64, 69):
        note(HIT, TOTAL - HIT - 0.3, 0, m, 110 if m < 50 else 95)
    strings_hold(HIT, TOTAL - HIT - 0.3, [45, 57, 60, 64, 69, 72, 76], 110)
    note(HIT, TOTAL - HIT - 0.3, 3, 45, 115)
    note(HIT, 2.5, 5, 45, 127)

elif STYLE == "vivaldi":
    inst(0, 40, 76, 110)           # solo violin
    inst(1, 40, 84, 100)           # violins (section line)
    inst(2, 41, 54, 95)            # viola
    inst(3, 42, 44, 100)           # cello
    inst(4, 43, 40, 100)           # contrabass
    inst(5, 47, 64, 105)           # timpani
    inst(7, 48, 64, 85)            # string ensemble (held chords)
    SEQ = ["Am", "Dm", "G", "C", "F", "Dm", "E", "Am"]
    VCH = {"Am": [57, 60, 64], "Dm": [50, 57, 62], "G": [55, 59, 62], "C": [55, 60, 64], "F": [53, 57, 60],
           "E": [52, 56, 59]}
    SCALE = [57, 59, 60, 62, 64, 65, 68, 69, 71, 72, 74, 76, 77, 80, 81, 83, 84, 86, 88, 89, 92, 93]

    def vchord(x):
        if x >= BUILD or P0 - 4.0 <= x < P0:
            return chord_at(x)
        return SEQ[int(max(x - START, 0) // BAR) % len(SEQ)]

    def near(m):
        return min(range(len(SCALE)), key=lambda i: abs(SCALE[i] - m))

    def tutti(bar0, loud):
        nm = vchord(bar0 + 0.01)
        c = VCH[nm]
        top = c[2] + 12
        v = 92 if loud else 58
        for e in range(8):
            at = bar0 + e * BEAT / 2
            if e < 6:
                note(at, BEAT / 2 - 0.03, 1, top if e != 4 else top + 12 * 0, v)
                note(at, BEAT / 2 - 0.03, 0, top + 12 if e % 2 == 0 else top, v - 8)
            note(at, BEAT / 2 - 0.04, 2, c[1], v - 10)
            note(at, BEAT / 2 - 0.04, 3, ROOT[nm] + 12, v - 5)
            note(at, BEAT / 2 - 0.04, 4, ROOT[nm], v - 10)
        i = near(top + 12)
        for k in range(4):
            note(bar0 + 1.5 + k * BEAT / 4, BEAT / 4 - 0.01, 0, SCALE[min(i + k + 1, len(SCALE) - 1)], v)
            note(bar0 + 1.5 + k * BEAT / 4, BEAT / 4 - 0.01, 1, SCALE[min(i + k + 1, len(SCALE) - 1)] - 12, v - 10)

    def solo(bar0, high):
        nm = vchord(bar0 + 0.01)
        nxt = vchord(bar0 + BAR + 0.01)
        c = VCH[nm]
        up = 12 if high else 0
        pedal = c[2] + 12
        notes = [c[0] + 12, pedal, c[1] + 12, pedal, c[0] + 24, pedal, c[1] + 12, pedal]
        i0, i1 = near(pedal), near(VCH[nxt][2] + 12)
        if i0 == i1:
            i1 = i0 + 5
        d = 1 if i1 > i0 else -1
        run = [SCALE[min(max(i0 + d * (k + 1), 0), len(SCALE) - 1)] for k in range(8)]
        for k, m in enumerate(notes + run):
            note(bar0 + k * BEAT / 4, BEAT / 4 - 0.005, 0, m + up, 88 if k % 4 == 0 else 74)
        for e in range(4):
            note(bar0 + e * BEAT, 0.25, 3, ROOT[nm] + 12, 55)
            note(bar0 + e * BEAT, 0.25, 4, ROOT[nm], 45)
        strings_hold(bar0, BAR + 0.02, [c[0], c[1], c[2]], 38)

    PLAN = [(START, 15.6, "tutti"), (15.6, 25.0, "solo"), (25.0, 40.0, "tutti"), (40.0, 55.0, "solo_hi"),
            (55.0, 60.0, "tutti"), (60.0, P0 - 4.0, "solo_hi"), (P1 + 0.5, BUILD, "solo_hi")]
    for a0, a1, kind in PLAN:
        for bar0 in np.arange(START + BAR * np.ceil((a0 - START) / BAR - 1e-6), a1 - 0.01, BAR):
            if under_piano(bar0) or under_piano(bar0 + BAR):
                continue
            k = int(round((bar0 - START) / BAR))
            if kind == "tutti":
                tutti(bar0, loud=(k % 2 == 0))
            else:
                solo(bar0, high=(kind == "solo_hi"))
    strings_hold(P0 - 4.0, 4.1, [52, 59, 64, 68], 60)       # E into Für Elise
    strings_hold(P1 - 0.3, BUILD - P1 + 0.6, [41, 53, 60], 72)   # F and C after the phrase, into the build
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 4):         # the build: tremolo, a climbing scale
        q = int(round((b - BUILD) / (BEAT / 4)))
        nm = chord_at(b)
        g = (b - BUILD) / (HIT - BUILD)
        c = CH[nm]
        note(b, BEAT / 4 - 0.01, 1, c[2] + 12, 60 + 50 * g)
        note(b, BEAT / 4 - 0.01, 2, c[1], 55 + 50 * g)
        note(b, BEAT / 4 - 0.01, 3, ROOT[nm] + 12, 60 + 50 * g)
        note(b, BEAT / 4 - 0.01, 4, ROOT[nm], 55 + 50 * g)
        if q % 2 == 0:
            note(b, BEAT / 2 - 0.01, 0, SCALE[min(7 + q // 4, len(SCALE) - 1)] + 12, 70 + 50 * g)
    for i, b in enumerate(np.arange(HIT - 2.0, HIT - 1.05, 0.0625)):
        note(b, 0.06, 5, 40, 40 + 60 * i / 16)
    # the Baroque close: two short E chords, then A minor on the press
    for at in (HIT - 1.0, HIT - 0.5):
        for ch, m in ((0, 76), (1, 68), (2, 59), (3, 52), (4, 40)):
            note(at, 0.3, ch, m, 115)
        note(at, 0.3, 5, 40, 120)
    for ch, m in ((0, 81), (1, 72), (2, 64), (3, 57), (3, 45), (4, 33)):
        note(HIT, TOTAL - HIT - 0.3, ch, m, 120)
    strings_hold(HIT, TOTAL - HIT - 0.3, [45, 57, 60, 64, 69, 76], 115)
    note(HIT, 2.5, 5, 45, 127)

# ---- MIDI file, then FluidSynth ----------------------------------------------------------
TPB = 960                           # ticks per beat at 120 BPM: 1 s = 1920 ticks
mid = mido.MidiFile(ticks_per_beat=TPB)
tr = mido.MidiTrack()
mid.tracks.append(tr)
tr.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
for ch, (prog, pan, vol) in PROGRAMS.items():
    tr.append(mido.Message("program_change", channel=ch, program=prog, time=0))
    tr.append(mido.Message("control_change", channel=ch, control=10, value=pan, time=0))
    tr.append(mido.Message("control_change", channel=ch, control=7, value=vol, time=0))
    tr.append(mido.Message("control_change", channel=ch, control=91, value=70, time=0))   # reverb send
msgs = []
for at, dur, ch, m, vel in EV:
    msgs.append((int(round(at * 2 * TPB)), 1, mido.Message("note_on", channel=ch, note=m, velocity=vel)))
    msgs.append((int(round((at + dur) * 2 * TPB)), 0, mido.Message("note_off", channel=ch, note=m, velocity=0)))
msgs.sort(key=lambda x: (x[0], x[1]))
last = 0
for tick, _, msg in msgs:
    msg.time = tick - last
    last = tick
    tr.append(msg)
tmpd = tempfile.mkdtemp()
mpath, wpath = os.path.join(tmpd, "bed.mid"), os.path.join(tmpd, "bed_raw.wav")
mid.save(mpath)
subprocess.run(["fluidsynth", "-ni", "-g", "0.6", "-r", str(SR), "-R", "1", "-C", "1",
                "-o", "synth.reverb.room-size=0.7", "-o", "synth.reverb.width=0.9",
                "-F", wpath, SF2, mpath], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
with wave.open(wpath) as f:
    raw = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64).reshape(-1, 2) / 32768
n = int((TOTAL + 1) * SR)
out = np.zeros((n, 2))
out[:min(n, len(raw))] = raw[:n]
t = np.arange(n) / SR

# ---- the level over the video (as make_bed.py), the body's loudness matched -------------
pts = [(0, 0), (START, 0), (START + 0.01, 0.7), (11.0, 0.8), (15.6, 0.85), (25.0, 0.95), (40.0, 1.0),
       (FIGHT0 - 2.0, 1.0), (FIGHT0 - 0.3, 1.05), (FIGHT0 + 0.4, 0.6), (FIGHT1, 0.6), (FIGHT1 + 1.5, 1.0),
       (P0 - 0.2, 0.95), (P0 + 1.0, 0.75), (P1, 0.75), (P1 + 2.0, 0.95),
       (BUILD, 0.9), (HIT - 0.1, 1.15), (HIT, 1.0), (TOTAL - 1.6, 1.0), (TOTAL - 0.7, 0.0), (TOTAL, 0.0)]
out *= np.interp(t, [p[0] for p in pts], [p[1] for p in pts])[:, None]
body = out[(t > START + 1) & (t < BUILD) & ~((t > P0 - 0.5) & (t < P1 + 0.5))]
out *= 0.092 / max(np.sqrt((body ** 2).mean()), 1e-9)
out = np.tanh(out / 0.95) * 0.95
with wave.open(OUT, "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"{STYLE}: {TOTAL:.1f} s, {len(EV)} notes; fight {FIGHT0:.2f}-{FIGHT1:.2f}; piano {P0:.2f}-{P1:.2f}; "
      f"build {BUILD:.2f}; hit {HIT:.2f}")
