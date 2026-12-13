"""The promo's background music, synthesized (no samples, no licence): a soft pad and
chimes in A minor at 120 BPM (one beat = the plan's 0.5 s), timed to the plan:
silent under the title, in from 5 s, a swell into 0 A.D. and a duck under the fight,
an E major chord (the dominant of A minor) as Für Elise starts, back after the piano,
then a finale in the same sounds: F and G swelling with chimes in eighths, and a wide
A minor with a low boom and one deep bell on the key press that brings up the
PolyKybd mark, cut short before the end.

    python make_bed.py <sounds.json> <out.wav> [total_s]
The cue times come from the plan's own sounds (first and last 0.A.D. / piano files)."""
import json, sys, wave
import numpy as np

SR = 48000
snd = json.load(open(sys.argv[1]))
TOTAL = float(sys.argv[3]) if len(sys.argv) > 3 else max(s["t"] for s in snd) + 4
zd = sorted(s["t"] for s in snd if "zeroad" in s.get("path", "") and "day_" not in s.get("path", ""))
pi = sorted(s["t"] for s in snd if "piano" in s.get("path", ""))
FIGHT0, FIGHT1 = zd[0], zd[-1]                       # first and last battle sound
P0, P1 = pi[0], pi[-1] + 1.6                          # Für Elise in and out
# the finale lands on the key press that brings up the PolyKybd mark (the last "key" on 0,0)
HIT = max(s["t"] for s in snd if s.get("sound") == "key" and s.get("key") == "0,0")
BEAT, BAR = 0.5, 2.0
n = int((TOTAL + 1) * SR)
t = np.arange(n) / SR
Lc, Rc = np.zeros(n), np.zeros(n)

def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)

# chords as MIDI notes (pad voicing, root for the bass)
CH = {"Am": [57, 60, 64, 69], "F": [53, 57, 60, 65], "C": [55, 60, 64, 67], "G": [55, 59, 62, 67],
      "Dm": [57, 62, 65, 69], "E": [56, 59, 64, 68], "A": [45, 52, 57, 61, 64, 69, 73]}
ROOT = {"Am": 45, "F": 41, "C": 48, "G": 43, "Dm": 50, "E": 40, "A": 33}
LOOP = ["Am", "F", "C", "G"]

def chord_at(x):
    """The chord for time x: the loop, Dm then E into the piano, Am to close."""
    if P0 - 2 * BAR <= x < P0 - BAR:
        return "Dm"
    if P0 - BAR <= x < P1:
        return "E"
    if HIT - 2 * BAR <= x < HIT - BAR:
        return "F"
    if HIT - BAR <= x < HIT:
        return "G"
    return LOOP[int(max(x - 5.0, 0) // BAR) % 4]

# a slow pad: each voice a few soft harmonics, detuned a little left and right
starts = np.arange(5.0 - BAR, TOTAL, BAR)
for b0 in starts:
    if b0 >= HIT:
        break
    name = chord_at(b0 + 0.01)
    seg = (t >= b0 - 0.6) & (t < b0 + BAR + 0.8)
    tt = t[seg] - b0
    env = np.clip((tt + 0.6) / 1.2, 0, 1) * np.clip((BAR + 0.8 - tt) / 1.2, 0, 1)
    env = env * env * (3 - 2 * env)
    for m in CH[name]:
        for side, cents in ((Lc, -6), (Rc, 6)):
            f = hz(m) * 2 ** (cents / 1200)
            v = sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6))
            side[seg] += 0.05 * env * v
    # a round sine bass on the root
    bass = np.sin(2 * np.pi * hz(ROOT[name]) * tt) * 0.09 * env
    Lc[seg] += bass; Rc[seg] += bass

# chimes: a bell (inharmonic partials, a quick strike, a long ring) on chord tones,
# rarely at first, then on every beat once the websites start
def bell(f, dur=2.2):
    tt = np.arange(int(dur * SR)) / SR
    s = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3)
         + 0.15 * np.sin(2 * np.pi * f * 5.40 * tt) * np.exp(-tt * 6))
    return s * np.exp(-tt * 2.2) * np.clip(tt / 0.004, 0, 1)

