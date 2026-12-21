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

# key, label, text, icon: the number row's keys 1..6 on the left half. The icons are
# glyphs of the keyboard's emoji / symbol font packs, drawn above the label ("Icon above
# the label", the Macros tab's style), as the firmware's render_macro_key() does.
MACROS = [("0,1", "Merry", "Merry Christmas!", 0x1F384),        # Christmas tree
          ("0,2", "Frohe", "Frohe Weihnachten!", 0x1F31F),      # glowing star
          ("0,3", "Feliz", "Feliz Navidad!", 0x1F381),          # wrapped gift
          ("0,4", "Buon", "Buon Natale!", 0x1F514),             # bell
          ("0,5", "God Jul", "God Jul!", 0x1F98C),              # reindeer
          ("0,6", "Vrolijk", "Vrolijk kerstfeest!", 0x1F9E6)]   # Christmas stockings (a snowman is drawn halved here)


def macro_cells():
    """{key: 40x72 bool}: each greeting key as the keyboard draws it, through the host's
    MacroKeycapRenderer (a model of render_macro_key(), with the same fonts)."""
    from PyQt5.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from polyhost.device.command_ids import MacroStyle
    from polyhost.gui.layout_dialog.macro_keycap_render import MacroKeycapRenderer
    from polyhost.services import macro_label as ml
    from polyhost.services import macro_look as mkl
    faces = ml.load_caption_faces(ml.default_font_dir())
    mid = mkl.load_ui_font(ml.default_font_dir(), "util_font.h", mkl.MID_FONT_SYMBOL)
    fonts, _src = mkl.load_render_fonts()
    ladder = mkl.caption_ladder(mkl.load_pack_fonts(), mid_font=mid, nano_font=faces[-1])
    r = MacroKeycapRenderer(fonts, faces[-1], mid, ladder, faces)
    out = {}
    for i, (key, label, _text, icon) in enumerate(MACROS):
        assert mkl.find_glyph(fonts, icon) is not None, (label, hex(icon))
        q = r.render(label, MacroStyle.ICON.value, icon=icon, index=i)
        px = np.array([[q.pixel(x, y) & 0xFF for x in range(q.width())] for y in range(q.height())])
        out[key] = px > 127
    return out
