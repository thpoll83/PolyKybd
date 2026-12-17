"""Turn the Mutopia Clair de lune MIDI (flat velocity 90, no pedal, metronomic 60 bpm)
into a played performance of bars 1-26 plus a closing Db chord.

usage: perform_clair.py <in.mid> <out.mid> [<notes.json>]

Bar = 9 eighths = 1728 ticks at 384 ticks/quarter. The score's marks drive it:
pp opening, swell bars 9-10, Tempo rubato bar 15, peu a peu cresc. et anime 19-24,
diminuendo molto 25-26. notes.json lists every note (start s, end s, pitch, hand) for the
keyboard animation.
"""
import json, os, random, sys
import mido

TPQ = 384
BAR = 1728
LAST_BAR = 26            # play bars 1..26
SEC_PER_BAR = float(os.environ.get("PK_BAR_S", "4.25"))  # base pace before the curve
LEAD = float(os.environ.get("PK_LEAD", "2.0"))   # crackle only before the first note

rnd = random.Random(1905)

# loudness per bar (MIDI velocity of an inner note), linear between the anchors
DYN = [(1, 46), (8, 48), (9, 52), (10, 61), (11, 54), (12, 50), (14, 47),
       (15, 45), (18, 49), (19, 51), (21, 58), (23, 67), (24, 70), (25, 60), (26, 47), (27, 42)]
# bar-length factor (rubato), linear between anchors
PACE = [(1, 1.06), (4, 1.0), (8, 1.07), (9, 0.98), (10, 0.97), (12, 1.02), (14, 1.12),
        (15, 1.04), (16, 0.98), (18, 1.04), (19, 0.97), (22, 0.92), (24, 0.95), (25, 1.06),
        (26, 1.18), (27, 1.25)]


def interp(table, x):
    if x <= table[0][0]:
        return table[0][1]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return table[-1][1]


# tick -> seconds: integrate the bar-length factor in small steps
STEP = 48
_t = [0.0]
for k in range(0, (LAST_BAR + 2) * BAR, STEP):
    bar = 1 + k / BAR
    _t.append(_t[-1] + SEC_PER_BAR * interp(PACE, bar) * STEP / BAR)


def sec(tick):
    i, f = divmod(tick, STEP)
    i = min(i, len(_t) - 2)
    return _t[i] + (_t[i + 1] - _t[i]) * f / STEP


def notes_of(track):
    out, on, ab = [], {}, 0
    for msg in track:
        ab += msg.time
        if msg.type == 'note_on' and msg.velocity:
            on.setdefault(msg.note, []).append(ab)
        elif msg.type in ('note_off', 'note_on') and on.get(msg.note):
            out.append((on[msg.note].pop(0), ab, msg.note))
    return sorted(out)


src = mido.MidiFile(sys.argv[1])
hands = {'upper': notes_of(src.tracks[1]), 'lower': notes_of(src.tracks[2])}
end_tick = LAST_BAR * BAR

events = []   # (time s, kind, note, vel)
listing = []
for hand, ns in hands.items():
    by_onset = {}
    for s, e, n in ns:
        by_onset.setdefault(s, []).append(n)
    for s, e, n in ns:
        if s >= end_tick:
            continue
        e = min(e, end_tick + BAR // 3)
        bar = 1 + s / BAR
        v = interp(DYN, bar)
        group = by_onset[s]
        if hand == 'upper' and n == max(group):
            v += 9           # the melody on top
        elif hand == 'lower':
            v -= 5
        v += rnd.uniform(-3, 3)
        v = int(max(18, min(100, v)))
        jit = rnd.uniform(-0.008, 0.008)
        t0, t1 = sec(s) + jit + LEAD, sec(e) + LEAD
        events.append((t0, 'on', n, v))
        events.append((max(t0 + 0.05, t1 - 0.01), 'off', n, 0))
        listing.append({"t0": round(t0, 4), "t1": round(t1, 4), "note": n, "vel": v, "hand": hand})

# closing chord at bar 27's downbeat: Db major, low and soft, rolled
t_end = sec(end_tick) + LEAD
for i, n in enumerate([37, 49, 56, 61, 65, 68, 73]):
    t0 = t_end + 0.06 * i
    v = 42 if n != 73 else 48
    events.append((t0, 'on', n, v)); events.append((t0 + 6.5, 'off', n, 0))
    listing.append({"t0": round(t0, 4), "t1": round(t0 + 6.5, 4), "note": n, "vel": v, "hand": "end"})

# sustain pedal: change on each new bass onset (lower hand's lowest note), plus una corda
bass_onsets = sorted({s for s, e, n in hands['lower'] if s < end_tick})
for s in bass_onsets:
    t = sec(s) + LEAD
    events.append((t - 0.03, 'cc', 64, 0))
    events.append((t + 0.04, 'cc', 64, 110))
events.append((t_end - 0.03, 'cc', 64, 0)); events.append((t_end + 0.05, 'cc', 64, 110))
events.append((t_end + 7.2, 'cc', 64, 0))
events.append((0.0, 'cc', 67, 127))   # con sordina

events.sort(key=lambda e: (e[0], {'cc': 0, 'off': 1, 'on': 2}[e[1]]))
out = mido.MidiFile(ticks_per_beat=480)
tr = mido.MidiTrack(); out.tracks.append(tr)
tr.append(mido.MetaMessage('set_tempo', tempo=500000))       # 960 ticks per second
tr.append(mido.Message('program_change', program=0, time=0))
last = 0
for t, kind, a, b in events:
    tick = int(round(t * 960))
    d = max(0, tick - last); last = tick
    if kind == 'on':
        tr.append(mido.Message('note_on', note=a, velocity=b, time=d))
    elif kind == 'off':
        tr.append(mido.Message('note_off', note=a, velocity=0, time=d))
    else:
        tr.append(mido.Message('control_change', control=a, value=b, time=d))
out.save(sys.argv[2])
if len(sys.argv) > 3:
    json.dump({"end_chord": round(t_end, 3), "notes": sorted(listing, key=lambda x: x["t0"])},
              open(sys.argv[3], 'w'), indent=0)
print(f"bars 1-{LAST_BAR}: {t_end:.1f} s, chord rings to {t_end + 7.2:.1f} s, {len(listing)} notes")