rng = np.random.default_rng(7)
PAT = [0, 2, 3, 1, 2, 3, 0, 3]                       # which chord tone, an octave up
k = 0
for b in np.arange(5.0, HIT - 0.01, BEAT / 2):
    every = 8 if b < 15.6 else (4 if b < 25.4 else (2 if b < HIT - 2 * BAR else 1))   # eighths into the finale
    if int(round((b - 5.0) / (BEAT / 2))) % every:
        continue
    note = CH[chord_at(b)][PAT[k % len(PAT)]] + 12
    k += 1
    s = bell(hz(note)) * 0.07 * rng.uniform(0.8, 1.0)
    i0 = int(b * SR)
    pan = rng.uniform(-0.5, 0.5)
    m = min(len(s), n - i0)
    Lc[i0:i0 + m] += s[:m] * np.cos((pan + 1) * np.pi / 4) * 1.4
    Rc[i0:i0 + m] += s[:m] * np.sin((pan + 1) * np.pi / 4) * 1.4

# the finale, in the bed's own sounds: the last two bars (F, G) swell with chimes in
# eighths, a soft noise swell rises into the hit, and on HIT a wide A minor in the pad
# sound (a low A an octave down), a low boom and one deep bell on A
def put(sig, at, pan=0.0, gain=1.0):
    i0 = int(at * SR)
    k_ = min(len(sig), n - i0)
    Lc[i0:i0 + k_] += sig[:k_] * gain * np.cos((pan + 1) * np.pi / 4)
    Rc[i0:i0 + k_] += sig[:k_] * gain * np.sin((pan + 1) * np.pi / 4)

B0 = HIT - 2 * BAR
for j, notes in enumerate(([41, 53, 57, 60, 65, 69], [43, 55, 59, 62, 67, 71])):      # F, G a little fuller
    tt = np.arange(int((BAR + 0.3) * SR)) / SR
    env = np.clip(tt / (BAR * 0.8), 0, 1) * np.clip((BAR + 0.3 - tt) / 0.3, 0, 1)
    for m in notes:
        for pan_, cents in ((-0.8, -6), (0.8, 6)):
            f = hz(m) * 2 ** (cents / 1200)
            put(sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6)) * env, B0 + j * BAR,
                pan_, 0.03 * (1 + 0.5 * j))
rs = int(2.0 * SR)
noise = rng.standard_normal(rs)
cut = np.linspace(0.02, 0.3, rs)
lp = np.zeros(rs)
for i in range(1, rs):
    lp[i] = lp[i - 1] + cut[i] * (noise[i] - lp[i - 1])
put(lp * np.linspace(0, 1, rs) ** 3, HIT - 2.0, gain=0.12)
tt = np.arange(int((TOTAL - HIT + 0.5) * SR)) / SR
env = np.clip(tt / 0.05, 0, 1) * np.exp(-tt / 6.0)
for m in [33, 45, 52, 57, 60, 64, 69, 72, 76]:
    for pan_, cents in ((-0.8, -6), (0.8, 6)):
        f = hz(m) * 2 ** (cents / 1200)
        put(sum(np.sin(2 * np.pi * f * k * tt + k) / k ** 1.6 for k in range(1, 6)) * env, HIT, pan_,
            0.075 if m < 50 else 0.05)
put(np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 1.2) * np.clip(tt / 0.01, 0, 1), HIT, 0.0, 0.5)
put(bell(hz(57), 5.0), HIT, 0.0, 0.16)              # one deep bell on A, no run upward

# the level over the video: (time, level) points, linear between them
pts = [(0, 0), (5.0, 0), (11.0, 0.7), (15.6, 0.7), (20.0, 1.0),
       (FIGHT0 - 2.0, 1.0), (FIGHT0 - 0.3, 1.15), (FIGHT0 + 0.4, 0.35), (FIGHT1, 0.35), (FIGHT1 + 1.5, 1.0),
       (P0 - 0.2, 0.95), (P0 + 1.5, 0.0), (P1, 0.0), (P1 + 3.0, 0.8),
       (HIT - 2 * BAR, 0.9), (HIT, 1.0), (TOTAL - 1.6, 1.0), (TOTAL - 0.7, 0.0), (TOTAL, 0.0)]
lev = np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
out = np.stack([Lc * lev, Rc * lev], 1)
# scaled by the loudest point before the finale, so the finale does not turn the rest
# down; a soft limiter keeps the finale's peak under full scale
out = out / max(np.abs(out[t < HIT - 2 * BAR]).max(), 1e-6) * 0.5   # headroom for the finale
out = np.tanh(out / 0.95) * 0.95
with wave.open(sys.argv[2], "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes((out * 32767).astype(np.int16).tobytes())
print(f"{TOTAL:.1f} s; fight {FIGHT0:.2f}-{FIGHT1:.2f}; piano {P0:.2f}-{P1:.2f}; finale {HIT:.2f}")
