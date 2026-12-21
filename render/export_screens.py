"""Draw what the displays show on layer 0, for screens.py (PolyKybdHost's renderer).

    QT_QPA_PLATFORM=offscreen ../PolyKybdHost/.venv/bin/python render/export_screens.py [host checkout] [board.json layer]

With a board file and a layer number (a board.json for another base layer, in
export_preview_data.py's format), it writes screens_layer<N>.png/.json and
status_{left,right}_l<N>.png instead, so a render can show what that layer draws.

Writes render/textures/screens_layer0.png, an atlas of every key display's
72x40 legend (one cell per key, 10 columns), screens_layer0.json (matrix
"row,col" -> cell), and status_{left,right}.png, the two 128x64 status panels.
These are the RAW framebuffers, light pixels on pure black; the render does
the glow. ⚠️ The editor draws its panels on a dark ground (8, 10, 14), not
black, and screens.py makes every pixel emit, so that ground lit the whole
active area a metallic grey. `unlit()` maps it to black: an off OLED pixel
emits nothing. The legends come from the host layout editor's preview code over the
keymap in its shipped preview data (polyhost/res/preview/board.json, the
firmware's default keymap), so they are what the editor's Preview mode draws.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "PolyKybdHost"))
sys.path.insert(0, HOST)

from PyQt5.QtGui import QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from polyhost.gui.layout_dialog import kb_layout_dialog as kb  # noqa: E402

COLS, ROWS = 8, 10                      # the split72 matrix
CONFIG_H = os.path.join(HOST, "..", "qmk_firmware", "keyboards", "polykybd", "config.h")


def stored_layers():
    """How many layers the firmware stores (DYNAMIC_KEYMAP_UPDATE_MAX_LAYER_COUNT): what
    a keyboard reports to the editor. The preview names layer keys by index and takes
    a smaller count for older firmware, which has fewer stored layers before the
    flash ones; with 8 on firmware that stores 9, TO(_EMJ) and MO(_ADDLANG1) decoded
    to the wrong layers and drew nothing. 8 without a firmware checkout."""
    if os.path.exists(CONFIG_H):
        m = re.search(r"#define\s+DYNAMIC_KEYMAP_UPDATE_MAX_LAYER_COUNT\s+(\d+)",
                      open(CONFIG_H, encoding="utf-8").read())
        if m:
            return int(m.group(1))
    return 8


LAYERS = stored_layers()
CELL_W, CELL_H, ATLAS_COLS = 72, 40, 10
# the export could not resolve this token to a number; HYPR(KC_NO) is QK_MODS | 0x0F << 8
UNRESOLVED = {"KC_HYPR": 0x0F00}
# Keys the editor preview draws nothing for, drawn from the firmware's own legend
# (keycode_helper.c): KC_HYPR is " " PRIVATE_HYPER, the dizzy glyph U+1F4AB.
FIRMWARE_CPS = {0x0F00: [0x20, 0x1F4AB]}

BOARD = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HOST, "polyhost", "res", "preview", "board.json")
LAYER = int(sys.argv[3]) if len(sys.argv) > 3 else 0
board = json.load(open(BOARD, encoding="utf-8"))
keys = []
for k in board["keys"]:
    code = k["keycode"] if k["keycode"] is not None else UNRESOLVED.get(k["token"], 0)
    keys.append((tuple(k["matrix"]), code))
buf = [0] * (COLS * ROWS * LAYERS)


def layer_names():
    """The base layouts' full names from the firmware's layer_names.c (what the
    split72 status panel prints), L<n> past them or without a firmware checkout."""
    path = os.path.join(HOST, "..", "qmk_firmware", "keyboards", "polykybd", "layer_names.c")
    names = []
    if os.path.exists(path):
        src = open(path, encoding="utf-8").read()
        block = re.search(r"layouts\[\]\s*=\s*\{(.*?)\n\};", src, re.S)
        if block:
            names = re.findall(r'\{\s*U"([^"]*)"', block.group(1))
    return names + [f"L{i}" for i in range(len(names), LAYERS)]
for (r, c), code in keys:
    buf[r * COLS + c] = code


class Core:
    """Just enough of PolyCore for the dialog to open with this keymap."""
    def keymap_layer_names(self): return True, layer_names()[:LAYERS]
    def keymap_layer_count(self): return True, LAYERS
    def keymap_buffer(self, *a, **k): return True, buf
    def keymap_default_layer(self): return True, 0
    def macro_list(self): return True, {"macros": [], "count": 0}
    def subscribe(self, cb): return lambda: None


class Settings:
    MATRIX_COLUMNS, MATRIX_ROWS = COLS, ROWS


def unlit(img):
    """The image with its darkest colour (the panel ground) set to pure black."""
    img = img.convertToFormat(QImage.Format_RGB32)
    ground = min(img.pixel(x, y) & 0xFFFFFF for y in range(img.height()) for x in range(img.width()))
    for y in range(img.height()):
        for x in range(img.width()):
            if img.pixel(x, y) & 0xFFFFFF == ground:
                img.setPixel(x, y, 0xFF000000)
    return img


d = kb.KbLayoutDialog(Core(), Settings())
# PK_LANG=xx-YY draws the legends in that language (the editor's "Preview
# language"), for close-ups of a language layout; the atlas name gets the code
LANG = os.environ.get("PK_LANG")
if LANG and not d._preview.set_language(LANG):
    sys.exit(f"preview has no language {LANG}; it knows {', '.join(d._preview.languages)}")
names = d.keycode_browser.get_keycode_to_name_mapping()
n_rows = (len(keys) + ATLAS_COLS - 1) // ATLAS_COLS
atlas = QImage(ATLAS_COLS * CELL_W, n_rows * CELL_H, QImage.Format_RGB32)
atlas.fill(0)
cells, blank = {}, []
p = QPainter(atlas)
for i, ((r, c), code) in enumerate(keys):
    img = d._preview.render(code, names.get(code)) if code else None
    if img is None and code in FIRMWARE_CPS:
        img = d._preview._to_qimage(d._preview._ld.render_static_cps(d._preview._R, FIRMWARE_CPS[code]))
    if img is None:
        blank.append(f"{r},{c}")
        continue
    x, y = (i % ATLAS_COLS) * CELL_W, (i // ATLAS_COLS) * CELL_H
    p.drawImage(x, y, unlit(img))
    cells[f"{r},{c}"] = [x, y]
p.end()
out = os.path.join(HERE, "textures")
# PK_STATUS_LANGS="en-US,el-GR,...": only the status panels of this layer, once per
# language (status_{left,right}_l<N>_<lang>.png in textures/promo/, for promo_prep.py)
if os.environ.get("PK_STATUS_LANGS"):
    from PIL import Image as _PI
    from polyhost.services import status_screen as ss
    _sr = kb.StatusScreenRenderer(d._preview.status_faces())
    os.makedirs(os.path.join(out, "promo"), exist_ok=True)
    for _lang in os.environ["PK_STATUS_LANGS"].split(","):
        for _side in ("left", "right"):
            _im = _PI.new("L", (128, 64), 0)
            for _x, _y in ss.render(_side, _sr._faces, layer=LAYER, layout=d._layer_name(LAYER), lang=_lang):
                if 0 <= _x < 128 and 0 <= _y < 64:
                    _im.putpixel((_x, _y), 255)
            _im.save(os.path.join(out, "promo", f"status_{_side}_l{LAYER}_{_lang}.png"))
    sys.exit(0)
name = f"screens_layer{LAYER}" + (f"_{LANG}" if LANG else "")
atlas.save(os.path.join(out, name + ".png"))
with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
    json.dump({"cell": [CELL_W, CELL_H], "size": [atlas.width(), atlas.height()],
               "fw_version": board.get("fw_version"), "keys": cells}, f, indent=1)
sr = kb.StatusScreenRenderer(d._preview.status_faces())
for side in ("left", "right"):
    suffix = f"_l{LAYER}" if LAYER else ""
    unlit(sr.render(side, LAYER, d._layer_name(LAYER))).save(os.path.join(out, f"status_{side}{suffix}.png"))
    if LANG:
        # with PK_LANG, also panels that name that language (the plain ones say en-US):
        # status_<side>_l<N>_<lang>.png, used with PK_STATUS=_l<N>_<lang>
        from polyhost.services import status_screen as ss
        img = QImage(ss.PANEL_W, ss.PANEL_H, QImage.Format_RGB32)
        img.fill(0xFF000000)
        for x, y in ss.render(side, sr._faces, layer=LAYER, layout=d._layer_name(LAYER), lang=LANG):
            img.setPixel(x, y, 0xFFCFE7F5)  # the editor preview's lit colour
        img.save(os.path.join(out, f"status_{side}_l{LAYER}_{LANG}.png"))
print(f"{len(cells)} legends, blank: {blank}")
