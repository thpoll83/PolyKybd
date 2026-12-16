"""glyph_gif_promo.py <out.gif>: the glyph-script animation for the promo video, with the
legends the rest of the video shows.

PolyKybdHost's tools/glyph_script_demo.py draws the base layer with the host's renderer,
which predates the current legends (Esc in the 19px mid face, Ctrl and Alt as words) and
knows no OS. This runs that demo's main() unchanged, except that build_frame() hands
back tutorial_screens' layer 1 (PK_OS=kde, the video's desktop) as each key's display;
the script glyphs still come from the shipped fantasy font pack.

    PK_SKIP_LLD_CHECK=1 QT_QPA_PLATFORM=offscreen <host python> render/glyph_gif_promo.py out.gif
"""
import copy
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
HOST = os.environ.get("PK_HOST", os.path.join(ROOT, "PolyKybdHost"))
os.environ.setdefault("PK_OS", "kde")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HOST, "tools"))
import tutorial_screens as ts  # noqa: E402
import glyph_script_demo as gsd  # noqa: E402

L1 = ts.Screens("en-US").layer("_L1").keys
_build = gsd.build_frame


def build_frame(*a, **kw):
    fr = _build(*a, **kw)
    out = {}
    for mp, c in fr.items():
        arr = L1.get(mp)
        if arr is None or getattr(c, "_oled", None) is None:
            out[mp] = c
            continue
        nc = copy.copy(c)
        nc._oled = Image.fromarray(((np.asarray(arr) > 0.5) * 255).astype(np.uint8), "L")
        out[mp] = nc
    return out


gsd.build_frame = build_frame
sys.argv = [sys.argv[0], "--out", sys.argv[1]] + sys.argv[2:]
gsd.main()
