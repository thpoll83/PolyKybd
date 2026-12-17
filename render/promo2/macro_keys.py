"""The six greeting macro keys of the second promo, drawn as the firmware draws a macro
key (PolyKybdHost tools/macro_label_preview.py, a model of render_macro_key()): the
macro number in the Mid face over the label along the bottom edge.

    cells = macro_cells()     # {"0,1": 40x72 bool, ...} for the number row 1..6
"""
import os
import sys

import numpy as np

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, HOST)

# key, label, text: the number row's keys 1..6 on the left half
MACROS = [("0,1", "Merry", "Merry Christmas!"), ("0,2", "Frohe", "Frohe Weihnachten!"),
          ("0,3", "Feliz", "Feliz Navidad!"), ("0,4", "Buon", "Buon Natale!"),
          ("0,5", "God Jul", "God Jul!"), ("0,6", "Vrolijk", "Vrolijk kerstfeest!")]


def macro_cells():
    from polyhost.services.macro_label import default_font_dir, load_caption_faces
    from tools import macro_label_preview as mlp
    fd = default_font_dir()
    faces = load_caption_faces(fd)
    mid = mlp._load(fd, "util_font.h", mlp.MID_FONT_SYMBOL)
    out = {}
    for i, (key, label, _text) in enumerate(MACROS):
        px, clipped, kept = mlp.render(label, i, faces, mid)
        assert clipped == 0 and kept == label, (label, clipped, kept)
        out[key] = np.array(px, bool)
    return out
