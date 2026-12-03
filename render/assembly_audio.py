"""The assembly video's soundtrack: an original piece at 96 bpm plus sound effects on the
video's own events.

    <python with numpy> render/assembly_audio.py <events.json> <out.wav> [sf2]

<events.json> comes from assembly_video.py with PK_EVENTS set (every part's landing, the
flex plugs and the phase times). The sf2 defaults to FluidR3_GM (MIT licence, Debian's
fluid-soundfont-gm); the music is written here as a MIDI file and played through
FluidSynth, the effects are numpy, and the key strokes are the CC0 samples in
render/audio/keys. So nothing in the result needs a credit.

At 96 bpm one bar is 2.5 s, and the video's phases fall on bar lines: the board turns
over at bar 5 (12.5 s), the switches start in bar 11, it turns over again at bar 16
(40 s), the plugs run through bars 17 to 19, the case comes in at bar 21 (52.4 s) and the
camera pulls back at bar 23 (57.6 s). The piece is in D minor, in half time, for an
orchestra over a string ostinato (FluidR3's choir, strings, brass, horn, contrabass,
piano, timpani and taiko):

  bar   0     intro: low strings and the choir, the bare board comes down
  bars  1-5   the bottom side, calm: pads, choir and sparkles only (Dm Bb F C)
  bar   5     the first turn: a timpani roll and the choir (Gm)
  bars  6-7   the top side: the ostinato and low piano hits start (Bb C)
  bars  7-11  spacer, plate, diffuser: taiko, timpani and the choir come in, toms into bar 11
  bars 11-16  switches, stems, displays, keycaps: brass chords and the horn theme
  bar  16     the turn back: the choir and a roll (Gm)
  bars 17-20  the plugs: the ostinato and the theme an octave lower, quietly
  bar  20     the turn up: a roll on Asus4
  bars 21-23  case and screws: the full orchestra, toms into the finale
  bars 23-26  the finale on both halves: horns and brass in octaves over Dm Bb C, then
              D major on the host cable's plug (65 s), held to the end

The effects, quiet under the music: a soft tick for each small part landing (thinned so
no two fall within 40 ms), a key stroke for each switch, a lighter click for stems and
keycaps, a glassy tick for each display, low thuds for the board, spacer, plate and case,
a whoosh for every turn of the board, a soft wind swoosh while each flex ribbon bends
into its socket, and a clean click (pure tones, no noise) for the two cables.

The space around it: halo and new-age pads under every bar, a church organ under the big
sections, crystal sparkles from the D minor pentatonic in the calm ones, FluidSynth's
reverb at its largest room, then space(): a 6 s synthetic hall and a ping-pong echo.
"""
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
BPM = 96
BEAT = 60 / BPM                       # 0.625 s
BAR = 4 * BEAT                        # 2.5 s
TPQ = 480

# ---- the music --------------------------------------------------------------------
# D minor, half-time: an orchestra over a string ostinato, big low hits on the bar's first
# beat, building through the assembly to a D major chord when the host cable plugs in
# (bar 26, 65 s). Chords as (bass root, chord tones).
CH = {"Dm": (38, [62, 65, 69]), "Bb": (34, [58, 62, 65]), "F": (41, [60, 65, 69]),
      "C": (36, [60, 64, 67]), "Gm": (43, [62, 67, 70]), "Asus4": (33, [62, 64, 69]),
      "A": (33, [61, 64, 69]), "D": (38, [62, 66, 69])}
PROG = ["Dm", "Dm", "Bb", "F", "C", "Gm", "Bb", "C", "Dm", "Bb", "F", "C", "Dm", "Bb", "F",
        "Bb", "Gm", "Dm", "Bb", "C", "Asus4", "Bb", "C", "Dm", "Bb", "C", "D", "D"]
SECTION = {}
for b in range(28):
    SECTION[b] = ("intro" if b < 1 else "bottom" if b < 5 else "turn" if b == 5 else "top" if b < 7
                  else "plate" if b < 11 else "keys" if b < 16 else "break" if b == 16 else "plugs" if b < 20
                  else "rise" if b == 20 else "case" if b < 23 else "final" if b < 26 else "end")
