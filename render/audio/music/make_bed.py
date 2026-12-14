"""The promo's background music, synthesized (no samples, no licence), in A minor at
120 BPM (one beat = the plan's 0.5 s), timed to the plan from its own sounds.json.

Two styles share the timeline, the chords (Am, F, Dm, E, one every 4 s) and the finale:
  pulse   a plucked arpeggio (eighths, then sixteenths), a pulsing bass, a soft pad
  piano   a soft piano in broken chords over a slow string pad
  celesta a celesta in arpeggios over the strings
  cello   a cello figure in eighths, piano notes on top, the strings
  guitar  a fingerpicked nylon guitar over the strings, strummed in the build
  heartbeat  a repeated high piano A like a clock, a low heartbeat, rising strings; ends
          on a sudden stop, then a deep chord swells in on the press, in a hall
  violin  a solo violin in sixteenths from the start, Baroque figures (broken chords around
          a high pedal, scale runs), a bowed cello line, a string pad, tremolo in the build; ends on a full string chord with the violin holding a high E, in a hall
  vivaldi in the manner of a Vivaldi concerto: string-orchestra ritornelli (loud, then
          echoed soft) and violin solo episodes, chords falling by fifths; ends on a
          Baroque close (two short E chords, a long A minor), in a hall
  epic    a choir-like pad, brass swells, low drums; ends on two stabs and a full
          brass-and-choir chord on the press, in a hall

Both: silent under the title; about 60% under the 0 A.D. fight; under Für Elise only A
and E (the piano's key), still audible; the finale builds over the last 8 s before the
key press that brings up the PolyKybd mark (F, Dm, F, E, a swell of noise), then a wide
A minor with a low A, a low boom and one deep bell, cut short before the end.

    python make_bed.py <sounds.json> <out.wav> <total_s> [pulse|piano|celesta|cello|guitar|heartbeat|epic|violin|vivaldi]"""
import json
import sys
import wave

import numpy as np

SR = 48000
snd = json.load(open(sys.argv[1]))
TOTAL = float(sys.argv[3])
STYLE = sys.argv[4] if len(sys.argv) > 4 else "pulse"
zd = sorted(s["t"] for s in snd if "zeroad" in s.get("path", "") and "day_" not in s.get("path", ""))
pi = sorted(s["t"] for s in snd if "piano" in s.get("path", ""))
_ph = [s for s in snd if s.get("midi_phrase")]          # the MIDI scene's phrase (one sound file)
if not pi and _ph:
    pi = [_ph[0]["t"], _ph[0]["t"] + _ph[0]["dur"] - 1.6]
FIGHT0, FIGHT1 = zd[0], zd[-1]                       # first and last battle sound
P0, P1 = pi[0], pi[-1] + 1.6                          # Für Elise in and out
HIT = max(s["t"] for s in snd if s.get("sound") == "key" and s.get("key") == "0,0")
BEAT, BAR = 0.5, 2.0
START = 5.0                                           # after the title
BUILD = HIT - 8.0                                     # the finale's build starts here
n = int((TOTAL + 1) * SR)
t = np.arange(n) / SR
Lc, Rc = np.zeros(n), np.zeros(n)
rng = np.random.default_rng(7)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


CH = {"Am": [57, 60, 64, 69], "F": [53, 57, 60, 65], "Dm": [50, 57, 62, 65], "E": [52, 59, 64, 68]}
ROOT = {"Am": 45, "F": 41, "Dm": 38, "E": 40}
LOOP = ["Am", "F", "Dm", "E"]


