"""The promo's background music played by sampled instruments (FluidR3 GM soundfont, MIT
licence, Debian package fluid-soundfont-gm) through FluidSynth, instead of synthesized
tones (make_bed.py). Same timeline, chords and cues as make_bed.py, read from the plan's
sounds.json:

  piano    a piano in broken chords over strings; piano octaves in the build
  mix      vivaldi, with the piano's octaves in the build and on the hit; by default
           no bridge after the MIDI phrase (PK_RESTART: Winter's opening from the recording
           there, make_bed_winter.py) and the Interstellar flare on the hit (PK_FLARE)
  vivaldi  in the manner of a Vivaldi concerto: string-orchestra ritornelli (loud, then
           echoed soft) and violin solo episodes, chords falling by fifths; tremolo in the
           build; a Baroque close (two short E chords, then A minor) with timpani

Both: silent under the title, about 60% under the 0 A.D. fight, under Für Elise only the
strings on A and E, the build over the last 8 s before the key press that brings up the
PolyKybd mark, the final chord on that press, cut short before the end.

    python make_bed_sf.py <sounds.json> <out.wav> <total_s> <piano|vivaldi|mix>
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
BUILD_S = float(os.environ.get("PK_BUILD_S", "3.0"))   # the finale's build: this long before the hit
BUILD = HIT - BUILD_S
# "start over": after the MIDI phrase the bed leaves room for Winter's opening (the recording,
# make_bed_winter.py) and comes back only for the build and the hit; no bridge
RESTART = os.environ.get("PK_RESTART", "1" if STYLE == "mix" else "0") == "1"
# the Interstellar flare on the hit: a noise swell into it, a wide pad chord that blooms over
# a deep pedal, a sub boom and one deep bell (as make_bed.py's finale), over the sampled chord
FINALE_ = os.environ.get("PK_FINALE", "close")
OWN = FINALE_ in ("epic", "piano", "organ")       # finales with their own run-up (below)
FLARE = os.environ.get("PK_FLARE", "1" if STYLE == "mix" and FINALE_ not in ("recfull", "epic", "piano") else "0") == "1"
# PK_FINALE: how the vivaldi/mix finale ends.
#   close  the Baroque close: two short C chords, F minor on the press (the default)
#   swell  no stabs: the timpani roll runs into the press, the chord swells after it under
#          a violin tremolo high above, then dies away slowly
#   stop   one stab, then everything stops 0.45 s before the press; the press brings a huge
#          F minor over a low boom that rings out
#   rec    no sampled build or hit: Winter's own last bars (the recording, make_bed_winter.py)
#          land their final chord on the press; only the flare is added
#   recfull  as rec, Winter's last 12 s from the end of the MIDI phrase on (no restart)
#   trailer  drums that speed up, horns and a choir swelling into a deep brass-and-choir hit
#            that drones away
#   soar     the orchestra holds F minor on the press while the solo violin climbs an
#            arpeggio to a high F and holds it to the end
FINALE = os.environ.get("PK_FINALE", "close")
#   epic     from the phrase's end: a low drone and taiko drums speeding up, horns and choir
#            rising, a brass "braam" on the press that drones away (no strings figures)
#   piano    a grand piano alone: arpeggios growing from soft to loud, a huge low chord on
#            the press that rings out, a last high echo
#   organ    an organ ostinato that speeds up under a choir (Interstellar-like), the full organ
#            and choir on the press
NO_NOTES = FINALE in ("rec", "recfull") or OWN     # the recording / the finale below plays it

CH = {"Am": [57, 60, 64, 69], "F": [53, 57, 60, 65], "Dm": [50, 57, 62, 65], "E": [52, 59, 64, 68],
      "G": [55, 59, 62, 67], "C": [55, 60, 64, 67]}
ROOT = {"Am": 45, "F": 41, "Dm": 38, "E": 40, "G": 43, "C": 36}
LOOP = ["Am", "F", "Dm", "E"]


def chord_at(x):
    if x >= BUILD:
        left = (HIT - x) * 8.0 / BUILD_S              # its four chords spread over the build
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


# the finale (from the build on) in Winter's key: everything there down by FINALE_SHIFT
# semitones (-4: A minor to F minor, the build F Dm F E to D flat, B flat minor, D flat, C)
FINALE_SHIFT = int(os.environ.get("PK_FINALE_SHIFT", "0" if OWN else "-4"))   # OWN finales are written in F minor


def note(at, dur, ch, m, vel):
    if at < 0 or at >= TOTAL:
        return
    if at >= BUILD - 0.05:
        m += FINALE_SHIFT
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
    for b0 in np.arange(BUILD, HIT - 0.01, BUILD_S / 4):     # one chord per quarter of the build
        nm = chord_at(b0 + 0.01)
        g = (b0 - BUILD) / (HIT - BUILD)
        strings_hold(b0, BUILD_S / 4 + 0.05, CH[nm] + [ROOT[nm] + 12], 55 + 50 * g)
        note(b0, BUILD_S / 4 + 0.05, 3, ROOT[nm] + 12, 60 + 45 * g)
    for i, b in enumerate(np.arange(HIT - 2.0, HIT - 0.01, 0.0625)):   # a timpani roll into the hit
        note(b, 0.06, 5, 45, 40 + 70 * i / 32)
    # the hit: low A octaves on the piano, A minor in the strings and cello, the timpani
    for m in (33, 45, 57, 60, 64, 69):
        note(HIT, TOTAL - HIT - 0.3, 0, m, 110 if m < 50 else 95)
    strings_hold(HIT, TOTAL - HIT - 0.3, [45, 57, 60, 64, 69, 72, 76], 110)
    note(HIT, TOTAL - HIT - 0.3, 3, 45, 115)
    note(HIT, 2.5, 5, 45, 127)

elif STYLE in ("vivaldi", "mix"):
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
            (55.0, 60.0, "tutti"), (60.0, P0 - 4.0, "solo_hi")] + ([] if RESTART else [(P1 + 0.5, BUILD, "solo_hi")])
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
    # the bridge: from the keyboard's last note to the build, the orchestra carries Winter's
    # repeated eighths on in the same pulse (0.375 s from the phrase's start), F minor,
    # B flat minor, C, each for a bar of eight, growing into the build
    PH_END = P1 - 1.6                                         # the phrase's last note ends here
    BR = [("Fm", (72, 68, 65), 41), ("Bbm", (70, 65, 61), 46), ("C", (72, 67, 64), 48)]
    k0 = int(np.ceil((PH_END - 0.375 - P0) / 0.375 - 1e-6))
    for k in range(k0, k0 if RESTART else 400):
        at = P0 + k * 0.375
        if at >= BUILD - 0.05:
            break
        if at < PH_END - 0.375:
            continue
        name, (top, mid, low), bass = BR[((k - k0) // 8) % 3]
        g = (at - PH_END) / max(BUILD - PH_END, 0.1)
        v = int(48 + 40 * g) + (8 if (k - k0) % 4 == 0 else 0)
        note(at, 0.32, 1, top, v)
        note(at, 0.32, 2, mid, v - 8)
        note(at, 0.32, 3, low, v - 4)
        note(at, 0.32, 4, bass, v - 8)
        if (k - k0) % 2 == 0:
            note(at, 0.36, 0, top + 12, v - 10)               # the violin on top, in quarters
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 4) if not NO_NOTES else []:   # the build: tremolo, a climbing scale
        q = int(round((b - BUILD) / (BEAT / 4)))
        nm = chord_at(b)
        g = (b - BUILD) / (HIT - BUILD)
        if RESTART:
            g -= 0.25                                       # under the recording's own crescendo
        c = CH[nm]
        note(b, BEAT / 4 - 0.01, 1, c[2] + 12, 60 + 50 * g)
        note(b, BEAT / 4 - 0.01, 2, c[1], 55 + 50 * g)
        note(b, BEAT / 4 - 0.01, 3, ROOT[nm] + 12, 60 + 50 * g)
        note(b, BEAT / 4 - 0.01, 4, ROOT[nm], 55 + 50 * g)
        if q % 2 == 0:
            note(b, BEAT / 2 - 0.01, 0, SCALE[min(7 + q // 4, len(SCALE) - 1)] + 12, 70 + 50 * g)
    roll_end = {"close": HIT - 1.05, "stop": HIT - 1.05, "rec": HIT - 2.0, "recfull": HIT - 2.0}.get(FINALE, HIT - 0.01)
    for i, b in enumerate(np.arange(HIT - 2.0, roll_end, 0.0625)):
        note(b, 0.06, 5, 40, 40 + 85 * min(i / 31, 1) if roll_end > HIT - 1 else 40 + 60 * i / 16)
    # the Baroque close: two short E chords (one for "stop"), then A minor on the press
    for at in {"close": (HIT - 1.0, HIT - 0.5), "stop": (HIT - 1.0,)}.get(FINALE, ()):
        for ch, m in ((0, 76), (1, 68), (2, 59), (3, 52), (4, 40)):
            note(at, 0.3, ch, m, 115)
        note(at, 0.3, 5, 40, 120)
    if not NO_NOTES:
        for ch, m in ((0, 81), (1, 72), (2, 64), (3, 57), (3, 45), (4, 33)):
            note(HIT, TOTAL - HIT - 0.3, ch, m, 120)
        strings_hold(HIT, TOTAL - HIT - 0.3, [45, 57, 60, 64, 69, 76], 115)
        note(HIT, 2.5, 5, 45, 127)
    if FINALE == "stop":                       # a lower octave under the hit
        note(HIT, TOTAL - HIT - 0.3, 4, 21 + 12, 127)
        strings_hold(HIT, TOTAL - HIT - 0.3, [33], 120)
    if FINALE == "soar":                       # the solo violin climbs to a high F and holds it
        for k, m in enumerate((76, 81, 84, 88, 91, 93)):
            note(HIT + 0.02 + k * 0.16, 0.15 if m != 93 else TOTAL - HIT - 1.0, 0, m, 120)
    if FINALE == "trailer":
        inst(8, 60, 50, 110)                   # French horns
        inst(11, 57, 70, 110)                  # trombones
        inst(12, 52, 64, 100)                  # choir aahs
        # drums: quarters, then eighths, then sixteenths into the press
        for a_, b_, st in ((BUILD - 2.0, BUILD + 1.0, 0.5), (BUILD + 1.0, HIT - 1.0, 0.25), (HIT - 1.0, HIT - 0.01, 0.125)):
            for b in np.arange(a_, b_, st):
                g = (b - BUILD + 2.0) / (HIT - BUILD + 2.0)
                note(b, 0.1, 5, 33 if int(round(b / st)) % 2 == 0 else 40, 70 + 57 * g)
        for b0, cn in ((BUILD - 2.0, [45, 52, 57]), (BUILD, [45, 53, 57]), (BUILD + 1.5, [44, 52, 56])):
            for m in cn:                       # the horns swell on Am, F, E (the shift makes it F minor)
                note(b0, 1.6, 8, m, 90)
                note(b0, 1.6, 12, m + 12, 70)
        for m in (21 + 12, 33, 45, 52):        # the hit: low brass and choir, a drone to the end
            note(HIT, TOTAL - HIT - 0.3, 11, m, 127)
            note(HIT, TOTAL - HIT - 0.3, 8, m + 12, 120)
        for m in (57, 60, 64, 69):
            note(HIT, TOTAL - HIT - 0.3, 12, m, 115)
    if FINALE == "swell":                      # the violins' tremolo, high, growing after the press
        for i, b in enumerate(np.arange(HIT, HIT + 3.2, 0.0625)):
            note(b, 0.06, 1, 81 + (3 if i % 2 else 0), 60 + 55 * min(i / 32, 1))

if STYLE == "mix" and FINALE in ("close", "swell", "stop"):
    # the finale mixes in the piano: its octaves through the build, its low octaves on the hit
    inst(6, 0, 64, 110)
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 2):
        nm = chord_at(b)
        g = (b - BUILD) / (HIT - BUILD)
        note(b, 0.5, 6, ROOT[nm] + 24, 58 + 45 * g)
        note(b + BEAT / 4, 0.4, 6, ROOT[nm] + 36, 48 + 45 * g)
    for m in (33, 45, 57, 60, 64, 69):
        note(HIT, TOTAL - HIT - 0.3, 6, m, 112 if m < 50 else 95)

# ---- the finales with their own run-up, in F minor, from the phrase's end -----------------
T_A = P1 - 1.6 + 0.3                       # the phrase's last note ends at P1 - 1.6
END_N = TOTAL - HIT - 0.3                  # a held note to the last frame
E8 = 0.375                                 # Winter's eighth
FM, DB, BBM, C_, EB = [53, 56, 60], [49, 53, 56], [46, 49, 53], [48, 52, 55], [51, 55, 58]
if FINALE == "epic":
    for ch, prog, pan, vol in ((8, 60, 50, 115), (11, 57, 70, 120), (12, 52, 64, 105), (13, 116, 64, 120),
                               (14, 55, 64, 110), (15, 58, 64, 120), (4, 43, 40, 110)):
        inst(ch, prog, pan, vol)
    note(T_A, HIT - T_A, 4, 29, 70)                       # the drone: low F on the basses
    note(T_A, HIT - T_A, 4, 41, 60)
    for a_, b_, st in ((T_A, 90.0, 1.5), (90.0, 93.0, E8 * 2), (93.0, 94.9, E8), (94.9, HIT - 0.01, E8 / 2)):
        for b in np.arange(a_, b_, st):
            g = (b - T_A) / (HIT - T_A)
            note(b, 0.3, 13, 38 if int(round(b / st)) % 2 == 0 else 43, 55 + 72 * g)
    for i, b in enumerate(np.arange(HIT - 1.6, HIT - 0.01, 0.06)):
        note(b, 0.06, 5, 41, 50 + 77 * i / 26)
    for b0, ch_ in ((89.0, FM), (90.5, DB), (92.0, EB), (93.5, C_)):   # horns and choir rising
        g = (b0 - 89.0) / 4.5
        for m in ch_:
            note(b0, 1.55 if b0 < 93.5 else HIT - b0, 8, m, 70 + 45 * g)
            note(b0, 1.55 if b0 < 93.5 else HIT - b0, 12, m + 12, 55 + 55 * g)
    for m in (29, 41, 48):                                # the braam
        note(HIT, END_N, 11, m, 127)
        note(HIT, END_N, 15, m - 12 if m > 30 else m, 127)
    for m in (53, 56, 60, 65):
        note(HIT, END_N, 8, m, 120)
    for m in (65, 68, 72, 77):
        note(HIT, END_N, 12, m, 115)
    note(HIT, 1.0, 14, 53, 127)
    note(HIT, 1.5, 13, 38, 127)
    note(HIT, 2.5, 5, 41, 127)
elif FINALE == "piano":
    inst(6, 0, 64, 120)
    inst(7, 48, 64, 80)
    seq = [(T_A, FM), (T_A + 8 * E8, DB), (T_A + 16 * E8, BBM), (T_A + 24 * E8, C_)]
    for k_, (b0, ch_) in enumerate(seq):                  # broken chords in eighths, growing
        notes_ = [ch_[0] - 12] + ch_ + [ch_[0] + 12, ch_[1] + 12, ch_[2] + 12, ch_[0] + 24]
        for j, m in enumerate(notes_ if k_ % 2 == 0 else notes_[::-1]):
            at = b0 + j * E8
            if at >= HIT - 2.6:
                break
            g = (at - T_A) / (HIT - T_A)
            note(at, E8 * 1.6, 6, m + 12, 45 + 50 * g)
        note(b0, 8 * E8, 6, ch_[0] - 24, 50 + 40 * (b0 - T_A) / (HIT - T_A))
    run = [41, 48, 53, 56, 60, 65, 68, 72, 77, 80, 84, 89]      # a sweep up the keyboard into the press
    for j, m in enumerate(run * 1):
        at = HIT - 2.6 + j * (2.5 / len(run))
        note(at, 0.25, 6, m, 80 + 40 * j / len(run))
    for m in (29, 41, 48, 53, 56, 60, 65, 68, 72, 77):          # the huge chord, left to ring
        note(HIT, END_N, 6, m, 127 if m < 50 else 115)
    for m in (41, 53, 56, 60, 65):
        note(HIT - 1.5, END_N + 1.5, 7, m, 70)
    for j, m in enumerate((89, 92, 96, 101)):                   # the last high echo
        note(HIT + 1.8 + j * 0.19, 1.5, 6, m, 60 - j * 6)
elif FINALE == "organ":
    inst(8, 19, 64, 120)                                   # church organ
    inst(12, 52, 64, 110)                                  # choir
    inst(7, 48, 64, 85)
    for k_, b0 in enumerate(np.arange(T_A, HIT - 0.01, 3.0)):   # left hand: Fm, Db, Ab, Eb
        ch_ = (FM, DB, [44, 48, 51], EB)[k_ % 4]
        for m in ch_:
            note(b0, min(3.0, HIT - b0), 8, m, 80 + 30 * (b0 - T_A) / (HIT - T_A))
        note(b0, min(3.0, HIT - b0), 8, ch_[0] - 12, 90)
    for b in np.arange(T_A, HIT - 0.01, E8 / 2):           # the ostinato: C and A flat, eighths then sixteenths
        q = int(round((b - T_A) / (E8 / 2)))
        if b < HIT - 4.0 and q % 2:
            continue
        g = (b - T_A) / (HIT - T_A)
        note(b, E8 / 2 * 0.9, 8, 72 if (q // (1 if b >= HIT - 4.0 else 2)) % 2 == 0 else 68, 70 + 55 * g)
    for b0 in (88.0, 91.0, 94.0):                          # the choir swells in
        g = (b0 - 88.0) / 6.0
        for m in (65, 68, 72):
            note(b0, min(3.0, HIT - b0), 12, m, 55 + 55 * g)
    for m in (29, 41, 53, 56, 60, 65, 68, 72, 77):
        note(HIT, END_N, 8, m, 127)
    for m in (65, 68, 72, 77):
        note(HIT, END_N, 12, m, 120)
    for m in (41, 53, 56, 60):
        note(HIT, END_N, 7, m, 100)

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
       (BUILD, 0.9)] + {
    # how the music leaves after the press: each ending rings out to the last frame
    "close": [(HIT - 0.1, 1.15), (HIT, 1.0), (TOTAL - 1.6, 1.0), (TOTAL - 0.7, 0.0), (TOTAL, 0.0)],
    "swell": [(HIT - 0.1, 1.1), (HIT, 0.75), (HIT + 2.2, 1.2), (TOTAL - 1.4, 0.6), (TOTAL - 0.2, 0.0), (TOTAL, 0.0)],
    "stop": [(HIT - 0.5, 1.2), (HIT - 0.45, 0.0), (HIT - 0.01, 0.0), (HIT, 1.15), (HIT + 2.0, 1.0),
             (TOTAL - 0.2, 0.0), (TOTAL, 0.0)],
    "rec": [(HIT, 1.0), (TOTAL - 0.2, 0.0), (TOTAL, 0.0)]}.get(
        FINALE, [(HIT - 0.1, 1.15), (HIT, 1.1), (HIT + 2.0, 1.0), (TOTAL - 0.2, 0.0), (TOTAL, 0.0)])
out *= np.interp(t, [p[0] for p in pts], [p[1] for p in pts])[:, None]
body = out[(t > START + 1) & (t < BUILD) & ~((t > P0 - 0.5) & (t < P1 + 0.5))]
out *= 0.092 / max(np.sqrt((body ** 2).mean()), 1e-9)
if FLARE:
    rng = np.random.default_rng(7)
    fs = 4.0                                    # the noise swell: low-passed noise opening up into the hit
    noise = rng.standard_normal(int(fs * SR))
    cut = np.linspace(0.01, 0.3, len(noise))
    lp = np.zeros(len(noise))
    for i in range(1, len(noise)):
        lp[i] = lp[i - 1] + cut[i] * (noise[i] - lp[i - 1])
    sw = lp * np.linspace(0, 1, len(lp)) ** 3
    if FINALE == "stop":                       # the swell stops with everything else
        sw[-int(0.45 * SR):] = 0
    i0 = int((HIT - fs) * SR)
    out[i0:i0 + len(sw)] += (sw / max(np.abs(sw).max(), 1e-9) * 0.22)[:, None]

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12)
    i0 = int(HIT * SR)
    tt = np.arange(n - i0) / SR
    env = np.clip(tt / 0.6, 0, 1) * np.exp(-tt / 6.0)       # the pad blooms in over 0.6 s
    pad = np.zeros((len(tt), 2))
    for m in [33, 45, 52, 57, 60, 64, 69, 72, 76]:      # A minor wide, shifted with the finale
        m += FINALE_SHIFT
        for side, cents in ((0, -6), (1, 6)):
            f = hz(m) * 2 ** (cents / 1200)
            pad[:, side] += (sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6))
                             * (1.6 if m < 50 else 1.0))
    pad *= env[:, None]
    out[i0:] += pad / max(np.sqrt((pad[:int(2 * SR)] ** 2).mean()), 1e-9) * 0.05
    boom = np.sin(2 * np.pi * hz(33 + FINALE_SHIFT) * tt) * np.exp(-tt / 1.5) * np.clip(tt / 0.01, 0, 1)
    out[i0:] += (boom * 0.45)[:, None]
    bt = tt[:int(5 * SR)]
    f = hz(57 + FINALE_SHIFT)
    bell = (np.sin(2 * np.pi * f * bt) + 0.35 * np.sin(2 * np.pi * f * 2.76 * bt) * np.exp(-bt * 3)
            + 0.15 * np.sin(2 * np.pi * f * 5.40 * bt) * np.exp(-bt * 6)) * np.exp(-bt * 2.2) * np.clip(bt / 0.004, 0, 1)
    out[i0:i0 + len(bell)] += (bell * 0.14)[:, None]
    if FINALE == "close":
        out *= np.interp(t, [0, TOTAL - 1.6, TOTAL - 0.7, TOTAL], [1, 1, 0, 0])[:, None]
    else:                                      # the long ring-out, to the last frame
        out *= np.interp(t, [0, HIT + 1.5, TOTAL - 0.2, TOTAL], [1, 1, 0, 0])[:, None]
out = np.tanh(out / 0.95) * 0.95
with wave.open(OUT, "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"{STYLE}{' restart' if RESTART else ''}{' flare' if FLARE else ''}: {TOTAL:.1f} s, {len(EV)} notes; fight {FIGHT0:.2f}-{FIGHT1:.2f}; piano {P0:.2f}-{P1:.2f}; "
      f"build {BUILD:.2f}; hit {HIT:.2f}")
