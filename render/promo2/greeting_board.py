"""The second promo's closing board: ENJOY THE / HOLIDAY SEASON, each line across both
halves, every key drawn with the MCP server's draw_key shapes (PolyKybdHost
services/key_drawing.py), the way video 1's cake was. By physical row (each half has 7
keys a row; matrix labels as the render's screens are numbered):

    row 1         a garland: a sagging strand with a bauble under every key; the baubles
                  twinkle (filled / hollow, every other key, swapping with the phase)
    rows 2, 3     the message, one bold letter a key, each word centred on its half; the
                  two rows inverted in a checker pattern that swaps with the phase
    row 4         stars, big and small in turn, swapping with the phase
    row 5, thumbs a snow blanket: a wavy drift along the bottom of every key

    tiles(phase) -> {"r,c": 40x72 bool} for every key with a screen (phase 0 or 1)
    LETTERS      -> [(key, letter)] in typing order
    CHECKER      -> the keys of the two message rows (the letters appear on them typed in;
                    the checker shows from the start)
"""
import math
import os
import sys

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, HOST)


def _row(r, cols):
    return [f"{r},{c}" for c in cols]


L, R = range(0, 7), range(1, 8)
GARLAND = _row(0, L) + _row(5, R)
MSG_ROWS = [(_row(1, L), "ENJOY"), (_row(6, R), "THE"), (_row(2, L), "HOLIDAY"), (_row(7, R), "SEASON")]
STARS = _row(3, L) + _row(8, R)
SNOW = (["4,0", "4,1", "4,2", "4,3", "4,4", "4,5", "4,7", "4,6"]
        + ["9,0", "9,2", "9,3", "9,4", "9,5", "9,6", "9,7", "9,1"])


def _centred(keys, word):
    off = (len(keys) - len(word)) // 2
    return list(zip(keys[off:off + len(word)], word))


LETTERS = [kc for keys, word in MSG_ROWS for kc in _centred(keys, word)]
CHECKER = [k for keys, _w in MSG_ROWS for k in keys]


def _garland(k, phase):
    strand = [[0, 6], [12, 10], [24, 13], [36, 14], [48, 13], [60, 10], [71, 6]]
    sh = [{"line": [*a, *b], "width": 2} for a, b in zip(strand, strand[1:])]
    sh += [{"line": [36, 14, 36, 19], "width": 1}, {"rect": [33, 18, 7, 3], "fill": True}]
    full = (k + phase) % 2 == 0
    sh += [{"ellipse": [29, 21, 15, 15], "fill": full, "width": 2}]
    if full:                                    # a highlight on the lit bauble
        sh += [{"ellipse": [33, 24, 4, 4], "fill": True, "erase": True}]
    return sh


def _star(big, cx=36, cy=20):
    ro, ri = (16, 7) if big else (10, 4)
    pts = []
    for i in range(10):
        r = ro if i % 2 == 0 else ri
        a = -math.pi / 2 + i * math.pi / 5
        pts.append([round(cx + r * math.cos(a)), round(cy + r * math.sin(a))])
    return [{"polygon": pts, "fill": True}]


def _snow(k):
    """A drift along the bottom: a wave continuing from key to key (by its index), and two
    flakes falling above it."""
    top = [[x, round(19 + 4 * math.sin((x + 72 * k) / 72 * 2 * math.pi * 1.5))] for x in range(0, 73, 4)]
    sh = [{"polygon": top + [[72, 40], [0, 40]], "fill": True}]
    for fx, fy in ((14 + 23 * k) % 60 + 6, 6), ((41 + 17 * k) % 60 + 6, 13):
        sh += [{"rect": [fx, fy, 2, 2], "fill": True}]
    return sh


def _letter(ch):
    return [{"text": ch, "at": [35 + dx, 21 + dy], "size": 32, "align": "center", "valign": "middle"}
            for dx in range(3) for dy in range(3)]


def tiles(phase):
    """Every decorated key at this phase. Message keys come WITH their letter; the
    compositor shows a message key without its letter (an empty checker square) until
    the letter is typed: letterless(phase) has those."""
    from polyhost.services import key_drawing as kd
    out = {}
    for k, key in enumerate(GARLAND):
        out[key] = kd.render(_garland(k, phase))[0].astype(bool)
    for k, key in enumerate(STARS):
        out[key] = kd.render(_star((k + phase) % 2 == 0))[0].astype(bool)
    for k, key in enumerate(SNOW):
        out[key] = kd.render(_snow(k))[0].astype(bool)
    letters = dict(LETTERS)
    for key in CHECKER:
        r, c = (int(v) for v in key.split(","))
        m = kd.render(_letter(letters[key]))[0].astype(bool) if key in letters else _empty()
        out[key] = ~m if (r + c + phase) % 2 == 0 else m
    return out


def letterless(phase):
    """The message rows' checker squares before their letters are typed."""
    out = {}
    for key in CHECKER:
        r, c = (int(v) for v in key.split(","))
        m = _empty()
        out[key] = ~m if (r + c + phase) % 2 == 0 else m
    return out


def _empty():
    import numpy as np
    return np.zeros((40, 72), bool)