def chord_at(x):
    if x >= BUILD:
        left = HIT - x
        return "F" if left > 6 else "Dm" if left > 4 else "F" if left > 2 else "E"
    if P0 - 4.0 <= x < P0:
        return "E"                                     # into Für Elise
    return LOOP[int(max(x - START, 0) // 4.0) % 4]


def under_piano(x):
    return P0 <= x < P1 + 0.5


def put(sig, at, pan=0.0, gain=1.0):
    i0 = int(at * SR)
    if i0 >= n or i0 + len(sig) <= 0:
        return
    k_ = min(len(sig), n - i0)
    Lc[i0:i0 + k_] += sig[:k_] * gain * np.cos((pan + 1) * np.pi / 4)
    Rc[i0:i0 + k_] += sig[:k_] * gain * np.sin((pan + 1) * np.pi / 4)


def pad_voice(m, dur, attack, release, cents, bright=5, vib=0.0):
    tt = np.arange(int(dur * SR)) / SR
    f = hz(m) * 2 ** (cents / 1200) * (1 + vib * np.sin(2 * np.pi * 5.0 * tt))
    ph = 2 * np.pi * np.cumsum(f) / SR
    v = sum(np.sin(k * ph + k) / k ** 1.6 for k in range(1, bright + 1))
    env = np.clip(tt / attack, 0, 1) * np.clip((dur - tt) / release, 0, 1)
    return v * env * env * (3 - 2 * env)


def pluck(f, dur=0.3, bright=8, decay=1.0):
    """A plucked synth note: harmonics that die away faster the higher they are."""
    tt = np.arange(int(dur * SR)) / SR
    v = sum(np.sin(2 * np.pi * f * k * tt) / k * np.exp(-tt * (6 + 3 * k) / decay) for k in range(1, bright + 1))
    return v * np.clip(tt / 0.002, 0, 1)


def piano_tone(f, dur=2.5):
    """A soft piano tone: six partials with their own decays (as audio/piano/make_tones.py),
    a slower attack and a darker top for a felt-piano sound."""
    tt = np.arange(int(dur * SR)) / SR
    y = sum(a * np.sin(2 * np.pi * f * k * tt * (1 + 0.0004 * k * k)) * np.exp(-tt * (1.2 + 1.6 * k))
            for k, a in enumerate([1.0, 0.45, 0.2, 0.1, 0.05, 0.03], 1))
    return y * np.clip(tt / 0.012, 0, 1)


# ---- the style's own layers -----------------------------------------------------------
if STYLE == "pulse":
    # a soft pad under everything (not under the piano)
    for b0 in np.arange(START - BAR, BUILD, BAR):
        if under_piano(b0 + 0.1):
            continue
        for m in CH[chord_at(b0 + 0.01)]:
            for pan_, cents in ((-0.8, -6), (0.8, 6)):
                put(pad_voice(m, BAR + 1.4, 0.9, 0.9, cents, bright=4), b0 - 0.6, pan_, 0.03)
    # the arpeggio: eighths from the start, sixteenths from the websites and in the build
    ARP = [0, 2, 3, 1, 2, 3, 1, 2]                     # chord tones, an octave up
    step = BEAT / 4
    for b in np.arange(START, HIT - 0.01, step):
        q = int(round((b - START) / step))
        every = 2 if b < 25.4 else 1
        if q % every:
            continue
        k = q // every
        if under_piano(b):
            m = [57, 64, 69, 64][k % 4] + 12           # only A and E under Für Elise
            g = 0.5
        else:
            m = CH[chord_at(b)][ARP[k % len(ARP)]] + 12
            g = 1.0
        grow = 1.0 + 1.2 * max(0.0, (b - BUILD) / (HIT - BUILD))
        bright = 6 if b < BUILD else 6 + int(6 * (b - BUILD) / (HIT - BUILD))
        accent = 1.0 if k % 4 == 0 else 0.75
        put(pluck(hz(m), bright=bright), b, 0.3 * np.sin(k * 0.9), 0.035 * g * accent * grow)
    # a pulsing bass in eighths from the browser on
    for b in np.arange(25.0, HIT - 0.01, BEAT / 2):
        if under_piano(b):
            continue
        tt = np.arange(int(0.22 * SR)) / SR
        f = hz(ROOT[chord_at(b)])
        put((np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt / 0.09)
            * np.clip(tt / 0.004, 0, 1), b, 0.0, 0.16)
    # under Für Elise: a quiet A-E drone
    for m in (45, 52):
        for pan_, cents in ((-0.6, -5), (0.6, 5)):
            put(pad_voice(m, P1 - P0 + 2.0, 1.2, 1.2, cents, bright=4), P0 - 0.3, pan_, 0.05)

elif STYLE == "piano":
    # the strings: a slow pad with a vibrato, from the GIMP scene on
    for b0 in np.arange(15.6 - BAR, BUILD, BAR):
        if under_piano(b0 + 0.1):
            continue
        for m in CH[chord_at(b0 + 0.01)][:3] + [CH[chord_at(b0 + 0.01)][0] - 12]:
            for pan_, cents in ((-0.7, -7), (0.7, 7)):
                put(pad_voice(m, BAR + 1.6, 1.2, 1.0, cents, bright=9, vib=0.004), b0 - 0.8, pan_, 0.018)
    # the piano: broken chords, quarters to the browser, eighths after; root low on bar starts
    PAT = [0, 2, 1, 3, 2, 1, 3, 2]
    step = BEAT / 2
    for b in np.arange(START, BUILD - 0.01, step):
        if under_piano(b) or under_piano(b + 1.5):
            continue
        q = int(round((b - START) / step))
        every = 2 if b < 25.4 else 1
        if q % every:
            continue
        k = q // every
        name = chord_at(b)
        m = CH[name][PAT[k % len(PAT)]] + 12
        put(piano_tone(hz(m)), b, 0.25 * np.sin(k * 0.7), 0.05 * (1.0 if k % 4 == 0 else 0.8))
        if abs((b - START) % 4.0) < 0.01:              # the chord's root, low, on each change
            put(piano_tone(hz(ROOT[name] + 12), 3.5), b, -0.1, 0.06)
    # under Für Elise: the strings hold A and E
    for m in (45, 57, 64):
        for pan_, cents in ((-0.6, -6), (0.6, 6)):
            put(pad_voice(m, P1 - P0 + 2.0, 1.5, 1.2, cents, bright=9, vib=0.004), P0 - 0.3, pan_, 0.03)
    # the build: piano octaves in eighths, getting louder
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 2):
        name = chord_at(b)
        grow = 1.0 + 1.5 * (b - BUILD) / (HIT - BUILD)
        put(piano_tone(hz(ROOT[name] + 24)), b, -0.2, 0.04 * grow)
        put(piano_tone(hz(ROOT[name] + 36)), b + BEAT / 4, 0.2, 0.03 * grow)

elif STYLE in ("celesta", "cello", "guitar"):
    TOP = {"Am": 76, "F": 77, "Dm": 77, "E": 80}

    def strings(from_t, gain):
        for b0 in np.arange(from_t - BAR, BUILD, BAR):
            if under_piano(b0 + 0.1):
                continue
            nm = chord_at(b0 + 0.01)
            for m in CH[nm][:3] + [CH[nm][0] - 12]:
                for pan_, cents in ((-0.7, -7), (0.7, 7)):
                    put(pad_voice(m, BAR + 1.6, 1.2, 1.0, cents, bright=9, vib=0.004), b0 - 0.8, pan_, gain)
        for m in (45, 57, 64):                         # under Für Elise: A and E held
            for pan_, cents in ((-0.6, -6), (0.6, 6)):
                put(pad_voice(m, P1 - P0 + 2.0, 1.5, 1.2, cents, bright=9, vib=0.004), P0 - 0.3, pan_, 0.03)

    def celesta(f, dur=1.6):
        tt = np.arange(int(dur * SR)) / SR
        return (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt) * np.exp(-tt * 4)
                + 0.08 * np.sin(6 * np.pi * f * tt) * np.exp(-tt * 8)) * np.exp(-tt * 2.6) * np.clip(tt / 0.003, 0, 1)

    def cello(f, dur=0.24, attack=0.04):
        tt = np.arange(int(dur * SR)) / SR
        ph = 2 * np.pi * f * np.cumsum(1 + 0.003 * np.sin(2 * np.pi * 5.5 * tt)) / SR
        v = sum(np.sin(k * ph) / k ** 1.1 for k in range(1, 9))
        return v * np.clip(tt / attack, 0, 1) * np.clip((dur - tt) / 0.06, 0, 1)

    def nylon(f, dur=1.8):
        tt = np.arange(int(dur * SR)) / SR
        v = sum(np.sin(2 * np.pi * f * k * tt * (1 + 0.0003 * k * k)) / k ** 1.2 * np.exp(-tt * (1.5 + 1.3 * k))
                for k in range(1, 11))
        return v * np.clip(tt / 0.002, 0, 1)

    if STYLE == "celesta":
        strings(15.6, 0.016)
        ARP = [0, 1, 2, 3, 2, 1, 3, 2]
        for b in np.arange(START, BUILD - 0.01, BEAT / 2):
            if under_piano(b) or under_piano(b + 1.0):
                continue
            k = int(round((b - START) / (BEAT / 2)))
            if b < 15.6 and k % 2:
                continue                               # quarters at first
            nm = chord_at(b)
            put(celesta(hz(CH[nm][ARP[k % 8]] + 24)), b, 0.35 * np.sin(k * 0.8), 0.045 * (1.0 if k % 4 == 0 else 0.8))
            if abs((b - START) % 4.0) < 0.01:
                put(piano_tone(hz(ROOT[nm] + 12), 3.5), b, 0.0, 0.05)
        for b in np.arange(BUILD, HIT - 0.01, BEAT / 4):   # sixteenths into the hit
            k = int(round((b - BUILD) / (BEAT / 4)))
            nm = chord_at(b)
            grow = 1.0 + 1.3 * (b - BUILD) / (HIT - BUILD)
            put(celesta(hz(CH[nm][ARP[k % 8]] + 24)), b, 0.35 * np.sin(k * 0.8), 0.035 * grow)
    elif STYLE == "cello":
        strings(START, 0.014)
        PAT = [0, 0, 7, 0, 0, 0, 12, 7]                 # root, root, fifth, root ... in eighths
        for b in np.arange(15.6, HIT - 0.01, BEAT / 2):
            if under_piano(b):
                continue
            k = int(round((b - 15.6) / (BEAT / 2)))
            nm = chord_at(b)
            step = 1 if b < BUILD else 2                # sixteenths in the build
            grow = 1.0 + 1.2 * max(0.0, (b - BUILD) / (HIT - BUILD))
            for j in range(step):
                put(cello(hz(ROOT[nm] + 12 + PAT[(k * step + j) % 8]), 0.24 / step + 0.02), b + j * BEAT / 4,
                    -0.15, 0.03 * grow * (1.0 if (k * step + j) % 4 == 0 else 0.8))
        for b0 in np.arange(START, BUILD - 0.01, 4.0):  # a piano note on top of each chord
            if under_piano(b0) or under_piano(b0 + 3.0):
                continue
            nm = chord_at(b0 + 0.01)
            put(piano_tone(hz(TOP[nm]), 3.5), b0, 0.2, 0.05)
            put(piano_tone(hz(TOP[nm] - 12), 3.5), b0 + 2.0, 0.2, 0.035)
    else:                                               # guitar
        strings(15.6, 0.013)
        PICK = [0, 2, 1, 3, 2, 1]                       # bass, then the upper strings, in eighths
        for b in np.arange(START, BUILD - 0.01, BEAT / 2):
            if under_piano(b) or under_piano(b + 1.0):
                continue
            k = int(round((b - START) / (BEAT / 2)))
            nm = chord_at(b)
            if k % 8 == 0:
                put(nylon(hz(ROOT[nm] + 12)), b, -0.2, 0.07)
            else:
                put(nylon(hz(CH[nm][PICK[k % 6]] + 12)), b, 0.2 * np.sin(k), 0.05)
        for b in np.arange(BUILD, HIT - 0.01, BEAT / 2):   # strummed in the build
            nm = chord_at(b)
            grow = 1.0 + 1.2 * (b - BUILD) / (HIT - BUILD)
            for j, m in enumerate([ROOT[nm] + 12] + CH[nm]):
                put(nylon(hz(m + 12), 1.0), b + j * 0.012, -0.3 + 0.15 * j, 0.03 * grow)