# how big each section is, 0..1
WEIGHT = {"intro": 0.25, "bottom": 0.4, "turn": 0.5, "top": 0.45, "plate": 0.65, "keys": 0.85,
          "break": 0.5, "plugs": 0.45, "rise": 0.7, "case": 0.8, "final": 1.0, "end": 1.0}
# the horn theme: (beat from its start, MIDI note, beats)
THEME = [(0, 69, 3), (3, 70, 1), (4, 74, 4), (8, 72, 3), (11, 70, 1), (12, 67, 4), (16, 65, 2), (18, 67, 2)]
FINALE = [(0, 74, 3), (3, 72, 1), (4, 70, 4), (8, 72, 2), (10, 74, 2), (12, 78, 4), (16, 74, 8)]

# General MIDI programs; channel 9 is the drum kit
PROGRAMS = {0: 52, 1: 48, 2: 61, 3: 43, 4: 49, 5: 60, 6: 0, 7: 47, 8: 116, 10: 94, 11: 19, 12: 98, 13: 88}
# choir, string ostinato, brass section, contrabass, slow strings, horn, piano, timpani, taiko
VOLUME = {0: 92, 1: 84, 2: 96, 3: 110, 4: 88, 5: 112, 6: 70, 7: 112, 8: 120, 10: 100, 11: 80, 12: 90, 13: 96}
# the space: halo pad (10) and new-age pad (13) under every bar, a church organ (11) under the
# big sections, crystal (12) sparkles from the D minor pentatonic in the calm ones
CRASH, TOM_LO, TOM_MID, TOM_HI, KICK = 49, 41, 45, 48, 35


def score():
    """[(seconds, channel, note, velocity, seconds long)] for the whole piece."""
    n = []
    spark = np.random.default_rng(11)

    def add(t, ch, note, vel, dur):
        n.append((t, ch, note, max(1, min(127, int(vel))), dur))

    for b, chord in enumerate(PROG):
        t0, sec = b * BAR, SECTION[b]
        root, tones = CH[chord]
        w = WEIGHT[sec]
        hold = BAR * (2 if b == 26 else 1.0)
        if b == 27:
            continue                                     # bar 26's chord rings through
        # slow strings and contrabass under everything
        for x in tones:
            add(t0, 4, x - 12, 40 + 50 * w, hold)
        add(t0, 3, root, 50 + 60 * w, hold)
        # the ostinato: eighths on root, fifth, octave, fifth, from the top side on (the
        # bottom side stays calm: pads, choir and sparkles only)
        if sec in ("top", "plate", "keys", "plugs", "case", "final"):
            r = root + 12
            for i in range(8):
                x = (r, r + 7, r + 12, r + 7)[i % 4]
                add(t0 + i * BEAT / 2, 1, x, 46 + 50 * w + (10 if i % 2 == 0 else 0), BEAT * 0.22)
        # the low hit on the bar's first beat: piano octaves, timpani, taiko
        if sec not in ("intro", "bottom"):
            add(t0, 6, root, 50 + 60 * w, BEAT * 2)
            add(t0, 6, root + 12, 40 + 60 * w, BEAT * 2)
        if sec in ("plate", "keys", "case", "final", "end"):
            add(t0, 7, root + 12 if root < 40 else root, 60 + 60 * w, BEAT)
            add(t0, 8, 38, 70 + 55 * w, BEAT)                         # taiko: big on 1,
            add(t0 + 1.5 * BEAT, 8, 45, 40 + 40 * w, BEAT * 0.5)       # soft on the and of 2,
            add(t0 + 2 * BEAT, 8, 41, 55 + 50 * w, BEAT)               # firm on 3
        # choir: from the plate on, and in the calm bars
        if sec in ("plate", "keys", "turn", "break", "rise", "final", "end", "intro", "bottom"):
            for x in tones:
                add(t0, 0, x, 35 + 70 * w, hold)
        # the space layers
        for x in tones:
            add(t0, 10, x, 50 + 40 * w, hold)
        add(t0, 13, tones[0] + 12, 45 + 30 * w, hold)
        add(t0, 13, root + 24, 40 + 30 * w, hold)
        if sec in ("plate", "keys", "case", "final", "end"):
            add(t0, 11, root + 12, 40 + 50 * w, hold)
            for x in tones:
                add(t0, 11, x - 12, 35 + 50 * w, hold)
        if sec in ("intro", "bottom", "turn", "top", "break", "plugs", "rise", "end"):
            pent = [74, 77, 79, 81, 84, 86, 89]
            for i in range(3 if sec != "end" else 5):
                add(t0 + spark.uniform(0, BAR - 0.3), 12, pent[spark.integers(len(pent))], spark.integers(40, 70), 1.2)
        # brass chords on 1 in the big sections
        if sec in ("keys", "case", "final", "end"):
            for x in tones:
                add(t0, 2, x - 12, 50 + 60 * w, BEAT * (6 if b == 26 else 1.8))
        # a timpani roll into each turn, the rise, the finale and the last chord
        if sec in ("turn", "rise", "break") or b in (22, 25):
            steps = 16
            for i in range(steps):
                add(t0 + BAR * 0.5 + i * BAR * 0.5 / steps, 7, 50 if root >= 40 else root + 12, 30 + 80 * i / steps, 0.1)
        # toms into the big sections, crashes on their downbeats
        if b in (10, 22, 25):
            for i, x in enumerate((TOM_HI, TOM_HI, TOM_MID, TOM_MID, TOM_LO, TOM_LO)):
                add(t0 + 2.5 * BEAT + i * BEAT / 4, 9, x, 70 + 8 * i, 0.15)
        if b in (5, 8, 11, 16, 20, 21, 23, 26):
            add(t0, 9, CRASH, 60 + 50 * w, 3.0)
    # the horn theme over the keys section (bars 11-15), quieter echo in the plugs (17-19)
    for beat, x, d in THEME:
        add(11 * BAR + beat * BEAT, 5, x, 96, d * BEAT)
    for beat, x, d in THEME[:6]:
        add(17 * BAR + beat * BEAT, 5, x - 12, 64, d * BEAT)
    # the finale: horns and brass in octaves, the last note held into the D major chord
    for beat, x, d in FINALE:
        add(23 * BAR + beat * BEAT, 5, x, 110, d * BEAT)
        add(23 * BAR + beat * BEAT, 2, x - 12, 90, d * BEAT)
    return n


