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
camera pulls back at bar 23 (57.6 s). The piece is in D minor and led by a church organ:
a held chord with a pedal note in every bar, and a rocking figure of chord tones above it
that gets busier through the piece (DENSITY: 4, 8, then 16 notes a bar), over a quiet
clock tick on every beat. The level (LEVEL) climbs evenly from -20 dB to -4 dB at 57.6 s, and the music fades out
over the last FADE (3.7) seconds.

  bar   0     intro: the organ chord, pads and crystal sparkles
  bars  1-5   the bottom side: the figure in quarter notes, the clock starts (Dm Bb F C)
  bars  6-7   the top side: eighth notes, and a high piano line (Bb C)
  bars  7-11  spacer, plate, diffuser: contrabass and slow strings come in
  bars 11-16  switches, stems, displays, keycaps: the choir comes in
  bar  16     the turn back: the figure thins out (Gm)
  bars 17-20  the plugs: eighths again
  bars 20-23  the turn up, case and screws: sixteenths, a timpani roll into bar 23
  bars 23-26  the finale on both halves (Dm Bb C), then D major on the host cable's plug
              (65 s), with a timpani hit, held to the end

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
# General MIDI programs; channel 9 is the drum kit
PROGRAMS = {0: 52, 1: 19, 3: 43, 4: 49, 6: 0, 7: 47, 10: 94, 11: 19, 12: 98, 13: 88}
# choir, organ figure, contrabass, slow strings, piano, timpani, halo pad, organ chords,
# crystal, new-age pad
VOLUME = {0: 96, 1: 92, 3: 108, 4: 96, 6: 92, 7: 110, 10: 96, 11: 100, 12: 84, 13: 90}
TICK, CRASH = 76, 49                   # hi wood block: the clock; a soft cymbal on the last chord
# the organ figure gets busier through the piece: notes per bar
DENSITY = {"intro": 0, "bottom": 4, "turn": 4, "top": 8, "plate": 8, "keys": 8, "break": 4,
           "plugs": 8, "rise": 16, "case": 16, "final": 16, "end": 0}
# the piano: a few long, high notes per bar from the top side on (beat, offset in the chord
# tones an octave up), the same shape in every bar so it reads as one idea
PIANO = [(0, 2), (1.5, 1), (2, 0), (3, 1)]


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
        # the organ: the chord and a pedal note, every bar, the whole piece
        add(t0, 11, root, 70 + 40 * w, hold)
        for x in tones:
            add(t0, 11, x - 12, 60 + 40 * w, hold)
        # the halo and new-age pads, the space under it
        for x in tones:
            add(t0, 10, x, 45 + 40 * w, hold)
        add(t0, 13, root + 24, 40 + 30 * w, hold)
        # the organ figure: chord tones an octave up, rocking low-high, at DENSITY per bar
        k = DENSITY[sec]
        if k:
            fig = [tones[0], tones[2], tones[1], tones[2] + 12 if k == 16 else tones[2]]
            for i in range(k):
                add(t0 + i * BAR / k, 1, fig[i % 4] + 12, 50 + 50 * w, BAR / k * 0.9)
        # the clock: a quiet tick on every beat from the first bar to the finale
        if sec not in ("intro", "end"):
            for beat in range(4):
                add(t0 + beat * BEAT, 9, TICK, 34 + 30 * w + (8 if beat == 0 else 0), 0.05)
        # the piano from the top side on
        if sec in ("top", "plate", "keys", "break", "plugs", "case", "final"):
            for beat, i in PIANO:
                add(t0 + beat * BEAT, 6, tones[i] + 12, 46 + 40 * w, BEAT * 1.4)
        # contrabass and slow strings from the plate on, the choir from the switches on
        if sec in ("plate", "keys", "break", "plugs", "rise", "case", "final", "end"):
            add(t0, 3, root, 50 + 60 * w, hold)
            for x in tones:
                add(t0, 4, x, 40 + 60 * w, hold)
        if sec in ("keys", "break", "rise", "case", "final", "end"):
            for x in tones:
                add(t0, 0, x, 40 + 70 * w, hold)
        # crystal sparkles in the calm bars
        if sec in ("intro", "bottom", "turn", "break", "plugs", "end"):
            pent = [74, 77, 79, 81, 84, 86, 89]
            for i in range(3 if sec != "end" else 5):
                add(t0 + spark.uniform(0, BAR - 0.3), 12, pent[spark.integers(len(pent))], spark.integers(40, 70), 1.2)
        # one timpani roll into the finale, and a soft hit on the last chord
        if b == 22:
            for i in range(24):
                add(t0 + BAR * 0.4 + i * BAR * 0.6 / 24, 7, 50, 30 + 90 * i / 24, 0.1)
        if b == 26:
            add(t0, 7, 38, 110, BEAT * 2)
            add(t0, 9, CRASH, 50, 4.0)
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
    # from the key switches on, only every third part of each kind sounds (THIN): 36 strokes
    # in a row were too busy
    thin_from = min(t for t, k in ev["land"] if k == "switch") - 0.01
    seen = {}
    for t, kind in ev["land"]:
        if t >= thin_from:
            seen[kind] = seen.get(kind, -1) + 1
            if seen[kind] % THIN:
                continue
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
    for t in ev["plugs"][::THIN]:
        bend = 1.6
        place(buf, whoosh(bend * rng.uniform(0.9, 1.15), bright=rng.uniform(0.05, 0.10)), t - 0.4 - bend, 0.035,
              rng.uniform(-0.6, 0.6))
    for t in (ph["BRIDGE_IN"][3], ph["HOST_IN"][1]):
        place(buf, latch(900, 0.05), t, 0.30)
        place(buf, thud(120, 0.15), t, 0.25)
    return buf


# (seconds, dB) for the music: it climbs evenly through the whole build
LEVEL = [(0, -20), (57.6, -4), (80, -4)]
THIN = 3                              # from the switches on, one part sound in THIN
FADE = 3.7                            # s: the music fades out over the video's last FADE seconds   # one steady climb (in dB) from the first bar to the finale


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
    # the music's level over time: an even climb from the start to the camera pulling back
    t = np.arange(len(music)) / SR
    db = np.interp(t, *zip(*LEVEL))
    music *= (10 ** (db / 20))[:, None]
    fade = int(FADE * SR)                             # the picture holds; the music fades out under it
    music[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    fx = effects(ev, total)
    mix = music + 0.4 * space(fx, wet=0.25) + 0.6 * fx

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