elif STYLE in ("heartbeat", "epic"):
    TOP = {"Am": 76, "F": 77, "Dm": 77, "E": 80}

    def strings2(from_t, gain, up=0):
        for b0 in np.arange(from_t - BAR, BUILD, BAR):
            if under_piano(b0 + 0.1):
                continue
            nm = chord_at(b0 + 0.01)
            for m in CH[nm][:3] + [CH[nm][0] - 12] + ([TOP[nm]] if b0 > 40 else []):
                for pan_, cents in ((-0.7, -7), (0.7, 7)):
                    put(pad_voice(m + up, BAR + 1.6, 1.2, 1.0, cents, bright=9, vib=0.004), b0 - 0.8, pan_, gain)
        for m in (45, 57, 64):                         # under Für Elise: A and E held
            for pan_, cents in ((-0.6, -6), (0.6, 6)):
                put(pad_voice(m, P1 - P0 + 2.0, 1.5, 1.2, cents, bright=9, vib=0.004), P0 - 0.3, pan_, 0.03)

    def thump(f0=60, dur=0.35, noise=0.0):
        """A low drum: a sine that falls in pitch, a little noise on the strike."""
        tt = np.arange(int(dur * SR)) / SR
        f = f0 * (1 + 0.8 * np.exp(-tt / 0.03))
        v = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (dur / 3))
        return v + noise * rng.standard_normal(len(tt)) * np.exp(-tt / 0.02)

    if STYLE == "heartbeat":
        strings2(START, 0.022)
        # the clock: a high A on the piano, again and again; eighths from Blender, sixteenths in the build
        for b in np.arange(15.6, HIT - 0.01, BEAT / 4):
            if under_piano(b):
                continue
            q = int(round((b - 15.6) / (BEAT / 4)))
            every = 4 if b < 25.4 else (2 if b < BUILD else 1)
            if q % every:
                continue
            grow = 1.0 + 1.0 * max(0.0, (b - BUILD) / (HIT - BUILD))
            put(piano_tone(hz(81 if (q // every) % 4 else 76), 1.2), b, 0.3, 0.03 * grow)
        # the heartbeat: lub-dub at each bar from the browser, each beat in the build
        for b in np.arange(25.0, HIT - 0.01, BEAT):
            if under_piano(b):
                continue
            if b < BUILD and int(round((b - 25.0) / BEAT)) % 4:
                continue
            grow = 1.0 + 0.8 * max(0.0, (b - BUILD) / (HIT - BUILD))
            put(thump(55, 0.3), b, 0.0, 0.22 * grow)
            put(thump(50, 0.3), b + 0.18, 0.0, 0.15 * grow)
    else:                                               # epic
        # a choir-like pad: the harmonics shaped by the formants of an "ah"
        def choir(m, dur, attack=1.0):
            tt = np.arange(int(dur * SR)) / SR
            f = hz(m) * (1 + 0.005 * np.sin(2 * np.pi * 5.2 * tt + m))
            ph = 2 * np.pi * np.cumsum(f) / SR
            v = 0
            for k in range(1, 24):
                fk = hz(m) * k
                a = sum(g * np.exp(-((fk - F) / W) ** 2) for F, W, g in ((700, 150, 1.0), (1200, 200, 0.6), (2600, 300, 0.25)))
                v = v + (0.15 / k + a) * np.sin(k * ph)
            env = np.clip(tt / attack, 0, 1) * np.clip((dur - tt) / 0.8, 0, 1)
            return v * env

        def brass(m, dur, attack=0.5):
            tt = np.arange(int(dur * SR)) / SR
            bright = np.clip(tt / attack, 0, 1)
            v = sum(np.sin(2 * np.pi * hz(m) * k * tt) / k * bright ** (k * 0.4) for k in range(1, 13))
            return v * np.clip(tt / 0.08, 0, 1) * np.clip((dur - tt) / 0.4, 0, 1)

        for b0 in np.arange(START - BAR, BUILD, BAR):
            if under_piano(b0 + 0.1):
                continue
            nm = chord_at(b0 + 0.01)
            for i, m in enumerate(CH[nm][:3]):
                put(choir(m, BAR + 1.4), b0 - 0.6, -0.5 + 0.5 * i, 0.02)
        for m in (57, 64):                             # under Für Elise: the choir hums A and E
            put(choir(m, P1 - P0 + 2.0, 1.5), P0 - 0.3, -0.3 if m == 57 else 0.3, 0.06)
        for b0 in np.arange(40.0, BUILD - 0.01, 4.0):  # brass swells on the chord changes
            if under_piano(b0) or under_piano(b0 + 3.0):
                continue
            nm = chord_at(b0 + 0.01)
            for m in [ROOT[nm] + 12] + CH[nm][:2]:
                put(brass(m, 2.6, 1.2), b0, 0.0, 0.012)
        for b in np.arange(25.0, HIT - 0.01, BEAT / 2):   # low drums: 1 and 2+ of each bar, eighths in the build
            if under_piano(b):
                continue
            q = int(round((b - 25.0) / (BEAT / 2)))
            if b < BUILD and q % 8 not in (0, 3):
                continue
            grow = 1.0 + 1.0 * max(0.0, (b - BUILD) / (HIT - BUILD))
            put(thump(70, 0.45, 0.15), b, 0.1 * np.sin(q), 0.2 * grow)

elif STYLE == "violin":
    def violin(m, dur, attack=0.12, release=0.15, vib=0.006):
        """A bowed violin note: a bright harmonic stack through two body resonances, a
        vibrato that comes in after the attack, a little bow noise."""
        tt = np.arange(int(dur * SR)) / SR
        depth = vib * np.clip((tt - 0.15) / 0.3, 0, 1)
        f = hz(m) * (1 + depth * np.sin(2 * np.pi * 5.6 * tt))
        ph = 2 * np.pi * np.cumsum(f) / SR
        v = 0
        for k in range(1, 16):
            fk = hz(m) * k
            body = 0.4 + np.exp(-((fk - 480) / 180) ** 2) + 0.8 * np.exp(-((fk - 2900) / 700) ** 2)
            v = v + body / k * np.sin(k * ph)
        v = v + 0.02 * rng.standard_normal(len(tt)) * np.exp(-tt / 0.05)
        return v * np.clip(tt / attack, 0, 1) * np.clip((dur - tt) / release, 0, 1)

    def pizz(f, dur=0.6):
        tt = np.arange(int(dur * SR)) / SR
        v = sum(np.sin(2 * np.pi * f * k * tt) / k * np.exp(-tt * (6 + 4 * k)) for k in range(1, 7))
        return v * np.clip(tt / 0.002, 0, 1)

    # the string pad from the start (as the piano style), quieter
    for b0 in np.arange(START - BAR, BUILD, BAR):
        if under_piano(b0 + 0.1):
            continue
        nm = chord_at(b0 + 0.01)
        for m in CH[nm][:3] + [CH[nm][0] - 12]:
            for pan_, cents in ((-0.7, -7), (0.7, 7)):
                put(pad_voice(m, BAR + 1.6, 1.2, 1.0, cents, bright=9, vib=0.004), b0 - 0.8, pan_, 0.012)
    for m in (45, 57, 64):                             # under Für Elise: A and E held
        for pan_, cents in ((-0.6, -6), (0.6, 6)):
            put(pad_voice(m, P1 - P0 + 2.0, 1.5, 1.2, cents, bright=9, vib=0.004), P0 - 0.3, pan_, 0.03)
    # the solo violin from the start, in the Baroque manner, in sixteenths: each 2 s bar is
    # a broken chord across the strings around a high pedal note, then a scale run (A harmonic
    # minor) up or down to the next chord; higher after 60 s. Under it a bowed cello line.
    SCALE = [69, 71, 72, 74, 76, 77, 80, 81, 83, 84, 86, 88, 89, 92, 93, 95, 96]

    def near(m):
        return min(range(len(SCALE)), key=lambda i: abs(SCALE[i] - m))

    s16 = BEAT / 4
    for bar0 in np.arange(START, BUILD - 0.01, BAR):
        if under_piano(bar0) or under_piano(bar0 + BAR):
            continue
        nm = chord_at(bar0 + 0.01)
        nxt = chord_at(bar0 + BAR + 0.01)
        up = 12 if bar0 > 60 else 0
        c = CH[nm]
        pedal = c[3] + 12                             # the chord's top note, an octave up
        # 8 sixteenths of broken chord: low, pedal, mid, pedal, high, pedal, mid, pedal
        notes = [c[1] + 12, pedal, c[2] + 12, pedal, c[1] + 24, pedal, c[2] + 12, pedal]
        # 8 sixteenths of scale run towards the next chord's top note
        i0, i1 = near(notes[-1]), near(CH[nxt][3] + 12)
        if i0 == i1:
            i1 = i0 + 4
        stepd = 1 if i1 > i0 else -1
        run = [SCALE[min(max(i0 + stepd * (k + 1), 0), len(SCALE) - 1)] for k in range(8)]
        line = notes + run
        for k, m in enumerate(line):
            at = bar0 + k * s16
            put(violin(m + up, s16 + 0.03, attack=0.008, release=0.02, vib=0.0), at, 0.15,
                (0.02 if bar0 < 15.6 else 0.024) * (1.0 if k % 4 == 0 else 0.78))
        # the cello: the root in half notes, bowed
        for h in (0, 1):
            put(violin(ROOT[nm] + 12, BEAT * 2 + 0.05, attack=0.06, release=0.1, vib=0.003), bar0 + h * BEAT * 2,
                -0.25, 0.02)
    # the build: the violin in tremolo on A and E, getting louder
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 4):
        q = int(round((b - BUILD) / (BEAT / 4)))
        grow = 1.0 + 1.5 * (b - BUILD) / (HIT - BUILD)
        put(violin([81, 76][(q // 8) % 2], BEAT / 4 + 0.03, attack=0.01, release=0.02, vib=0.0), b, 0.15,
            0.018 * grow)

elif STYLE == "vivaldi":
    # in the manner of a Vivaldi concerto (an original piece, not a quotation): ritornelli
    # where the whole string orchestra drives in repeated eighths and runs, loud then
    # echoed softly, and solo episodes for the violin; the chords fall by fifths, 2 s each
    SEQ = ["Am", "Dm", "G", "C", "F", "Dm", "E", "Am"]
    VCH = {"Am": [57, 60, 64], "Dm": [50, 57, 62], "G": [55, 59, 62], "C": [55, 60, 64], "F": [53, 57, 60],
           "E": [52, 56, 59]}
    VROOT = {"Am": 33, "Dm": 38, "G": 43, "C": 36, "F": 41, "E": 40}
    SCALE = [57, 59, 60, 62, 64, 65, 68, 69, 71, 72, 74, 76, 77, 80, 81, 83, 84, 86, 88, 89, 92, 93]

    def vchord(x):
        if x >= BUILD or P0 - 4.0 <= x < P0:
            return chord_at(x)
        return SEQ[int(max(x - START, 0) // BAR) % len(SEQ)]

    def bowed(m, dur, attack=0.01, release=0.03, vib=0.0, harm=10):
        tt = np.arange(int(dur * SR)) / SR
        depth = vib * np.clip((tt - 0.12) / 0.25, 0, 1)
        f = hz(m) * (1 + depth * np.sin(2 * np.pi * 5.6 * tt))
        ph = 2 * np.pi * np.cumsum(f) / SR
        v = 0
        for k in range(1, harm + 1):
            fk = hz(m) * k
            body = 0.4 + np.exp(-((fk - 480) / 180) ** 2) + 0.8 * np.exp(-((fk - 2900) / 700) ** 2)
            v = v + body / k * np.sin(k * ph)
        v = v + 0.015 * rng.standard_normal(len(tt)) * np.exp(-tt / 0.03)
        return v * np.clip(tt / attack, 0, 1) * np.clip((dur - tt) / release, 0, 1)

    def section(m, dur, at, pan, gain, players=2):
        """A string section: two players a few cents apart."""
        for j in range(players):
            put(bowed(m + (0.08 if j else -0.08) / 1.0, dur, 0.012, 0.03, 0.0), at + 0.004 * j, pan, gain / players)

    def near(m):
        return min(range(len(SCALE)), key=lambda i: abs(SCALE[i] - m))

    def tutti(bar0, loud):
        """A ritornello bar: the violins in repeated eighths on the chord's top note with a
        sixteenth run up to the next bar, violas and cellos in repeated eighths below."""
        nm = vchord(bar0 + 0.01)
        c = VCH[nm]
        top = c[2] + 12
        g = 0.03 if loud else 0.013
        for e in range(8):                             # eighths
            at = bar0 + e * BEAT / 2
            if e < 6:
                section(top if e % 2 == 0 else top - 12 + 12 * (e == 4), BEAT / 2 - 0.04, at, 0.35, g)
            section(c[1], BEAT / 2 - 0.05, at, -0.1, g * 0.7)
            section(VROOT[nm] + 12, BEAT / 2 - 0.05, at, -0.4, g * 0.9)
        i = near(top)
        for k in range(4):                             # the run into the next bar, in sixteenths
            section(SCALE[min(i + k + 1, len(SCALE) - 1)], BEAT / 4 - 0.02, bar0 + 1.5 + k * BEAT / 4, 0.35, g)

    def solo(bar0, high):
        """A solo bar: the violin in sixteenths, a broken chord around a high pedal and a
        scale run; the orchestra quietly on the beat."""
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
            put(bowed(m + up, BEAT / 4 + 0.02, 0.006, 0.02, 0.0, harm=12), bar0 + k * BEAT / 4, 0.1,
                0.026 * (1.0 if k % 4 == 0 else 0.8))
        for e in range(4):                             # the orchestra on the beat, quietly
            section(c[1], 0.2, bar0 + e * BEAT, -0.2, 0.008)
            section(VROOT[nm] + 12, 0.2, bar0 + e * BEAT, -0.4, 0.01)

    # the form: ritornello, solo, ritornello, solo higher, ritornello ...; loud bars echoed soft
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
    # into Für Elise: two bars of E, held; under it the strings hold A and E
    for m in (52, 59, 64, 68):
        section(m, 4.2, P0 - 4.0, 0.0, 0.012)
    for m in (45, 57, 64):
        for pan_, cents in ((-0.6, -6), (0.6, 6)):
            put(pad_voice(m, P1 - P0 + 2.0, 1.5, 1.2, cents, bright=9, vib=0.004), P0 - 0.3, pan_, 0.009)
    # the build: the whole orchestra in tremolo sixteenths through F, Dm, F, E, a rising scale on top
    for b in np.arange(BUILD, HIT - 0.01, BEAT / 4):
        q = int(round((b - BUILD) / (BEAT / 4)))
        nm = chord_at(b)
        grow = 0.6 + 1.0 * (b - BUILD) / (HIT - BUILD)
        c = CH[nm]
        section(c[2] + 12, BEAT / 4 - 0.01, b, 0.3, 0.012 * grow)
        section(c[1], BEAT / 4 - 0.01, b, -0.1, 0.01 * grow)
        section(ROOT[nm] + 12, BEAT / 4 - 0.01, b, -0.4, 0.012 * grow)
        if q % 2 == 0:                                 # the violins climb a scale over the 8 s
            put(bowed(SCALE[min(7 + q // 4, len(SCALE) - 1)] + 12, BEAT / 2, 0.01, 0.03, 0.0, harm=12), b, 0.15,
                0.014 * grow)

# ---- the build (both): the pad swelling through F, Dm, F, E, and a noise swell ------------
for j, b0 in enumerate(np.arange(BUILD, HIT - 0.01, BAR)):
    name = chord_at(b0 + 0.01)
    for m in CH[name] + [CH[name][0] + 12]:
        for pan_, cents in ((-0.8, -6), (0.8, 6)):
            put(pad_voice(m, BAR + 0.3, BAR * 0.8, 0.3, cents, bright=7 if STYLE == "piano" else 5,
                          vib=0.004 if STYLE == "piano" else 0.0), b0, pan_, 0.022 * (1 + 0.8 * j))
rs = int(4.0 * SR)
noise = rng.standard_normal(rs)
cut = np.linspace(0.01, 0.3, rs)
lp = np.zeros(rs)
for i in range(1, rs):
    lp[i] = lp[i - 1] + cut[i] * (noise[i] - lp[i - 1])
put(lp * np.linspace(0, 1, rs) ** 3, HIT - 4.0, 0.0, 0.14)


# ---- the hit: each style's ending (the older styles share one) -------------------------

def bell(f, dur=2.2):
    tt = np.arange(int(dur * SR)) / SR
    s = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3)
         + 0.15 * np.sin(2 * np.pi * f * 5.40 * tt) * np.exp(-tt * 6))
    return s * np.exp(-tt * 2.2) * np.clip(tt / 0.004, 0, 1)


def wide_chord(at, notes, gain_low, gain, tau=6.0, attack=0.05):
    tt = np.arange(int((TOTAL - at + 0.5) * SR)) / SR
    env = np.clip(tt / attack, 0, 1) * np.exp(-tt / tau)
    for m in notes:
        for pan_, cents in ((-0.8, -6), (0.8, 6)):
            f = hz(m) * 2 ** (cents / 1200)
            put(sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6)) * env, at, pan_,
                gain_low if m < 50 else gain)


if STYLE == "heartbeat":
    # the ending: everything stops a quarter second before the key press (the level cuts it),
    # then a deep A minor swells in on the press, a low boom, the clock's A rings once
    wide_chord(HIT, [33, 45, 52, 57, 60, 64], 0.09, 0.05, tau=5.0, attack=0.6)
    tt = np.arange(int(3.0 * SR)) / SR
    put(np.sin(2 * np.pi * 45 * tt) * np.exp(-tt / 1.5) * np.clip(tt / 0.01, 0, 1), HIT, 0.0, 0.6)
    put(piano_tone(hz(81), 4.0), HIT + 0.02, 0.3, 0.06)
elif STYLE == "vivaldi":
    # the ending: a Baroque close, two short tutti chords on E, then a long A minor on the press
    for at in (HIT - 1.0, HIT - 0.5):
        for m in (40, 52, 56, 59, 64, 68, 76):
            section(m, 0.32, at, 0.0, 0.03)
    for m in (33, 45, 52, 57, 60, 64, 69, 76, 81):
        section(m, TOTAL - HIT - 0.4, HIT, -0.3 + 0.07 * (m % 9), 0.028)
    tt = np.arange(int(3.0 * SR)) / SR
    put(np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 1.2) * np.clip(tt / 0.01, 0, 1), HIT, 0.0, 0.4)
elif STYLE == "violin":
    # the ending: a full string chord on the press, a low boom, the violin holding a high E
    wide_chord(HIT, [33, 45, 52, 57, 60, 64, 69], 0.08, 0.05, tau=5.0, attack=0.08)
    tt = np.arange(int(3.0 * SR)) / SR
    put(np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 1.2) * np.clip(tt / 0.01, 0, 1), HIT, 0.0, 0.5)
    put(violin(88, TOTAL - HIT - 0.3, attack=0.05, release=1.2, vib=0.008), HIT, 0.15, 0.04)
elif STYLE == "epic":
    # the ending: two short stabs on the last two beats, then the full chord on the press
    for at, g in ((HIT - 1.0, 0.7), (HIT - 0.5, 0.85)):
        for m in (45, 57, 60, 64):
            put(brass(m, 0.35, 0.05), at, 0.0, 0.02 * g)
        put(thump(55, 0.6, 0.3), at, 0.0, 0.35 * g)
    for m in (45, 52, 57, 60, 64, 69):
        put(brass(m, TOTAL - HIT + 0.5, 0.15), HIT, -0.4 + 0.16 * (m % 6), 0.018)
        put(choir(m + 12, TOTAL - HIT + 0.5, 0.3), HIT, 0.0, 0.006)
    put(thump(45, 2.5, 0.4), HIT, 0.0, 0.6)
    wide_chord(HIT, [33, 45], 0.07, 0.0)
else:
    def bell(f, dur=2.2):
        tt = np.arange(int(dur * SR)) / SR
        s = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3)
             + 0.15 * np.sin(2 * np.pi * f * 5.40 * tt) * np.exp(-tt * 6))
        return s * np.exp(-tt * 2.2) * np.clip(tt / 0.004, 0, 1)


    tt = np.arange(int((TOTAL - HIT + 0.5) * SR)) / SR
    env = np.clip(tt / 0.05, 0, 1) * np.exp(-tt / 6.0)
    for m in [33, 45, 52, 57, 60, 64, 69, 72, 76]:
        for pan_, cents in ((-0.8, -6), (0.8, 6)):
            f = hz(m) * 2 ** (cents / 1200)
            put(sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6)) * env, HIT, pan_,
                0.075 if m < 50 else 0.05)
    put(np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 1.2) * np.clip(tt / 0.01, 0, 1), HIT, 0.0, 0.5)
    put(bell(hz(57), 5.0), HIT, 0.0, 0.16)