def write_midi(path, notes):
    ev = []
    for t, ch, note, vel, dur in notes:
        ev.append((t, 1, 0x90 | ch, note, vel))
        ev.append((t + dur, 0, 0x80 | ch, note, 0))
    ev.sort()

    def vlq(x):
        b = [x & 0x7F]
        while x > 0x7F:
            x >>= 7
            b.insert(0, (x & 0x7F) | 0x80)
        return bytes(b)

    trk = bytearray(b"\x00\xff\x51\x03" + int(BEAT * 1e6).to_bytes(3, "big"))
    for ch, prog in PROGRAMS.items():
        trk += bytes([0, 0xC0 | ch, prog])
    for ch, vol in VOLUME.items():                    # channel volumes
        trk += bytes([0, 0xB0 | ch, 7, vol])
    last = 0
    for t, _, st, a, b in ev:
        tick = int(round(t / BEAT * TPQ))
        trk += vlq(max(0, tick - last)) + bytes([st, a, b])
        last = max(last, tick)
    trk += b"\x00\xff\x2f\x00"
    with open(path, "wb") as fh:
        fh.write(b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big")
                 + TPQ.to_bytes(2, "big"))
        fh.write(b"MTrk" + len(trk).to_bytes(4, "big") + trk)


def read_wav(path):
    with wave.open(path) as w:
        n, ch, sr = w.getnframes(), w.getnchannels(), w.getframerate()
        a = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    a = a.reshape(-1, ch)
    if ch == 1:
        a = np.repeat(a, 2, axis=1)
    if sr != SR:                                     # linear resample, good enough for clicks
        x = np.linspace(0, len(a) - 1, int(len(a) * SR / sr))
        a = np.stack([np.interp(x, np.arange(len(a)), a[:, c]) for c in range(2)], 1)
    return a


