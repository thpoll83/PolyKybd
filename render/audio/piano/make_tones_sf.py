"""make_tones_sf.py: the piano tones of the promo's MIDI scene, one <midi note>.wav each,
from the sampled grand piano of the FluidR3 GM soundfont (MIT licence, Debian package
fluid-soundfont-gm) through FluidSynth. Replaces the synthesized tones of make_tones.py.
44.1 kHz mono, 1.6 s. Needs fluidsynth and mido. Run from this folder."""
import os
import subprocess
import tempfile
import wave

import mido
import numpy as np

SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
SR = 44100
NOTES = (60, 64, 68, 69, 71, 72, 74, 75, 76)      # the notes of the Für Elise phrase

for n in NOTES:
    mid = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.Message("program_change", channel=0, program=0, time=0))
    tr.append(mido.Message("note_on", channel=0, note=n, velocity=90, time=0))
    tr.append(mido.Message("note_off", channel=0, note=n, velocity=0, time=1440))    # 1.5 s at 120 BPM
    d = tempfile.mkdtemp()
    mp, wp = os.path.join(d, "n.mid"), os.path.join(d, "n.wav")
    mid.save(mp)
    subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-r", str(SR), "-R", "0", "-C", "0", "-F", wp,
                    "/usr/share/sounds/sf2/FluidR3_GM.sf2", mp], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(wp) as f:
        a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64).reshape(-1, 2).mean(1)
    a = a[:int(1.6 * SR)]
    a = a / np.abs(a).max() * 0.6
    with wave.open(f"{n}.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print(n, len(a) / SR)
