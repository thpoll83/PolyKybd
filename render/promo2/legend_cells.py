"""Layer-1 key screens at the three legend sizes (HID cmd 34: 0 small, 1 medium, 2 large),
drawn as PolyKybdHost's tools/render_legend_size_figure.py --board draws them: lang_demo's
build_frame through oled_preview.render_key, the firmware's keymap and language LUT.

    cells = legend_cells(size)    # {"r,c": 40x72 bool}
"""
import os
import sys

import numpy as np

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "PolyKybdHost")
FW = os.environ.get("PK_QMK", os.path.join(HOST, "..", "qmk_firmware", "keyboards", "polykybd"))
sys.path.insert(0, os.path.join(HOST, "tools"))
sys.path.insert(0, HOST)


def legend_cells(size, lang="en-US", layer="stag"):
    import render_legend_size_figure as RL
    import lang_demo as LD
    from gfx_font import fw_file
    RL.OP.OVERSHOOT = 0
    matrices = LD.parse_layout_matrix(os.path.join(FW, "split72", "keyboard.json"))
    kcs = LD.parse_base_layer_keycodes(os.path.join(FW, "split72", "keymaps", "default", "keymap.c"),
                                       LD.BASE_LAYOUTS[layer])
    matrix_kc = dict(zip(matrices, kcs))
    static_map = LD.parse_static_text_map(fw_file(FW, "keys_com/keycode_helper.c"))
    L, R = RL.load(FW)
    frame = LD.build_frame(L, R, matrix_kc, lang, static_map, size)
    out = {}
    for mp, c in frame.items():
        img = getattr(c, "_oled", None)
        if img is not None:
            a = np.asarray(img.convert("L")) > 127
            out[mp] = a[:40, :72]
    return out
