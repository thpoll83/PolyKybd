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
camera pulls back at bar 23 (57.6 s). The piece is in D major:

  bars  0-1   intro: a soft pad, the bare board comes down
  bars  1-5   the bottom side: marimba arpeggios and light hi-hats, D Bm G A
  bar   5     the first turn: the drums stop, the pad swells (Em7)
  bars  6-7   the top side: back in (G A)
  bars  7-11  spacer, plate, diffuser: the bass and strings come in (Bm G D A)
  bars 11-16  switches, stems, displays, keycaps: the full groove with the melody
  bar  16     the turn back: a breakdown (Gmaj7)
  bars 17-20  the plugs: arpeggios and hats only (Bm G A)
  bar  20     the turn up: a riser (Asus4)
  bars 21-23  case and screws: a snare build (G A)
  bars 23-27  the finale on both halves: D A Bm G, then D held to the end

The effects, quiet under the music: a soft tick for each small part landing (thinned so
no two fall within 40 ms), a key stroke for each switch, a lighter click for stems and
keycaps, a glassy tick for each display, low thuds for the board, spacer, plate and case,
a whoosh for every turn of the board, a click for each flex plug and for the two cables.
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
D, E, Fs, G, A, B, Cs = 62, 64, 66, 67, 69, 71, 73       # D4 .. C#5
CH = {"D": [50, 57, 62, 66, 69], "Bm": [47, 54, 59, 62, 66], "G": [43, 50, 55, 59, 62],
      "A": [45, 52, 57, 61, 64], "Em7": [40, 47, 55, 59, 62], "Gmaj7": [43, 50, 54, 59, 62],
      "Asus4": [45, 52, 57, 62, 64], "Dmaj9": [50, 57, 61, 64, 66]}
# (bar, chord) for every bar 0..26
PROG = ["Dmaj9", "D", "Bm", "G", "A", "Em7", "G", "A", "Bm", "G", "D", "A", "D", "A", "Bm",
        "G", "Gmaj7", "Bm", "G", "A", "Asus4", "G", "A", "D", "A", "Bm", "G", "D"]
SECTION = {}
for b in range(28):
    SECTION[b] = ("intro" if b < 1 else "bottom" if b < 5 else "turn" if b == 5 else "top" if b < 7
                  else "plate" if b < 11 else "keys" if b < 16 else "break" if b == 16 else "plugs" if b < 20
                  else "rise" if b == 20 else "case" if b < 23 else "final" if b < 27 else "end")
# the melody for the keys section and the finale: (beat in the 4-bar phrase, MIDI note, beats)
PHRASE = [(0, 74, 1.5), (1.5, 73, 0.5), (2, 71, 1), (3, 69, 1), (4, 69, 1.5), (5.5, 71, 0.5), (6, 73, 2),
          (8, 71, 1.5), (9.5, 69, 0.5), (10, 66, 1), (11, 69, 1), (12, 67, 1.5), (13.5, 69, 0.5), (14, 71, 2)]
ENDING = [(0, 74, 1.5), (1.5, 76, 0.5), (2, 78, 1), (3, 76, 1), (4, 73, 1.5), (5.5, 74, 0.5), (6, 76, 2),
          (8, 74, 1.5), (9.5, 73, 0.5), (10, 71, 1), (11, 69, 1), (12, 71, 1), (13, 73, 1), (14, 74, 2),
          (16, 74, 6)]

# General MIDI programs; channel 9 is the drum kit
PROGRAMS = {0: 89, 1: 12, 2: 4, 3: 33, 4: 48, 5: 11, 6: 8}   # pad, marimba, e-piano, bass, strings, vibes, celesta
KICK, CLAP, HAT, OPEN_HAT, CRASH, SNARE, SHAKER = 36, 39, 42, 46, 49, 38, 70


