"""Every keycap and status picture the second promo needs from PolyKybdHost and
qmk_firmware, built once with the host's venv (PyQt5 for the keycap preview) into one
.npz the compositor (Blender's Python) reads:

    legend_s0 / legend_s2   layer 1 at legend size small / large (legend_cells.py)
    macro                   the six greeting macro keys (macro_keys.py)
    media                   prev, play/pause, next, mute as the editor's Preview draws them
    status_r_l1 / _l8       the right panel, effect 49 Fireplace, layer 1 / 8 (status_panels.py)
    mark                    the PolyKybd mark (app_icons.polykybd_mark), for Esc at the end

Each cell dict is stored as one array per label, key "<group>|<label>".

    QT_QPA_PLATFORM=offscreen python assets.py <out.npz>
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
HOST = os.path.join(HERE, "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, HOST)

import legend_cells  # noqa: E402
import macro_keys  # noqa: E402
import greeting_board  # noqa: E402
import status_panels  # noqa: E402

# the media keys the layout editor clip assigns (scripts/rec_editor.py EDITS)
MEDIA = [("5,1", "KC_MEDIA_PREV_TRACK"), ("5,2", "KC_MEDIA_PLAY_PAUSE"),
         ("5,3", "KC_MEDIA_NEXT_TRACK"), ("5,4", "KC_AUDIO_MUTE")]


def media_cells():
    from PyQt5.QtGui import QGuiApplication
    from polyhost.gui.layout_dialog import qmk_keycode_helper as qk
    from polyhost.gui.layout_dialog.keycap_preview import KeycapPreview
    QGuiApplication.instance() or QGuiApplication([])
    names = qk.parse_qmk_keycodes(qk.HEADER_FILE)
    prev = KeycapPreview()
    out = {}
    for key, name in MEDIA:
        img = prev.render(names[name], name)
        assert img is not None, name
        img = img.convertToFormat(img.Format_Grayscale8)
        w, h = img.width(), img.height()
        ptr = img.constBits()
        ptr.setsize(img.bytesPerLine() * h)
        a = np.frombuffer(ptr, np.uint8).reshape(h, img.bytesPerLine())[:, :w] > 127
        assert a.shape == (40, 72), (name, a.shape)
        out[key] = a
    return out


def main():
    out = sys.argv[1]
    data = {}
    for group, cells in (("legend_s0", legend_cells.legend_cells(0)),
                         ("legend_s2", legend_cells.legend_cells(2)),
                         ("macro", macro_keys.macro_cells()),
                         ("media", media_cells()),
                         ("end0", greeting_board.tiles(0)),
                         ("end1", greeting_board.tiles(1)),
                         ("pre0", greeting_board.letterless(0)),
                         ("pre1", greeting_board.letterless(1))):
        for lab, a in cells.items():
            data[f"{group}|{lab}"] = np.asarray(a, bool)
    from polyhost.services.app_icons import polykybd_mark
    data["mark"] = np.asarray(polykybd_mark(), bool)        # the end: the mark on Esc, as v1
    data["status_r_l1"] = status_panels.right_panel(1)
    data["status_r_l8"] = status_panels.right_panel(8)
    np.savez_compressed(out, **data)
    print(out, len(data), "arrays")


if __name__ == "__main__":
    main()
