"""make_phrase_sf.py <phrase.json> <out.wav>: the MIDI scene's phrase as the keyboard plays
it, a violin (FluidR3 GM, MIT licence, through FluidSynth), with strings quietly holding the
phrase's chords ("chords": [notes, slots], the lowest on a cello), or else the A major chord.
48 kHz stereo, the phrase plus 1.6 s."""
import json
import os
import subprocess
import sys
import tempfile
import wave

import mido
import numpy as np

ph = json.load(open(sys.argv[1]))
# PK_PHRASE_SF2 / PK_VIOLIN_BANK: another soundfont and bank for the violin (and the strings),
# e.g. MuseScore General (MIT, Debian musescore-general-soundfont-lossless), bank 0
SF2 = os.environ.get("PK_PHRASE_SF2", "/usr/share/sounds/sf2/FluidR3_GM.sf2")
VBANK = int(os.environ.get("PK_VIOLIN_BANK", "0"))
VPROG = int(os.environ.get("PK_VIOLIN_PROG", "40"))
SLOT = ph["slot"]
TPB = 960                      # 120 BPM: 1 s = 1920 ticks
mid = mido.MidiFile(ticks_per_beat=TPB)
tr = mido.MidiTrack()
mid.tracks.append(tr)
for ch, prog, vol, pan in ((0, VPROG, 115, 70), (1, 48, 70, 54), (2, 42, 70, 44)):
    tr += [mido.Message("control_change", channel=ch, control=0, value=VBANK if ch == 0 else 0, time=0),
           mido.Message("control_change", channel=ch, control=11, value=127, time=0),
           mido.Message("program_change", channel=ch, program=prog, time=0),
           mido.Message("control_change", channel=ch, control=7, value=vol, time=0),
           mido.Message("control_change", channel=ch, control=10, value=pan, time=0),
           mido.Message("control_change", channel=ch, control=91, value=60, time=0)]
ev = []
at = 0.0
SHIFT = ph.get("shift", 0)      # the octave the player selected on the keyboard
for m, slots in ph["notes"]:
    d = slots * SLOT
    ev.append((at, at + d * 0.95, 0, m + SHIFT, 100 if slots >= 2 else 85))
    at += d
total = at
if "chords" in ph:              # the strings hold each chord, its lowest note on the cello
    at = 0.0
    for notes, slots in ph["chords"]:
        d = slots * SLOT + (0.8 if at + slots * SLOT >= total - 1e-6 else 0.02)
        for m in notes[1:]:
            ev.append((at, at + d, 1, m, 62))
        ev.append((at, at + d, 2, notes[0], 64))
        at += slots * SLOT
else:                          # the key's chord held throughout (A major)
    for m in (57, 61, 64):
        ev.append((0.0, total + 0.8, 1, m, 60))
    ev.append((0.0, total + 0.8, 2, 45, 62))
msgs = []
for a, b, ch, m, v in ev:
    msgs.append((int(a * 2 * TPB), 1, mido.Message("note_on", channel=ch, note=m, velocity=v)))
    msgs.append((int(b * 2 * TPB), 0, mido.Message("note_off", channel=ch, note=m, velocity=0)))
msgs.sort(key=lambda x: (x[0], x[1]))
last = 0
for tick, _, msg in msgs:
    msg.time = tick - last
    last = tick
    tr.append(msg)
d = tempfile.mkdtemp()
mp, wp = os.path.join(d, "p.mid"), os.path.join(d, "p.wav")
mid.save(mp)
subprocess.run(["fluidsynth", "-ni", "-g", "0.7", "-r", "48000", "-R", "1", "-C", "0", "-F", wp,
                SF2, mp], check=True, stdout=subprocess.DEVNULL,
               stderr=subprocess.DEVNULL)
with wave.open(wp) as f:
    a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64).reshape(-1, 2) / 32768
a = a[:int((total + 1.6) * 48000)]
fade = int(1.0 * 48000)
a[-fade:] *= np.linspace(1, 0, fade)[:, None]
a = a / np.abs(a).max() * 0.9
with wave.open(sys.argv[2], "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(48000)
    f.writeframes((a * 32767).astype(np.int16).tobytes())
print(f"{total:.2f} s phrase, {len(a) / 48000:.2f} s file")
