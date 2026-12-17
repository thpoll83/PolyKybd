"""The status OLEDs' right (RGB) panel for the second promo: effect 49 "Fireplace" (its
index in split72's rgb_matrix enum, read from the preprocessed enum of the FIREPLACE
build), drawn by qmk_firmware dev/tools/status_oled_preview.py, the model of
split72/status_oled.c. That model always prints layer 0; layer() swaps in the layer digit
the panel's first number draws. The left panels are v1's textures (status_left_l1_en-US,
status_left_l8): the effect is not on them.

    img = right_panel(layer=1)    # 64x128 uint8 (255 lit)
"""
import os
import sys

import numpy as np

FW = os.environ.get("PK_QMK", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                           "qmk_firmware", "keyboards", "polykybd"))
FIREPLACE = 49


def _sp():
    sys.path.insert(0, os.path.join(FW, "dev", "tools"))
    import status_oled_preview as SP
    return SP


def right_panel(layer=1, rgb=(20, 255, 100, 128, FIREPLACE, "Fireplace"), lang="en-US"):
    SP = _sp()
    fonts = SP.load_fonts()
    real_s, first = SP.s, [True]

    def s(text):
        if first[0] and text == "0":
            first[0] = False
            return real_s(str(layer))
        return real_s(text)
    SP.s = s
    try:
        pts = SP.build_panel("R", *fonts, 50, rgb, lang, 0, "Qwerty")
    finally:
        SP.s = real_s
    img = np.zeros((SP.P_H, SP.P_W), np.uint8)
    for x, y in pts:
        if 0 <= x < SP.P_W and 0 <= y < SP.P_H:
            img[y, x] = 255
    return img
