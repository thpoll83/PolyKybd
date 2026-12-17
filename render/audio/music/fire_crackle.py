"""A fireplace bed made from noise only (no samples, nothing to license).

usage: fire_crackle.py <out.wav> <seconds>

Three layers: a low roar (brown noise, low-passed, slowly breathing), fine hiss-crackle
(sparse short noise grains) and pops (rare louder grains with a resonant body and a
few ticks after them). Stereo by giving each grain its own pan.
"""
import sys, wave
import numpy as np

SR = 48000
dur = float(sys.argv[2])
n = int(SR * dur)
rng = np.random.default_rng(1918)



def lp_fast(x, fc):
    # one-pole low-pass, vectorised per block: y_i = a*y_{i-1} + (1-a)*x_i
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x); acc = 0.0
    B = 4096
    for s in range(0, len(x), B):
        blk = x[s:s + B]
        m = len(blk)
        pw = a ** np.arange(1, m + 1)
        c = np.cumsum(blk * (1 - a) / pw)
        yy = pw * (c + acc)
        y[s:s + m] = yy; acc = yy[-1]
    return y


out = np.zeros((n, 2))

# roar: brown noise, low-passed, amplitude breathing at ~0.1-0.3 Hz
w = rng.standard_normal(n)
brown = np.cumsum(w); brown -= lp_fast(brown, 8.0)        # remove drift
roar = lp_fast(brown, 300.0)
roar /= np.abs(roar).max() + 1e-9
t = np.arange(n) / SR
breath = 0.65 + 0.2 * np.sin(2 * np.pi * 0.13 * t + 1.0) + 0.15 * np.sin(2 * np.pi * 0.31 * t)
roar *= breath * 0.22
out[:, 0] += roar; out[:, 1] += np.roll(roar, 400)


def grain(length_ms, fc_lo, fc_hi, decay_ms):
    m = int(SR * length_ms / 1000)
    g = rng.standard_normal(m)
    # band: difference of two low-passes
    g = lp_fast(g, fc_hi) - lp_fast(g, fc_lo)
    env = np.exp(-np.arange(m) / (SR * decay_ms / 1000))
    return g * env / (np.abs(g).max() + 1e-9)


def place(g, at, amp, pan):
    i = int(at * SR)
    if i >= n:
        return
    g = g[: n - i]
    out[i:i + len(g), 0] += g * amp * np.cos(pan * np.pi / 2)
    out[i:i + len(g), 1] += g * amp * np.sin(pan * np.pi / 2)


# fine crackle: Poisson, ~9 per second, bursts cluster
tcur = 0.0
while tcur < dur:
    tcur += rng.exponential(1 / 9)
    burst = 1 if rng.random() > 0.15 else rng.integers(2, 6)
    for b in range(burst):
        place(grain(rng.uniform(3, 12), 1500, 9000, rng.uniform(0.6, 2.5)),
              tcur + b * rng.uniform(0.008, 0.03), rng.uniform(0.04, 0.16), rng.uniform(0.2, 0.8))

# pops: ~ every 3-6 s, a thud body plus 2-5 ticks after
tcur = 1.5
while tcur < dur:
    tcur += rng.uniform(2.5, 6.5)
    pan = rng.uniform(0.25, 0.75)
    place(grain(40, 120, 2500, rng.uniform(4, 9)), tcur, rng.uniform(0.25, 0.45), pan)
    for _ in range(rng.integers(2, 6)):
        place(grain(rng.uniform(4, 10), 2000, 11000, 1.2), tcur + rng.uniform(0.02, 0.25),
              rng.uniform(0.06, 0.18), pan + rng.uniform(-0.1, 0.1))

out /= np.abs(out).max() + 1e-9
out *= 0.8
pcm = (out * 32767).astype('<i2')
with wave.open(sys.argv[1], 'wb') as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(pcm.tobytes())
print(f"{dur:.1f} s fire bed written")
