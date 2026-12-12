"""make_tones.py: the piano tones of the promo's MIDI scene, one <midi note>.wav each.

Six partials, each with its own exponential decay, a 4 ms attack; 44.1 kHz mono, 1.6 s.
Synthesized here, no samples from elsewhere. Run from this folder."""
import wave

import numpy as np

SR = 44100
NOTES = (60, 64, 68, 69, 71, 72, 74, 75, 76)      # the notes of the Für Elise phrase

for n in NOTES:
    f = 440 * 2 ** ((n - 69) / 12)
    t = np.arange(int(SR * 1.6)) / SR
    y = np.zeros_like(t)
    for k, a in enumerate([1.0, 0.55, 0.3, 0.18, 0.1, 0.06], 1):
        y += a * np.sin(2 * np.pi * f * k * t * (1 + 0.0004 * k * k)) * np.exp(-t * (2.2 + 1.3 * k))
    y *= np.minimum(1, t / 0.004)
    y *= 0.6 / np.abs(y).max()
    with wave.open(f"{n}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())