def score():
    """[(seconds, channel, note, velocity, seconds long)] for the whole piece."""
    n = []

    def add(t, ch, note, vel, dur):
        n.append((t, ch, note, vel, dur))

    for b, chord in enumerate(PROG):
        t0, sec, notes = b * BAR, SECTION[b], CH[chord]
        last = b == 27
        # the pad, always; louder where the picture is calm
        pv = {"intro": 52, "turn": 66, "break": 64, "rise": 66, "end": 70}.get(sec, 46)
        for x in notes[1:]:
            add(t0, 0, x, pv, BAR * (1.9 if last else 1.0))
        if sec in ("bottom", "top", "plugs", "keys", "final", "plate", "case"):
            # marimba: eighth-note arpeggio up and down the chord, an octave up
            arp = [notes[1] + 12, notes[2] + 12, notes[3] + 12, notes[4] + 12]
            pat = arp + arp[::-1]
            av = 54 if sec in ("bottom", "top", "plugs") else 44
            for i in range(8):
                add(t0 + i * BEAT / 2, 1, pat[i], av + (8 if i % 2 == 0 else 0), BEAT / 2)
        if sec in ("plate", "keys", "case", "final"):
            # bass: root on 1, fifth on the and of 2, root again on 3
            r = notes[0] - 12 if notes[0] >= 48 else notes[0]
            for beat, x, d in ((0, r, 1.4), (1.5, r + 7, 0.4), (2, r, 1.4), (3.5, r + 12, 0.4)):
                add(t0 + beat * BEAT, 3, x, 80, d * BEAT)
            add(t0, 4, notes[2] + 12, 50, BAR)          # strings: a high chord tone each bar
            add(t0, 4, notes[3] + 12, 46, BAR)
        if sec in ("keys", "final"):
            # e-piano chords on the offbeats
            for beat in (0.5, 1.5, 2.5, 3.5):
                for x in notes[2:]:
                    add(t0 + beat * BEAT, 2, x, 46, BEAT * 0.45)
        # drums
        if sec in ("bottom", "top", "plugs", "plate", "keys", "case", "final"):
            for i in range(8):
                hv = 34 if sec in ("bottom", "top", "plugs") else 44
                add(t0 + i * BEAT / 2, 9, HAT if i % 4 != 3 else OPEN_HAT, hv + (10 if i % 2 else 0), 0.1)
        if sec in ("bottom", "top", "plugs") and b > 1:
            add(t0, 9, KICK, 60, 0.2)
            add(t0 + 2 * BEAT, 9, KICK, 52, 0.2)
        if sec in ("plate", "keys", "final"):
            for beat in range(4):
                add(t0 + beat * BEAT, 9, KICK, 78 if sec != "plate" else 66, 0.2)
            for beat in (1, 3):
                add(t0 + beat * BEAT, 9, CLAP, 70 if sec != "plate" else 56, 0.2)
        if sec == "case":
            k = b - 21                                   # 0, 1: eighth then sixteenth snares, rising
            steps = 8 if k == 0 else 16
            for i in range(steps):
                add(t0 + i * BAR / steps, 9, SNARE, int(40 + 50 * (k * steps + i) / (2 * 16)), 0.1)
            add(t0, 9, KICK, 70, 0.2)
            add(t0 + 2 * BEAT, 9, KICK, 70, 0.2)
        if sec in ("turn", "break", "rise"):
            add(t0, 9, CRASH, 50, 2.0)
        if sec == "final" and b == 23:
            add(t0, 9, CRASH, 90, 3.0)
        # the celesta in the intro and over each turn: a few notes
        if sec in ("intro", "turn", "break", "rise"):
            for i, x in enumerate(notes[2:]):
                add(t0 + (0.5 + i) * BEAT, 6, x + 12, 60, BEAT * 1.5)
    # the melody: vibes over the keys section (bars 11-15), then the ending over the finale
    for start, phrase in ((11 * BAR, PHRASE), (11 * BAR + 16 * BEAT, PHRASE[:7])):
        for beat, x, d in phrase:
            add(start + beat * BEAT, 5, x, 72, d * BEAT)
    for beat, x, d in ENDING:
        add(23 * BAR + beat * BEAT, 5, x, 80, d * BEAT)
    add(27 * BAR - 2.5, 9, CRASH, 60, 3.0)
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
    trk += bytes([0, 0xB0 | 3, 7, 110, 0, 0xB0 | 4, 7, 80, 0, 0xB0 | 0, 7, 90])   # channel volumes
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


def thud(freq=70, dur=0.35, level=1.0):
    t = np.arange(int(dur * SR)) / SR
    f = freq * (1 + 0.6 * np.exp(-t / 0.03))
    return level * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (dur / 4))


def whoosh(dur, level=1.0):
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    # a sweep: brighter in the middle of the turn
    bright = lowpass(noise, 0.02) * (1 - env) + lowpass(noise, 0.15) * env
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
    plug = read_wav(os.path.join(keys, "tactile_1.wav"))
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
    for t in ev["plugs"]:
        place(buf, plug, t, 0.10, rng.uniform(-0.4, 0.4))
    for t in (ph["BRIDGE_IN"][3], ph["HOST_IN"][1]):
        place(buf, plug, t, 0.35)
        place(buf, thud(140, 0.12), t, 0.15)
    return buf


def main():
    ev = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    sf2 = sys.argv[3] if len(sys.argv) > 3 else "/usr/share/sounds/sf2/FluidR3_GM.sf2"
    total = ev["end"]
    with tempfile.TemporaryDirectory() as tmp:
        mid, raw = os.path.join(tmp, "score.mid"), os.path.join(tmp, "music.wav")
        write_midi(mid, score())
        subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.7", "-r", str(SR), "-F", raw, sf2, mid], check=True)
        music = read_wav(raw)
    music = music[:int(total * SR)]
    music = np.pad(music, ((0, int(total * SR) - len(music)), (0, 0)))
    fx = effects(ev, total)
    mix = music + fx
    fade = int(2.4 * SR)                              # the picture holds; the music fades over the last 2.4 s
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    mix[:int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))[:, None]
    # a soft limiter: the peak to 0 dBFS, 5 dB more gain, then tanh, so the few
    # strokes and thuds that set the peak do not hold the whole piece down
    mix *= 10 ** (5 / 20) / np.abs(mix).max()
    mix = np.tanh(mix) * 0.89 / np.tanh(10 ** (5 / 20))
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    print(f"wrote {out}: {total:.1f} s, music peak {np.abs(music).max():.2f}, effects peak {np.abs(fx).max():.2f}")


if __name__ == "__main__":
    main()