# ---- the effects ------------------------------------------------------------------
rng = np.random.default_rng(3)


def lowpass(x, a):
    """One-pole low-pass, a in (0, 1): smaller is darker."""
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += a * (v - acc)
        y[i] = acc
    return y


def tick(freq, dur=0.03, level=1.0):
    t = np.arange(int(dur * SR)) / SR
    return level * np.sin(2 * np.pi * freq * t) * np.exp(-t / (dur / 5)) + \
        level * 0.4 * rng.standard_normal(len(t)) * np.exp(-t / (dur / 12))


def latch(freq, dur=0.025):
    """A clean click: two pure tones a fifth apart with a fast decay, no noise."""
    t = np.arange(int(dur * SR)) / SR
    env = np.exp(-t / (dur / 6)) * np.minimum(1, t / 0.0008)
    return (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 1.5 * t)) * env


def thud(freq=70, dur=0.35, level=1.0):
    t = np.arange(int(dur * SR)) / SR
    f = freq * (1 + 0.6 * np.exp(-t / 0.03))
    return level * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (dur / 4))


def whoosh(dur, level=1.0, bright=0.15):
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    # a sweep: brighter in the middle (bright: the low-pass at the peak, 0..1)
    bright = lowpass(noise, 0.02) * (1 - env) + lowpass(noise, bright) * env
    return level * bright * env