# ---- the level over the video: (time, level) points, linear between them ---------------
pts = [(0, 0), (START, 0), (11.0, 0.7), (15.6, 0.8), (25.0, 0.9), (40.0, 1.0),
       (FIGHT0 - 2.0, 1.0), (FIGHT0 - 0.3, 1.05), (FIGHT0 + 0.4, 0.6), (FIGHT1, 0.6), (FIGHT1 + 1.5, 1.0),
       (P0 - 0.2, 0.95), (P0 + 1.0, 0.7), (P1, 0.7), (P1 + 2.0, 0.9),
       (BUILD, 0.8), (HIT - 0.1, 1.35), (HIT, 1.0), (TOTAL - 1.6, 1.0), (TOTAL - 0.7, 0.0), (TOTAL, 0.0)]
if STYLE == "heartbeat":
    pts = [p for p in pts if not (HIT - 0.3 < p[0] < HIT + 0.01)]
    pts += [(HIT - 0.3, 1.3), (HIT - 0.25, 0.0), (HIT - 0.01, 0.0), (HIT, 1.0)]
    pts.sort()
lev = np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
out = np.stack([Lc * lev, Rc * lev], 1)
if STYLE in ("heartbeat", "epic", "violin", "vivaldi"):
    ir_t = np.arange(int(2.8 * SR)) / SR
    for ch in range(2):
        ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.5)
        ir /= np.sqrt((ir ** 2).sum())
        m_ = len(out) + len(ir)
        nfft = 1 << (m_ - 1).bit_length()
        wet = np.fft.irfft(np.fft.rfft(out[:, ch], nfft) * np.fft.rfft(ir, nfft), nfft)[:len(out)]
        out[:, ch] = out[:, ch] + 0.35 * wet
    if STYLE == "heartbeat":                           # the stop stays silent, echo and all
        gap = (t > HIT - 0.25) & (t < HIT - 0.01)
        out[gap] = 0.0
        ramp = (t >= HIT - 0.3) & (t <= HIT - 0.25)
        out[ramp] *= np.linspace(1, 0, ramp.sum())[:, None]
# scaled by the loudest point before the build (headroom for the finale); a soft limiter
# keeps the finale's peak under full scale
out = out / max(np.abs(out[t < BUILD]).max(), 1e-6) * 0.5
if STYLE == "vivaldi":
    # short bowed notes make high peaks: match the body's average loudness to the other
    # styles (about -20.7 dB) instead, the limiter below takes the peaks
    body = out[(t > START + 1) & (t < BUILD) & ~((t > P0 - 0.5) & (t < P1 + 0.5))]
    out = out * (0.092 / max(np.sqrt((body ** 2).mean()), 1e-9))
    out *= np.interp(t, [BUILD, BUILD + 0.5], [1.0, 0.6])[:, None]   # the finale level as the others
out = np.tanh(out / 0.95) * 0.95
with wave.open(sys.argv[2], "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"{STYLE}: {TOTAL:.1f} s; fight {FIGHT0:.2f}-{FIGHT1:.2f}; piano {P0:.2f}-{P1:.2f}; build {BUILD:.2f}; hit {HIT:.2f}")
