"""The second promo's closing board: ENJOY THE / HOLIDAY SEASON, each line across both halves, every
key drawn with the MCP server's draw_key shapes (PolyKybdHost services/key_drawing.py),
the way video 1's cake was:

    top row       a garland: a sagging strand with a bauble under every key; the baubles
                  twinkle (filled / hollow, every other key, swapping with the phase)
    middle rows   the message, one bold letter a key (the letter stamped at a 3 x 3 spread)
    bottom row    stars, every other key inverted, swapping with the phase

    tiles(phase) -> {"r,c": 40x72 bool} for every decorated key (phase 0 or 1)
    LETTERS      -> [(key, letter)] in typing order
"""
import os
import sys

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, HOST)

# left half: rows 0..3 (keys 0..6; 3,1 does not exist), right half: rows 5..8 (keys 1..7)
GARLAND = [f"0,{c}" for c in range(7)] + [f"5,{c}" for c in range(1, 8)]
STARS = ["3,0"] + [f"3,{c}" for c in range(2, 7)] + [f"8,{c}" for c in range(1, 8)]
# read as two lines across both halves: ENJOY | THE, then HOLIDAY | SEASON; the first
# line hugs the gap between the halves so the two words sit together
LETTERS = ([(f"1,{c}", ch) for c, ch in zip(range(2, 7), "ENJOY")]
           + [(f"6,{c}", ch) for c, ch in zip(range(1, 4), "THE")]
           + [(f"2,{c}", ch) for c, ch in zip(range(0, 7), "HOLIDAY")]
           + [(f"7,{c}", ch) for c, ch in zip(range(1, 7), "SEASON")])


def _garland(k, phase):
    strand = [[0, 6], [12, 10], [24, 13], [36, 14], [48, 13], [60, 10], [71, 6]]
    sh = [{"line": [*a, *b], "width": 2} for a, b in zip(strand, strand[1:])]
    sh += [{"line": [36, 14, 36, 19], "width": 1}, {"rect": [33, 18, 7, 3], "fill": True}]
    full = (k + phase) % 2 == 0
    sh += [{"ellipse": [29, 21, 15, 15], "fill": full, "width": 2}]
    if full:                                    # a highlight on the lit bauble
        sh += [{"ellipse": [33, 24, 4, 4], "fill": True, "erase": True}]
    return sh


def _star(cx=36, cy=21, ro=16, ri=7):
    import math
    pts = []
    for i in range(10):
        r = ro if i % 2 == 0 else ri
        a = -math.pi / 2 + i * math.pi / 5
        pts.append([round(cx + r * math.cos(a)), round(cy + r * math.sin(a))])
    return [{"polygon": pts, "fill": True}]


def _letter(ch):
    return [{"text": ch, "at": [35 + dx, 21 + dy], "size": 32, "align": "center", "valign": "middle"}
            for dx in range(3) for dy in range(3)]


def tiles(phase):
    from polyhost.services import key_drawing
    out = {}
    for k, key in enumerate(GARLAND):
        out[key] = key_drawing.render(_garland(k, phase))[0].astype(bool)
    for k, key in enumerate(STARS):
        m = key_drawing.render(_star())[0].astype(bool)
        out[key] = ~m if (k + phase) % 2 == 0 else m
    for key, ch in LETTERS:
        out[key] = key_drawing.render(_letter(ch))[0].astype(bool)
    return out