def place(buf, sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    s = sig[:len(buf) - i]
    if s.ndim == 1:
        s = np.stack([s * (1 - pan) ** 0.5, s * (1 + pan) ** 0.5], 1) / 2 ** 0.5
    buf[i:i + len(s)] += gain * s


def effects(ev, total):
    buf = np.zeros((int(total * SR), 2), np.float32)
    keys = os.path.join(HERE, "audio", "keys")
    stroke = read_wav(os.path.join(keys, "largekey_1.wav"))
    light = [read_wav(os.path.join(keys, f"xemptful_{i}.wav")) for i in range(1, 6)]
    last = -1.0
    for t, kind in ev["land"]:
        pan = rng.uniform(-0.5, 0.5)
        if kind == "comp":
            if t - last < 0.04:
                continue
            last = t
            place(buf, tick(rng.uniform(2500, 4500), 0.02), t, 0.08, pan)
        elif kind == "socket":
            place(buf, tick(rng.uniform(900, 1300), 0.04), t, 0.07, pan)
        elif kind == "switch":
            place(buf, stroke, t, 0.22, pan)
        elif kind in ("kstem", "keycap"):
            place(buf, light[rng.integers(len(light))], t, 0.12, pan)
        elif kind == "display":
            place(buf, tick(rng.uniform(5000, 6500), 0.06), t, 0.04, pan)
        elif kind == "screw":
            for k in range(6):                         # a short ratchet
                place(buf, tick(1800, 0.015), t - 0.3 + k * 0.05, 0.05, pan)
        elif kind in ("pcb", "spacer", "lid"):
            place(buf, thud(60 if kind == "pcb" else 80), t, 0.35)
    ph = ev["phases"]
    for name in ("FLIP", "FLIP_BACK", "FLIP_UP"):
        a, b = ph[name]
        place(buf, whoosh(b - a + 0.4), a - 0.1, 0.10)
        place(buf, thud(70, 0.3), b, 0.25)
    place(buf, whoosh(1.4), ph["DIFF_IN"][0], 0.05, -0.3)       # the diffuser slides in
    place(buf, thud(65, 0.4), ph["PLATE_DOWN"][1], 0.35)
    place(buf, whoosh(1.6), ph["CASE_IN"][0], 0.06, 0.3)
    place(buf, thud(55, 0.5), ph["SETTLE"][1], 0.45)
    place(buf, whoosh(2.6), ph["RIGHT_IN"][0], 0.05, 0.5)
    # each flex: the socket's flap opens, the ribbon bends in, the flap closes. A clean,
    # soft latch click for the flap (pure tones, no noise), lower for the closing
    # each flex ribbon bends into its socket over BEND_T after the flap opens: a soft wind
    # swoosh over the bend, panned a little, never the same twice
    for t in ev["plugs"]:
        bend = 1.6
        place(buf, whoosh(bend * rng.uniform(0.9, 1.15), bright=rng.uniform(0.05, 0.10)), t - 0.4 - bend, 0.035,
              rng.uniform(-0.6, 0.6))
    for t in (ph["BRIDGE_IN"][3], ph["HOST_IN"][1]):
        place(buf, latch(900, 0.05), t, 0.30)
        place(buf, thud(120, 0.15), t, 0.25)
    return buf


# (seconds, dB) for the music: calm and low through the build, full from the case on
LEVEL = [(0, -9), (12.5, -9), (15, -8), (27.5, -7), (40, -7), (42.5, -9), (50, -9), (52.4, -8),
         (55.8, 0), (80, 0)]


def space(x, wet=0.45, seconds=6.0):
    """A long, wide hall: x convolved with a decorrelated stereo noise tail (decay 1.6 s,
    darker as it fades), plus a slow ping-pong echo, mixed `wet` under the dry signal."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2), np.float32)
    g = np.random.default_rng(5)
    for c in range(2):
        tail = g.standard_normal(n) * np.exp(-t / 1.6)
        ir[:, c] = 0.6 * lowpass(tail, 0.25) + 0.4 * lowpass(tail, 0.05)
    ir[:int(0.03 * SR)] = 0                          # a 30 ms pre-delay
    ir /= np.sqrt((ir ** 2).sum(0))
    size = 1 << int(np.ceil(np.log2(len(x) + n)))
    wetsig = np.stack([np.fft.irfft(np.fft.rfft(x[:, c], size) * np.fft.rfft(ir[:, c], size), size)[:len(x)]
                       for c in range(2)], 1).astype(np.float32)
    echo = np.zeros_like(x)                          # ping-pong at 3/8 note, 4 repeats
    d = int(BEAT * 1.5 * SR)
    for k in range(1, 5):
        c = k % 2
        echo[k * d:, c] += x[:len(x) - k * d, 1 - c] * 0.45 ** k
    return x + wet * wetsig * (np.abs(x).max() / max(1e-6, np.abs(wetsig).max())) + 0.3 * echo


def main():
    ev = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    sf2 = sys.argv[3] if len(sys.argv) > 3 else "/usr/share/sounds/sf2/FluidR3_GM.sf2"
    total = ev["end"]
    with tempfile.TemporaryDirectory() as tmp:
        mid, raw = os.path.join(tmp, "score.mid"), os.path.join(tmp, "music.wav")
        write_midi(mid, score())
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.25", "-r", str(SR),
                        "-o", "synth.reverb.room-size=0.95", "-o", "synth.reverb.level=0.9",
                        "-o", "synth.reverb.width=1.0", "-o", "synth.reverb.damp=0.2",
                        "-F", raw, sf2, mid], check=True)
        music = read_wav(raw)
    music = music[:int(total * SR)]
    music = np.pad(music, ((0, int(total * SR) - len(music)), (0, 0)))
    music = space(music)
    # the music's level over time: well under the effects while the half is built, up to
    # full as the case comes in and the board settles into it, full to the end
    t = np.arange(len(music)) / SR
    db = np.interp(t, *zip(*LEVEL))
    music *= (10 ** (db / 20))[:, None]
    fx = effects(ev, total)
    mix = music + 0.4 * space(fx, wet=0.25) + 0.6 * fx
    fade = int(2.4 * SR)                              # the picture holds; the music fades over the last 2.4 s
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    mix[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))[:, None]
    # a soft limiter: the peak to 0 dBFS, 1.5 dB more gain, then tanh, so the few
    # strokes and thuds that set the peak do not hold the whole piece down
    mix *= 10 ** (1.5 / 20) / np.abs(mix).max()
    mix = np.tanh(mix) * 0.89 / np.tanh(10 ** (1.5 / 20))
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print(f"wrote {out}: {total:.1f} s, music peak {np.abs(music).max():.2f}, effects peak {np.abs(fx).max():.2f}")


if __name__ == "__main__":
    main()
