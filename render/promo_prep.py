"""The promo video, step 1 (the host's Python): every frame's keycap screens.

    PK_SKIP_LLD_CHECK=1 <host python> render/promo_prep.py <out dir> <board_L1.json>

Run from the PolyKybd checkout with PolyKybdHost (main) and qmk_firmware (PolyKybd)
beside it. <board_L1.json> is board_layer.py's layer 1 (render/promo_build.sh writes it).
The screens come from the models the docs renders use: tutorial_screens.Screens for
layers, app overlays, languages and the Intl picker, the firmware's emoji search
reference (features/emoji/emoji_dict.py), its Win-key hint table (os_hints.c) with the
shipped hint font, and fw_anim_sim for Eden.

Writes <out>/states.npz (one 40x72 bit screen per key per state), <out>/plan.json (per
frame: what to show) and <out>/sounds.json (when, which sound, from where on the board).
comp.py (Blender's Python) lights the screens through the rendered layers.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
# the video's desktop is KDE: the board shows the KDE logo on the GUI keys
os.environ.setdefault("PK_OS", "kde")
import keymatch  # noqa: E402
import tutorial_screens as ts  # noqa: E402
from fw_anim_sim import FwSim, mp_to_half_idx  # noqa: E402

PK = os.path.join(ROOT, "qmk_firmware", "keyboards", "polykybd")
sys.path.insert(0, os.path.join(PK, "features", "emoji"))
import emoji_dict as edict  # noqa: E402

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
FPS, BEAT = 30, 0.5
S = ts.Screens()
BOARD = json.load(open(sys.argv[2], encoding="utf-8"))
POSOF = {k["token"]: "{},{}".format(*k["matrix"]) for k in BOARD["keys"]}
KLE = {lab: (cx, cy) for lab, cx, cy in keymatch.kle_keys(
    os.path.join(ROOT, "PolyKybdHost", "polyhost", "res", "polykybd-split72.json"))}

STATES = {}
STATUS = {}     # state -> (left, right) 64x128 status panels; a state without one is dark


def search_status(query, total):
    """The search screen of status_oled.c: "Emoji search" (_Small_ 15 px) at y 13, the
    query and a cursor in the keycap fonts at y 44, "<n> results" at y 62; both halves."""
    from gfx_font import load_ui_font, GfxGlyphRenderer
    from polyhost.services import status_screen as ss
    small = load_ui_font(os.path.join(PK, "fonts"), "NotoSans_Medium_Base_8pt.h", "NotoSans_Regular_Small_15px7b")
    gr = GfxGlyphRenderer(os.path.join(PK, "fonts"))
    img = np.zeros((64, 128), bool)

    def setpix(x, y):
        if 0 <= x < 128 and 0 <= y < 64:
            img[y, x] = True
    ss.draw(setpix, small, 0, 13, [ord(c) for c in "Emoji search"])
    x = 0
    for c in query + "_":
        f = gr._font_for(ord(c))
        ss.draw(setpix, f, x, 44, [ord(c)])
        g = f.glyphs[ord(c) - f.first]
        x += g["xAdvance"]
    if query:
        ss.draw(setpix, small, 0, 62, [ord(c) for c in f"{total} result" + ("" if total == 1 else "s")])
    return img, img


def state(name, keys):
    STATES[name] = {mp: (np.asarray(a) > 0.5) for mp, a in keys.items() if a is not None}
    return name


L1 = state("L1", S.layer("_L1").keys)
# every overlay, hint and the Intl picker sits on layer 1, the layer a board boots on
for a in ("gimp", "blender_object", "blender_edit_mesh", "gmail", "figma_web", "excalidraw", "zeroad"):
    state(a, S.app(a, base="_L1").keys)
state("zeroad_ctrl", S.app("zeroad", "ctrl", base="_L1").keys)
for code in ("el-GR", "fr-FR", "ja-JP", "de-DE", "ko-KR", "hi-IN", "iu-CA", "mi-NZ", "th-TH"):
    state(code, ts.Screens(code).layer("_L1").keys)
# Intl held: every letter shows its chosen variation; e has é chosen (the board keeps a
# pick made once on the picker row), so Intl+E types é
state("intl_e", S.intl("e", picker=True, chosen={"e": 1}, base_layer="_L1").keys)
# the language menu (KC_LANG): region tabs on the top row, the region's flags below;
# America first (English selected), then Asia, where Korea's flag is LSLOT 14 (2,3)
state("menu_am", S.lang_menu(0).keys)
state("menu_asia", S.lang_menu(4).keys)

# the MIDI layer: the cells of textures/promo/screens_layer8 (export_screens.py, layer 8);
# a played key shows its display inverted
def _atlas_cells(name):
    from PIL import Image as _Ia
    j_ = json.load(open(os.path.join(HERE, "textures", "promo", name + ".json"), encoding="utf-8"))
    im_ = np.asarray(_Ia.open(os.path.join(HERE, "textures", "promo", name + ".png")).convert("L")) > 127
    return {lab: im_[y:y + 40, x:x + 72] for lab, (x, y) in j_["keys"].items()}


MIDI_CELLS = _atlas_cells("screens_layer8")
state("midi", MIDI_CELLS)
# after OCT 5 (MI_OC4, matrix 8,5): the firmware's MIDI legends at octave index 6, every
# note key naming its note an octave higher (export_screens.py with the MIDI legend word
# midi_cfg_pack(6, 0, 127, 0); promo_work/scripts/keys_midi_oct5.sh renders its close-ups)
# and after OCT 2 (MI_OC1, matrix 8,2): octave index 3, two octaves down, for the
# contrabass (midi_cfg_pack(3, 0, 127, 0); keys_midi_oct2.sh)
# {"shift" of the phrase: (state/still prefix, atlas, the octave key)}
OCTAVES = {12: ("o5", "screens_layer8_oct5", "8,5"), -24: ("o2", "screens_layer8_oct2", "8,2")}
OCT_CELLS = {}
for _pre, _atlas, _key in OCTAVES.values():
    OCT_CELLS[_pre] = _atlas_cells(_atlas)
    state("midi_" + _pre, OCT_CELLS[_pre])
    state("midi_" + _pre + "_" + _key, {**OCT_CELLS[_pre], _key: ~OCT_CELLS[_pre][_key]})
# the note keys (keymap _ML): C..G on the left, G# to F one octave up on the right
MIDI_KEY = {60: "2,1", 61: "1,2", 62: "2,2", 63: "1,3", 64: "2,3", 65: "2,4", 66: "1,5", 67: "2,5",
            68: "6,2", 69: "7,2", 70: "6,3", 71: "7,3", 72: "7,4", 73: "6,5", 74: "7,5", 75: "6,6",
            76: "7,6", 77: "7,7"}
for lab_ in set(MIDI_KEY.values()):
    state("midi_" + lab_, {**MIDI_CELLS, lab_: ~MIDI_CELLS[lab_]})
    for _pre, _c in OCT_CELLS.items():
        state("midi_" + _pre + "_" + lab_, {**_c, lab_: ~_c[lab_]})

# emoji search: the reference search the firmware mirrors, English dictionary
DICT = edict.Dict(edict.build("en"))
# Each key gets the legend string emj_display_text() (features/emoji/emoji_layer.c)
# builds in search mode, drawn by the host's copy of the firmware's legend renderer:
# results on the tab keys, the base layer's letters on the slots, the page keys'
# "page/pages" (blank on one page), the mode key's 🥳 with its toggle knob up,
# Clear, Space and Backspace, and the recents row (the Preset key's emoji).
EMJ_TOKS = dict(zip(ts.MATRICES, ts.ld.parse_base_layer_keycodes(ts.KEYMAP, "_EMJ")))
L1_TOKS = dict(zip(ts.MATRICES, ts.ld.parse_base_layer_keycodes(ts.KEYMAP, "_L1")))
_src = open(os.path.join(PK, "features", "emoji", "emoji_layer.c"), encoding="utf-8").read()
import re as _re0
PRESET = [int(v, 16) for v in _re0.findall(r"0x([0-9A-Fa-f]+)",
                                          _src[_src.index("emj_preset_cps[MRU_CAP] = {"):].split("};")[0])]
EMJ_BASE = S.layer("_EMJ", base="_L1").keys


def _cstr(cps):
    """A C string literal as the legend tables write one: ASCII as is, the rest as \\x
    escapes (only ever last here, so no hex digit can follow and extend one)."""
    return "U\"" + "".join(chr(c) if 0x20 <= c < 0x7F and chr(c) not in '"\\' else "\\x%X" % c
                            for c in cps) + "\""


def _toggle(a):
    """draw_mode_toggle(): a 15x34 pill (2 px ring, radius 6) at x 56, y 3, knob up."""
    from PIL import Image as _Im, ImageDraw as _Dr
    img = _Im.fromarray((np.asarray(a) > 0.5).astype(np.uint8) * 255)
    d = _Dr.Draw(img)
    d.rounded_rectangle((56, 3, 56 + 14, 3 + 33), 6, outline=255, width=2)
    d.rounded_rectangle((59, 7, 59 + 8, 7 + 8), 3, fill=255)
    return np.asarray(img) > 127


def search_state(query):
    cps = DICT.search(query)[0] if query else []
    pages = (len(cps) + 11) // 12
    exprs = {}
    for mp, tok in EMJ_TOKS.items():
        m = _re0.match(r"KC_EMJ_CAT\((\d+)\)", tok)
        if m:
            n = int(m.group(1))
            exprs[mp] = _cstr([0x20, 0x20, cps[n]]) if n < len(cps) else 'U""'
            continue
        m = _re0.match(r"ESLOT\((\d+)\)", tok)
        if m:
            b = L1_TOKS.get(mp, "")
            letter = b[3].lower() if len(b) == 4 and b.startswith("KC_") and b[3].isalpha() else None
            exprs[mp] = _cstr([0x20, 0x20, ord(letter)]) if letter else 'U""'
            continue
        m = _re0.match(r"EMRU\((\d+)\)", tok)
        if m:
            exprs[mp] = _cstr([0x20, 0x20, PRESET[int(m.group(1))]])
            continue
        if tok in ("KC_EMJ_PAGE_PREV", "KC_EMJ_PAGE_NEXT"):
            arrow = "ICON_LEFT" if tok.endswith("PREV") else "ICON_RIGHT"
            exprs[mp] = ('U"\\x06" %s U"\\x16\\x06\\x06\\x06" U"1/%d"' % (arrow, pages)) if pages > 1 else 'U""'
        elif tok == "KC_EMJ_MODE":
            exprs[mp] = _cstr([0x20, 0x1F973])
        elif tok == "KC_EMJ_S_CLEAR":
            exprs[mp] = 'U"Clear"'
        elif tok == "KC_EMJ_S_SPACE":
            exprs[mp] = "ICON_SPACE"
        elif tok == "KC_EMJ_S_BKSP":
            exprs[mp] = "TECHNICAL_ERASELEFT"
    static = dict(S.static)
    toks = {}
    for mp, e in exprs.items():
        static["PROMO_" + mp] = e
        toks[mp] = "PROMO_" + mp
    fr = ts.ld.build_frame(S.L, S.R, toks, S.lang, static, 0)
    keys = {mp: a for mp, a in EMJ_BASE.items() if mp not in exprs}   # KC_BASE, KC_EMJ_CLEAR
    for mp, c in fr.items():
        o = getattr(c, "_oled", None)
        keys[mp] = ts._arr(o) if o is not None else np.zeros((40, 72), np.float32)
    mode = next(mp for mp, t in EMJ_TOKS.items() if t == "KC_EMJ_MODE")
    keys[mode] = _toggle(keys[mode])
    name = state("search_" + query, keys)
    STATUS[name] = search_status(query, len(cps))
    return name, cps


# the reminder, all on the left half: PICK on Q W E R, UP on S D, KIDS! on Z X C V B.
# Each letter is what the MCP server's draw_key draws (services/key_drawing.py) for
# a filled rect and the letter at size 40, centred, four times 1 px apart, "erase": true
# (big_letters), with legend false (the drawing replaces it).
from PIL import Image as _I  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "PolyKybdHost"))
from polyhost.services import key_drawing  # noqa: E402


def big_letters(text, mps, invert=False, weight=1):
    """Bold: the largest text draw_key allows (40), stamped at offsets 0..weight px each
    way (weight 1: four 1 px offsets; 2: a heavier 3 x 3 spread).
    invert: a lit screen with the letters cut out ("erase")."""
    offs = [(-dx, dy) for dx in range(weight + 1) for dy in range(weight + 1)]
    def shapes(ch):
        base = [{"rect": [0, 0, 72, 40], "fill": True}] if invert else []
        return base + [{"text": ch, "at": [36 + dx, 20 + dy], "size": 40, "align": "center",
                        "valign": "middle", **({"erase": True} if invert else {})}
                       for dx, dy in offs]
    return {mp: key_drawing.render(shapes(ch))[0] for mp, ch in zip(mps, text)}


ROW1_L = [POSOF[t] for t in ("KC_Q", "KC_W", "KC_E", "KC_R")]
ROW1_R = [POSOF[t] for t in ("KC_S", "KC_D")]
ROW2_L = [POSOF[t] for t in ("KC_Z", "KC_X", "KC_C", "KC_V", "KC_B")]
# the reminder: a cake built from 24 key tiles on the left half (rows 0-3, keys 1-6), each
# key drawn with the MCP server's draw_key shapes (services/key_drawing.py): a striped
# candle with its flame on the number row, frosting with drips, the cake with CAKE cut out
# of it, and the plate with !DONE!; the flames flicker (cake / cake_f); cake_<flick><phase>
# invert every second display of the candle row, the two halves swapping slowly
CAKE_ROWS = 4
CAKE_KEYS = [f"{r},{c}" for r in range(CAKE_ROWS) for c in range(1, 7)]


def cake_tile(r, k, flick):
    if r == 0:
        cx = 36 + (k % 2) * 6 - 3
        fy = 2 + (2 if (k + flick) % 2 else 0)
        return ([{"rect": [cx - 4, 18, 9, 22], "fill": True}]
                + [{"line": [cx - 4, 22 + s_, cx + 4, 18 + s_], "width": 2, "erase": True} for s_ in (0, 8, 16)]
                + [{"polygon": [[cx, fy], [cx - 6, fy + 10], [cx, fy + 15], [cx + 6, fy + 10]], "fill": True}])
    if r == 1:
        return ([{"rect": [0, 14, 72, 26], "fill": True}]
                + [{"ellipse": [2 + j * 18, 8, 14, 14], "fill": True} for j in range(4)]
                + [{"ellipse": [6 + j * 18, 30, 6, 16], "fill": True, "erase": True} for j in range(4)])
    if r == 2:
        sh = [{"rect": [0, 0, 72, 40], "fill": True}, {"line": [0, 6, 71, 6], "width": 2, "erase": True}]
        if 1 <= k <= 4:                    # bold: the letter stamped at a 3 x 3 spread of 1 px
            sh += [{"text": "CAKE"[k - 1], "at": [35 + dx, 22 + dy], "size": 32, "align": "center",
                    "valign": "middle", "erase": True} for dx in range(3) for dy in range(3)]
        return sh
    if k in (0, 5):                        # "!" as a bar and a dot (stamped, the gap fills)
        return [{"rect": [0, 0, 72, 6], "fill": True}, {"rect": [33, 11, 6, 17], "fill": True},
                {"rect": [33, 31, 6, 6], "fill": True}]
    return [{"rect": [0, 0, 72, 6], "fill": True}] + [
        {"text": "!DONE!"[k], "at": [35 + dx, 23 + dy], "size": 30, "align": "center", "valign": "middle"}
        for dx in range(3) for dy in range(3)]


for _f, _inv, _name in ((0, None, "cake"), (1, None, "cake_f"),
                        *[(f_, p_, f"cake_{f_}{p_}") for f_ in (0, 1) for p_ in (0, 1)]):
    msg = dict(STATES[L1])
    for _r in range(CAKE_ROWS):
        for _k in range(6):
            mp_ = f"{_r},{_k + 1}"
            assert mp_ in msg, f"no screen at {mp_}"
            msg[mp_] = key_drawing.render(cake_tile(_r, _k, _f))[0].astype(bool)
            if _inv is not None and _r == 0 and _k % 2 == _inv:     # the candle row only
                msg[mp_] = ~msg[mp_]
    STATES[_name] = msg
# Win held: the firmware's own hint table (features/hints/os_hints.c, the Windows
# Super branch), drawn with the shipped hint font over the legend, with the 3 px
# courtyard the firmware clears around an overlay
import re as _re
sys.path.insert(0, os.path.join(ROOT, "PolyKybdHost", "tools"))
from gfx_font import GfxGlyphRenderer, BUFFER_X  # noqa: E402
_t = open(os.path.join(PK, "features", "hints", "os_hints.c"), encoding="utf-8").read()
_i = _t.index("} else if (wm && mods_now == MOD_LGUI) {")
_seg = _t[_i:_t.index("\n    }", _i + 10)]
_named = dict(_re.findall(r'#define (ICON_HINT_\w+)\s+U"\\x([0-9A-Fa-f]+)"',
                          open(os.path.join(PK, "lang", "named_glyphs.h"), encoding="utf-8").read()))
_gr = GfxGlyphRenderer(os.path.join(PK, "fonts"))
# the Linux desktop (generic Linux, as the video's openbox desktop reports): only the
# cases not gated on win_or_unknown show (Super+D, L, P, Up, Down)
_linux, _kde = set(), set()
for _blk in _re.split(r"(?=case KC_)", _seg):
    _k = _re.match(r"case (KC_\w+)", _blk)
    if _k and "win_or_unknown" not in _blk:
        _linux.add(_k.group(1))
    # KDE Plasma: the generic Linux set, plus the cases gated `|| kde` (Meta+V clipboard)
    if _k and ("win_or_unknown" not in _blk or _re.search(r"\|\|\s*kde\b", _blk)) and "!kde" not in _blk:
        _kde.add(_k.group(1))


def _hint_state(keep):
    hints = dict(STATES[L1])
    _cur = []
    for m in _re.finditer(r"case (KC_\w+)|(ICON_HINT_\w+)", _seg):
        if m.group(1):
            _cur.append(m.group(1))
            continue
        for kc in _cur:
            mp = POSOF.get(kc)
            if mp is None or m.group(2) not in _named or (keep and kc not in keep):
                continue
            img = _I.new("L", (72, 40), 0)
            _gr._blit(img.load(), int(_named[m.group(2)], 16), BUFFER_X)
            icon = np.asarray(img) > 0
            if not icon.any():
                continue
            grow = icon.copy()
            for dy in range(-3, 4):
                for dx in range(-3, 4):
                    grow |= np.roll(np.roll(icon, dy, 0), dx, 1)
            leg = hints.get(mp, np.zeros((40, 72), bool)) & ~grow
            hints[mp] = leg | icon
        _cur = []
    return hints


STATES["win_hints"] = _hint_state(None)
STATES["linux_hints"] = _hint_state(_linux)
STATES["kde_hints"] = _hint_state(_kde)

STATES["question"] = big_letters("?", ["0,0"])
# the PolyKybd mark (PolyKybdHost services/app_icons.py polykybd_mark(), the mark a PolyKybd
# Host window puts on ESC), alone and centred on the ESC display
from polyhost.services.app_icons import polykybd_mark  # noqa: E402
_mk = np.asarray(polykybd_mark(), bool)
_ys, _xs = np.nonzero(_mk)
_ink = _mk[_ys.min():_ys.max() + 1, _xs.min():_xs.max() + 1]
_logo = np.zeros((40, 72), bool)
_y0, _x0 = (40 - _ink.shape[0]) // 2, (72 - _ink.shape[1]) // 2
_logo[_y0:_y0 + _ink.shape[0], _x0:_x0 + _ink.shape[1]] = _ink
STATES["logo"] = {"0,0": _logo}
STATES["dark"] = {}

SIM = FwSim(os.path.join(PK, "features", "anim", "startup_anim.c"),
            os.path.join(PK, "features", "anim", "startup_anim_geom.h"))
HALF = mp_to_half_idx()


def eden_state(ms):
    name = f"eden_{ms}"
    if name not in STATES:
        SIM.idle = False
        keys = {}
        for lab, hx in HALF.items():
            b = SIM.panel(hx[0], hx[1], ms)
            if b is not None:
                keys[lab] = np.asarray(b, bool)
        STATES[name] = keys
    return name


IDLE_DRIFT_MS = 7000           # EDEN_LEGEND_DRIFT_MS in key_render_helpers.c


def eden_idle_state(ms):
    """The idle screensaver (sa_render_idle_frame: SIM with idle set), each key's legend
    over it as eden_idle_erase_legend draws it: at a random spot inside its free space,
    every other row lit, both rolled again every IDLE_DRIFT_MS (as render/idle_gif.py)."""
    name = f"eden_idle_{ms}"
    if name not in STATES:
        SIM.idle = True
        keys = {}
        base = STATES[L1]
        epoch = (ms + 3000) // IDLE_DRIFT_MS
        for lab, hx in HALF.items():
            b = SIM.panel(hx[0], hx[1], ms)
            b = np.zeros((40, 72), bool) if b is None else np.asarray(b, bool)
            g = np.asarray(base.get(lab, np.zeros((40, 72), bool)), bool)
            if g.any():
                ys, xs = np.nonzero(g)
                rng_ = np.random.default_rng((epoch * 2654435761 + sum(map(ord, lab)) * 97) % 2**32)
                dx = int(rng_.integers(-xs.min(), 72 - xs.max()))
                dy = int(rng_.integers(-ys.min(), 40 - ys.max()))
                moved = np.zeros((40, 72), bool)
                moved[ys + dy, xs + dx] = True
                moved[(np.arange(40) + int(rng_.integers(0, 2))) % 2 == 1] = False
                b = b | moved
            keys[lab] = b
        SIM.idle = False
        STATES[name] = keys
    return name


# ---- the shot list ---------------------------------------------------------------
# board: (beats, {"board": state, "rgb": level, "zoom": (cx, cy, k) or None, "ring": {mp: rgb}})
PLAN, SOUNDS = [], []
t_now = [0.0]


def shot(beats, desc, sound=None, at=None):
    n = int(round(beats * BEAT * FPS))
    if sound:
        SOUNDS.append({"t": round(t_now[0], 3), "sound": sound, "key": at})
    for i in range(n):
        d = dict(desc(i / FPS) if callable(desc) else desc)
        d.setdefault("head", HEAD[0])
        PLAN.append(d)
    t_now[0] += n / FPS


def board(st, rgb=0.5, zoom=None, ring=None, caption=None):
    return {"kind": "board", "state": st, "rgb": rgb, "zoom": zoom, "ring": ring, "caption": caption}


CLIP_IDS = {'Gmail: star': 'gmail_star', 'Alt+Tab to GIMP': 'gimp_switch', 'GIMP: zoom to the Paintbrush': 'gimp_z_P', 'GIMP: the Paintbrush turns active': 'gimp_on_P', 'GIMP: the Airbrush turns active': 'gimp_on_A', 'GIMP: Ink turns active': 'gimp_on_K_end', 'Alt+Tab to Blender': 'blender_click', 'Tab in Blender': 'blender_tab', 'Blender: scale': 'blender_scale', 'Blender: extrude': 'blender_extrude', 'Alt+Tab to the browser: Gmail': 'gmail_tab', 'Browser tab: Excalidraw': 'excalidraw_tab', 'Alt+Tab to 0 A.D.': 'zeroad_open', '0 A.D.: a battle': 'zeroad_battle', '0 A.D.: group 1': 'zeroad_selected', 'Alt+Tab to the browser': 'zeroad_to_ff', 'Alt+Tab to the text editor': 'gmail_to_editor', 'Alt+Tab from 0 A.D. to the text editor': 'zeroad_to_editor', 'Typing in the editor': 'editor_type', 'Super+V': 'super_v', 'Gmail: the guesthouse mail': 'gmail_open', 'Gmail: Reply': 'gmail_reply', 'Typing Korean': 'korean_typing', 'Gmail: the search field': 'gmail_search_click', 'é lands in the text': 'intl_e', 'The rocket lands in a chat': 'chat_rocket', 'A piano roll': 'piano_roll', 'Claude Code in a terminal': 'claude_prompt', '14:00 → 15:00': 'clock_jump', "GIMP's toolbox": 'gimp_tools'}


def card(title, lines):
    """A desktop clip to record: render/promo_clips/<clip>.mp4 replaces the card."""
    return {"kind": "card", "title": title, "lines": lines, "clip": CLIP_IDS[title]}


HEAD = [""]                     # the section headline shown on every frame (a working aid)
LZ, RZ = (0.26, 0.47, 2.1), (0.74, 0.47, 2.1)


def flip(state, zoom, caption, plain=2, beats=3, sound="hit", before=None, before_cap="Before"):
    """The keys before (plain, or the previous app's overlay), then the new state, at the
    same framing, so the change reads."""
    shot(plain, board(before or L1, zoom=zoom, caption=before_cap))
    shot(beats, board(state, zoom=zoom, caption=caption), sound)


def section(name):
    HEAD[0] = name


# intro
section("Intro")
TITLE = "Every key is a screen."
INTRO = os.environ.get("PK_INTRO", "1")


def eden(ms, **kw):
    return {"kind": "eden", "state": eden_state(int(ms)), "ms": int(ms), **kw}


def ease(x):
    return x * x * (3 - 2 * x)


if INTRO == "1":      # lights on: the night top view with its rainbow, faded into daylight
    shot(6, lambda t: eden(t * 1000, look="night"), "hit")
    # the night framing, moved onto the day view, so both boards line up in the fade
    shot(2, lambda t: eden(3000 + t * 1000, look="mix", mix=ease(min(t / 1.0, 1.0)), zoom=(0.5, 0.5, 1.0)))
    shot(2, lambda t: eden(4000 + t * 1000, look="day", zoom=(0.5, 0.5, 1.0), over_title=TITLE,
                           title_a=min(t / 0.25, 1.0)), "hit")
elif INTRO == "2":    # close on the left half's outer keys, pulled back to the whole board
    def smoother(x):                  # zero speed and zero acceleration at both ends: no kink
        x = min(max(x, 0.0), 1.0)
        return x * x * x * (x * (6 * x - 15) + 10)
    shot(8, lambda t: eden(t * 1000, look="day",
                           zoom_path={"from": (0.14, 0.47, 3.0), "to": "full", "s": smoother(t / 4.0)}), "hit")
    shot(2, lambda t: eden(4000 + t * 1000, look="day", zoom_path={"from": (0.14, 0.47, 3.0), "to": "full", "s": 1.0},
                           **({"over_title": TITLE, "title_a": min(t / 0.25, 1.0)} if os.environ.get("PK_TITLE", "0") == "1" else {})),
         "hit")
else:                 # the whole board, the title over it
    shot(8, lambda t: eden(t * 1000, look="day"), "hit")
    shot(2, lambda t: eden(4000 + t * 1000, look="day", over_title=TITLE, title_a=min(t / 0.25, 1.0)), "hit")
# it follows your app
section("App overlays: GIMP")
def tap(still, st, tok, caption, pre=0.6):
    """A key close up (PK_STILLS <still>.png), a short tap down (<still>_down.png, its
    display inverted) and up again; the board zoomed on the key without the stills."""
    z_ = {"keys": [POSOF[tok]], "pad": 4.5}
    for beats, down, t0, snd in ((pre, False, 0.0, None), (0.5, True, pre / 2, "type"), (0.5, False, pre / 2 + 0.25, None)):
        shot(beats, lambda t, down=down, t0=t0: {**board(st, zoom=z_, caption=caption),
                                                 "still": still + ("_down" if down else ""), "push": t0 + t},
             snd, POSOF[tok] if snd else None)


tap("key_AltTab_l1", L1, "KC_TAB", "Alt+Tab", pre=1)  # Alt held, Tab tapped, then the switch
shot(3, card("Alt+Tab to GIMP", ["From the file manager to GIMP."]))
BRUSH = [POSOF[t] for t in ("KC_Y", "KC_P", "KC_N", "KC_K")]
# the left half: it carries most of GIMP's icons (20 keys against 11 on the right)
GIMP_L = {"keys": ["0,0", "0,5", "1,1", "1,5", "2,1", "2,5", "3,2", "3,6"], "pad": 1.15}
flip("gimp", GIMP_L, "GIMP: the tools on their keys", plain=0.6)   # the keys change as GIMP shows
# then three tools, no mouse: a close zoom on the first tool's icon in GIMP; for each tool its
# key close up and pressed (3D close-up renders, PK_STILLS key_<letter>.png /
# key_<letter>_down.png; the zoomed board without them), then GIMP close on that icon, still
# inactive for a moment, then active. The next key follows straight away.
shot(1.8, card("GIMP: zoom to the Paintbrush", ["Close on the Paintbrush icon in the toolbox."]))   # the zoom at 1.5x
TOOLS = (("KC_P", "Paintbrush", "GIMP: the Paintbrush turns active", 3),
         ("KC_K", "Ink", "GIMP: Ink turns active", 3.5))
for i, (tok, name, title, cbeats) in enumerate(TOOLS):
    zoom_ = {"keys": [POSOF[tok]], "pad": 4.5}
    # the first tool explains the idea; after it the pace picks up (a shorter look before
    # and after the press)
    pre, post = (0.8, 1.0) if i == 0 else (0.6, 0.8)
    # the key: up, a short tap down (its click), up again; one slow push-in over all three
    for beats, down, t0, snd in ((pre, False, 0.0, None), (0.5, True, pre / 2, "type"), (post, False, pre / 2 + 0.25, None)):
        shot(beats, lambda t, tok=tok, name=name, zoom_=zoom_, down=down, t0=t0: {
            **board("gimp", zoom=zoom_, caption=f"{tok[3:]}: {name}"),
            "still": "key_" + tok[3:] + ("_down" if down else ""), "push": (t0 + t) / 2.0}, snd,
            POSOF[tok] if snd else None)
    shot(cbeats, card(title, [f"Close on the {name} icon: inactive for a moment, then active."]))
section("App overlays: Blender")
# closer board views, framed on where each app's icons sit
GZ = {"keys": ["1,3", "1,4", "2,1", "2,2", "2,3", "2,4", "3,2", "3,3", "3,4", "3,5", "3,6"], "pad": 1.25}
EZ = {"keys": ["1,1", "1,2", "1,3", "1,4", "1,5", "2,1", "2,2", "2,3", "2,4", "2,5"], "pad": 1.3}
ESC_Z = {"keys": [POSOF["KC_ESC"]], "pad": 4.5}


def key_run(steps, rate=1.0):
    """Key close-ups in a row (PK_STILLS), one push-in over all of them: each step is
    (beats, still, state, zoom, caption, sound, key); the push grows with the time from the
    first step, so a cut between stills of the same framing does not jump."""
    t_run = 0.0
    for beats, still, st, zoom_, cap, snd, at in steps:
        shot(beats, lambda t, still=still, st=st, zoom_=zoom_, cap=cap, t_run=t_run: {
            **board(st, zoom=zoom_, caption=cap), "still": still, "push": rate * (t_run + t)}, snd, at)
        t_run += beats * BEAT


def esc_swap(before_still, before_st, before_cap, still, st, cap, hold=2.4):
    """ESC carries the program mark: the old one for a moment, then the new one
    (PK_STILLS key_Esc_*.png)."""
    shot(0.8, lambda t: {**board(before_st, zoom=ESC_Z, caption=before_cap), "still": before_still, "push": t})
    shot(hold, lambda t: {**board(st, zoom=ESC_Z, caption=cap), "still": still, "push": 0.4 + t})


def flip_fast(state, zoom, caption, before, before_cap):
    """flip() at the quicker pace of the later scenes."""
    flip(state, zoom, caption, plain=1.2, beats=2.2, before=before, before_cap=before_cap)


tap("key_AltTab_gimp", "gimp", "KC_TAB", "Alt+Tab")
shot(3.2, card("Alt+Tab to Blender", ["From GIMP to Blender; the switcher shows only these two."]))
esc_swap("key_Esc_gimp", "gimp", "Esc: GIMP", "key_Esc_blender", "blender_object", "Esc: Blender", hold=2.0)
# S, the key used next, close up: GIMP's overlay, then Blender's (key_S_gimp, key_S_blender at
# the same framing), then pressed: S scales the selection
SZ = {"keys": ["2,2"], "pad": 4.5}
key_run([(0.8, "key_S_gimp", "gimp", SZ, "GIMP", None, None),
         (1.0, "key_S_blender", "blender_object", SZ, "S: scale", "hit", None),
         (0.5, "key_S_blender_down", "blender_object", SZ, "S: scale", "type", POSOF["KC_S"]),
         (0.5, "key_S_blender", "blender_object", SZ, "S: scale", None, None)])
shot(1.6, card("Blender: scale", ["S, then the mouse: the head grows."]))
tap("key_Tab_blender", "blender_object", "KC_TAB", "Tab: edit mode")
shot(1.4, card("Tab in Blender", ["Object mode to edit mode."]))
# E, the key used next, close up: object mode's overlay, then edit mode's, then pressed:
# edit mode's everyday tool, E extrudes the selected face
EZK = {"keys": ["1,3"], "pad": 4.5}
key_run([(0.8, "key_E_blender", "blender_object", EZK, "Blender: object mode", None, None),
         (1.0, "key_E_blendedit", "blender_edit_mesh", EZK, "E: extrude", "hit", None),
         (0.5, "key_E_blendedit_down", "blender_edit_mesh", EZK, "E: extrude", "type", POSOF["KC_E"]),
         (0.5, "key_E_blendedit", "blender_edit_mesh", EZK, "E: extrude", None, None)])
shot((22 + 4) / FPS / BEAT, card("Blender: extrude", ["Three faces on top of the head, E, then the mouse: they rise."]))
section("App overlays: websites")
tap("key_AltTab_blendedit", "blender_edit_mesh", "KC_TAB", "Alt+Tab")
shot(3.2, card("Alt+Tab to the browser: Gmail", ["From Blender to Gmail; the switcher shows only these two."]))
esc_swap("key_Esc_blendedit", "blender_edit_mesh", "Esc: Blender", "key_Esc_gmail", "gmail", "Esc: Gmail")
# the left side, close around A, S and X
GL = {"keys": ["2,1", "2,2", "3,3"], "pad": 1.8}
flip("gmail", GL, "Gmail", plain=1.2, beats=1.4, before="blender_edit_mesh", before_cap="Blender")
# S stars the selected mail (Gmail's shortcut, the star on S under the overlay): pressed
# right in the overlay shot (its display inverted), then the mail getting its star
# (gmail_star, from the same take as the search click and Super+V, so the star stays)
STATES["gmail_sdown"] = {**STATES["gmail"], POSOF["KC_S"]: ~np.asarray(STATES["gmail"][POSOF["KC_S"]], bool)}
shot(0.4, {**board("gmail_sdown", zoom=GL, caption="Gmail"), "press": [POSOF["KC_S"]]}, "type", POSOF["KC_S"])
shot(0.3, board("gmail", zoom=GL, caption="Gmail"))
shot(26 / FPS / BEAT, card("Gmail: star", ["s stars the selected mail."]))
# On the KDE desktop: Super (Meta) held shows the OS hints, among them the clipboard
# popup on V (features/hints/os_hints.c); Meta+V opens KDE's clipboard history (Klipper)
# a believable use: the mouse into Gmail's search field and a click, then Super+V picks
# "Trip to Korea" from the clipboard history: one match, the guesthouse's mail; Reply
shot(34 / FPS / BEAT, card("Gmail: the search field", ["The mouse moves to the search field and clicks."]))
# the OS key first (the normal layer), then held: the hints show (V: the clipboard), then V
SVZ = {"keys": [POSOF["KC_V"]], "pad": 4.5}
SVC = "Super held: hints; V: clipboard"
key_run([(0.7, "key_Super_up", L1, SVZ, SVC, None, None),
         (0.9, "key_SuperV", "kde_hints", SVZ, SVC, "type", "4,1"),
         (0.5, "key_SuperV_down", "kde_hints", SVZ, SVC, "type", POSOF["KC_V"]),
         (0.5, "key_SuperV", "kde_hints", SVZ, SVC, None, None)])
shot(74 / FPS / BEAT, card("Super+V", ["Klipper's history: Trip to Korea, pasted into the search."]))
shot(26 / FPS / BEAT, card("Gmail: the guesthouse mail", ["One match; a click opens it."]))
shot(34 / FPS / BEAT, card("Gmail: Reply", ["Reply opens a box under the mail."]))
# the answer in Korean: the language key opens the language menu (America first, English
# selected), Asia, then Korea's flag; the board is Korean. The first two keys on the
# board (ㅇ, ㅏ), then the reply as the OS's Korean input method composes it (ibus-hangul)
tap("key_lang", L1, "KC_LANG", "The language key", pre=0.3)
MZL = {"keys": ["0,1", "0,6", "3,1", "3,6"], "pad": 1.1}
# the menu straight on Asia (no tab press shown), then the Korean flag pressed
key_run([(0.6, "key_menu_asia", "menu_asia", MZL, "Asia", None, None),
         (0.3, "key_menu_asia_down", "menu_asia", MZL, "한국어", "type", "2,3"),
         (0.2, "key_menu_asia", "menu_asia", MZL, "한국어", None, None)])
key_run([(0.3, "key_ko_d", "ko-KR", {"keys": ["2,3"], "pad": 3.0}, "한국어: ㅇ", None, None),
         (0.3, "key_ko_d_down", "ko-KR", {"keys": ["2,3"], "pad": 3.0}, "한국어: ㅇ", "type", POSOF["KC_D"])])
key_run([(0.25, "key_ko_k", "ko-KR", {"keys": ["7,3"], "pad": 3.0}, "한국어: ㅏ", None, None),
         (0.25, "key_ko_k_down", "ko-KR", {"keys": ["7,3"], "pad": 3.0}, "한국어: ㅏ", "type", POSOF["KC_K"])])
# the rest of 안녕하세요!, a click per key at its frame in korean_typing (2-set layout keys)
# (frames of the take, gmail_korea2_raw, from 157; the clip plays it at twice the speed)
for k_, f_ in (("S", 4.5), ("S", 14.5), ("U", 19.5), ("D", 25.5), ("G", 33.5), ("K", 39.5),
               ("T", 48.5), ("P", 53.5), ("D", 61.5), ("Y", 67.5), ("1", 76.5)):
    SOUNDS.append({"t": round(t_now[0] + f_ / 2.0 / FPS, 3), "sound": "type", "key": POSOF["KC_" + k_]})
shot(54 / FPS / BEAT, card("Typing Korean", ["안녕하세요! composed by the input method."]))
# then the other languages, one 3D close-up each, the halves in turn
# a sideways move towards the board's middle: left for the right half, right for the left half
for still_, code, cap, dx in (("key_lang_el", "el-GR", "Ελληνικά", -1), ("key_lang_ja", "ja-JP", "日本語", 1),
                              ("key_lang_hi", "hi-IN", "हिन्दी", -1), ("key_lang_th", "th-TH", "ภาษาไทย", 1),
                              ("key_lang_iu", "iu-CA", "ᐃᓄᒃᑎᑐᑦ", -1), ("key_lang_en", L1, "English (US)", 1)):
    shot(1.8, lambda t, still_=still_, code=code, cap=cap, dx=dx: {
        **board(code, caption=cap), "still": still_, "drift": dx, "u": t / (1.8 * BEAT)}, "hit")
TAB_CARD = card("Browser tab: Excalidraw", ["Click the Excalidraw tab."])
shot(0.66, TAB_CARD)                   # the mouse on its way; the click lands 0.33 s into the clip
shot(1.6, TAB_CARD, "key")
esc_swap("key_Esc_gmail", "gmail", "Esc: Gmail", "key_Esc_excalidraw", "excalidraw", "Esc: Excalidraw")
flip_fast("excalidraw", EZ, "Excalidraw", before="gmail", before_cap="Gmail")
section("Games: 0 A.D.")


GAME_GAIN = 0.6      # the 0 A.D. sounds (ambience, fight, voices) a little in the background


def sfx(path, dt=0.0, gain=1.0, **kw):
    """A sound file (render/audio/...) dt seconds after the current time."""
    if "audio/zeroad/" in path:
        gain *= GAME_GAIN
    SOUNDS.append({"t": round(t_now[0] + dt, 3), "sound": "file", "path": path, "gain": gain, **kw})


ZZ = {"keys": ["0,1", "0,2", "0,3", "0,4", "0,5", "0,6", "1,1", "1,2", "1,3", "1,4", "1,5", "2,1", "2,2", "2,3"], "pad": 1.2}
tap("key_AltTab_excalidraw", "excalidraw", "KC_TAB", "Alt+Tab")
# the switch lands in the battle (zeroad_open ends on the battle's first frame)
shot(34 / FPS / BEAT, card("Alt+Tab to 0 A.D.", ["From the browser to the game; the switcher shows only these two."]))
# the game's own sounds (audio/zeroad, CC BY-SA 3.0): daytime ambience from the switch on
sfx("audio/zeroad/day_temperate_gen_01.wav", dt=0.0, gain=0.45, dur=22.0, fade=0.8)
# the ESC mark changes with the switch, then the other keys
flip_fast("zeroad", ZZ, "0 A.D.", before="excalidraw", before_cap="Excalidraw")
# the fight with nothing selected: the battle cry, clashes and falls spread over the stereo field
_rng = np.random.default_rng(3)
sfx("audio/zeroad/civ_male_attack_10.wav", dt=0.05, gain=0.5, pan=-0.2)
_hits = ([f"sword_attack_0{i}" for i in range(1, 7)] + [f"swordhit_1{i}" for i in range(5)]
         + [f"spear_attack_0{i}" for i in range(1, 5)])
_t = 0.15
while _t < 2.4:
    sfx(f"audio/zeroad/{_rng.choice(_hits)}.wav", dt=_t, gain=float(_rng.uniform(0.18, 0.38)), pan=float(_rng.uniform(-0.7, 0.7)))
    _t += float(_rng.uniform(0.09, 0.22))
for _i, _dt in enumerate((0.8, 1.5)):
    sfx(f"audio/zeroad/male_death_0{_i + 1}.wav", dt=_dt, gain=0.28, pan=float(_rng.uniform(-0.6, 0.6)))
shot(3.5, card("0 A.D.: a battle", ["Camera moves over the fight; no units selected."]))
# 1 alone selects control group 1 (saved earlier with Ctrl+1); its key shows the group
tap("key_1_zeroad", "zeroad", "KC_1", "1: group 1", pre=0.8)
sfx("audio/zeroad/civ_male_Asyouwish_1.wav", dt=0.1, gain=0.9)
shot(2.5, card("0 A.D.: group 1", ["Group 1 selected; the fight goes on."]))
section("Text editor")
tap("key_AltTab_zeroad", "zeroad", "KC_TAB", "Alt+Tab")
shot(3.2, card("Alt+Tab from 0 A.D. to the text editor", ["From the game to a text editor; the switcher shows only these two."]))
# typing in the editor up to the accent: a click per letter at the frame it lands in the
# clip (editor_type: 30 fps, played at 1.6x, the letters at these frames)
TYPED = "coffee at the caf"
TYPED_AT = [1, 4, 7, 10, 13, 16, 19, 22, 24, 28, 31, 34, 36, 39, 43, 45, 48]
for c_, f_ in zip(TYPED, TYPED_AT):
    SOUNDS.append({"t": round(t_now[0] + f_ / FPS, 3), "sound": "type",
                   "key": POSOF["KC_SPC" if c_ == " " else "KC_" + c_.upper()]})
shot(4, card("Typing in the editor", ["“coffee at the caf”, typed in the text editor."]))
# Intl held: the E key shows é; E then types it
tap("key_IntlE", "intl_e", "KC_E", "Intl held, E: é", pre=0.8)
SOUNDS.append({"t": round(t_now[0] + 11 / FPS, 3), "sound": "type", "key": POSOF["KC_DOT"]})
shot(3, card("é lands in the text", ["The editor again: é appears at once."]))
section("Emoji search")
q = "rocket"
EMZ = (0.25, 0.40, 2.5)                 # close on the number row (the results) and the letters
shot(2, board(L1, zoom=EMZ, caption="Before"))
# an even typing pace, 1.5x slower so each letter can be read; a pause after "ro" to see the
# number row fill with other results, a short look after the last letter
GAPS = [0.11, 0.6, 0.12, 0.1, 0.11, 0.3]
for i in range(1, len(q) + 1):
    st, _ = search_state(q[:i])
    shot(GAPS[i - 1] * 1.5 / 0.5, board(st, zoom=EMZ, caption="Emoji search: " + q[:i]),
         "type", POSOF["KC_" + q[i - 1].upper()])
st, cps = search_state(q)
rocket = next(mp for mp, (r, n) in S.emj_roles.items() if r == "tab" and n == 0)
RZ = {"keys": [rocket], "pad": 8.0}
STATES[st + "_down"] = {**STATES[st], rocket: ~STATES[st][rocket]}     # pressed: its display inverted
STATUS[st + "_down"] = STATUS[st]
shot(0.7, lambda t: {**board(st, zoom=RZ, caption="Found the rocket"), "still": "key_rocket", "push": t})
shot(0.6, lambda t: {**board(st + "_down", zoom=RZ, caption="Found the rocket"), "still": "key_rocket_down", "push": 0.35 + t},
     "type", rocket)
shot(3, card("The rocket lands in a chat", ["A chat window: 🚀 in the input, then sent."]), "key")
section("Glyph scripts")
shot(6, {"kind": "gif"}, "hit")
section("MIDI")
# The MIDI keys take over from the Winter recording on its beat and go on in its pulse and
# key (audio/midi/winter_cont.json: notes and lengths in eighth slots, the strings' chords),
# each key inverted while its note sounds; the sound is that phrase, rendered by
# audio/midi/make_phrase_sf.py (violin, strings and cello from the FluidR3 GM soundfont).
# audio/midi/spring_a.json is the earlier choice (Spring's opening theme, in A major).
PHRASE = json.load(open(os.path.join(HERE, "audio", "midi", "winter_cont.json")))
SLOT = PHRASE["slot"]
PH_T = []                      # (start s, length s, midi note)
_a = 0.0
for m_, sl_ in PHRASE["notes"]:
    PH_T.append((_a, sl_ * SLOT, m_))
    _a += sl_ * SLOT
PH_LEN = _a
# the keys: 3D close-ups of the right half (PK_STILLS key_midi.png at rest,
# key_midi_<row>_<col>.png with that key pressed); the board view without them
MZ = {"keys": ["6,2", "6,6", "7,2", "7,6"], "pad": 1.7}


def midi_at(x):
    for a_, d_, m_ in PH_T:
        if a_ <= x < a_ + max(0.75 * d_, min(d_, 0.15)):
            return MIDI_KEY[m_]
    return None


PRE, _, OCT_KEY = OCTAVES.get(PHRASE.get("shift", 0), ("", None, None))   # the octave the player selected


def midi_frame(x, t, lab=None, pre=PRE):
    lab = midi_at(x) if lab is None else lab
    st_ = "midi" + ("_" + pre if pre else "")
    return {**board(st_ + ("_" + lab if lab else ""), zoom=MZ, caption="MIDI layer: Für Elise"),
            "still": "key_midi" + ("_" + pre if pre else "") + ("_" + lab.replace(",", "_") if lab else ""),
            "push": 0.3 * t}


if PRE:
    # first the player presses the octave key (OCT 5 or OCT 2): the legends move with it
    # one slow push-in over the rest, the octave press and the phrase (shot() hands t in
    # seconds: each shot of 0.3 / BEAT beats lasts 0.3 s, so the next one starts at +0.3)
    shot(0.3 / BEAT, lambda t: midi_frame(0, t, lab="", pre=""))
    shot(0.3 / BEAT, lambda t: midi_frame(0, 0.3 + t, lab=OCT_KEY), "type", OCT_KEY)
PUSH0 = 0.6 if PRE else 0.0
SOUNDS.append({"t": round(t_now[0], 3), "sound": "music", "path": "audio/midi/winter_cont.wav", "gain": 0.4,
               "dur": round(PH_LEN + 1.6, 3), "midi_phrase": True})
shot(PH_LEN / BEAT + 1.4 / BEAT, lambda t: midi_frame(t, PUSH0 + t))
section("AI reminder")
# a keystroke per character as the prompt appears in claude_prompt (about one a frame,
# frames 5-52, found by frame differences), then Enter
_PROMPT = "Remind me to get the cake out of the oven in an hour."
PROMPT_CUT = 24                        # claude_prompt starts this many frames in: 40% typed
for i_, ch_ in enumerate(_PROMPT):
    f_ = 5 + i_ * 47 / (len(_PROMPT) - 1) - PROMPT_CUT
    if f_ < 0 or i_ % 3 == 2:          # every third keystroke silent: fewer clicks at once
        continue
    tok_ = "KC_SPC" if ch_ == " " else "KC_DOT" if ch_ == "." else "KC_" + ch_.upper()
    SOUNDS.append({"t": round(t_now[0] + f_ / FPS, 3), "sound": "type", "key": POSOF.get(tok_)})
SOUNDS.append({"t": round(t_now[0] + (56 - PROMPT_CUT) / FPS, 3), "sound": "type", "key": POSOF.get("KC_ENTER")})
shot((90 - PROMPT_CUT) / FPS / BEAT, card("Claude Code in a terminal", ["> Remind me to get the cake out of the oven in an hour."]), "key")
shot(3.6, card("14:00 → 15:00", ["The taskbar clock turns 15:00."]))
CZ = {"keys": CAKE_KEYS, "pad": 1.35}
flip("cake", CZ, "Cake !done!", beats=1.6)
for _n in range(10):                      # the flames flicker every half beat; the inverted keys
    shot(0.5, board(f"cake_{_n % 2}{_n // 4 % 2}", zoom=CZ))   # swap every 2 beats (1 s)
section("End")
# the whole board idles (Eden, the screensaver), then a key press brings up the mark
# the idle screensaver itself (not the start-up animation), at night so the screens glow
shot(5, lambda t: {"kind": "eden", "state": eden_idle_state(int(20000 + t * 1000)), "ms": int(20000 + t * 1000),
                   "look": "night", "status_gain": 0.55})      # the status panels a little darker
# the PolyKybd mark alone, centred on the ESC display
# the last 0.3 s of it fade to black, and the name fades in from black over 0.3 s (the
# close-up 0.5 s longer, the name 0.5 s shorter: the video's length stays)
shot(5, lambda t: {**board("logo", rgb=0.0, zoom={"keys": ["0,0"], "pad": 10.0}), "still": "key_logo", "push": 0.5 * t,
                   "fade": min(1.0, (5 * BEAT - t) / 0.3)},
     "key", "0,0")   # a 3D close-up (keys_logo.sh), the mark in the middle of the frame
shot(5, lambda t: {"kind": "text", "lines": ["PolyKybd", "polykybd.org"], "fade": min(1.0, t / 0.3)})

# ---- the status panels ------------------------------------------------------------
# exported from the host's editor preview on current host + firmware (textures/promo/,
# README "The promo video"): layer 1 in each language, and the MIDI layer
def _status_png(name):
    from PIL import Image as _Im
    return np.asarray(_Im.open(os.path.join(HERE, "textures", "promo", name)).convert("L")) > 127


ST_L1 = (_status_png("status_left_l1_en-US.png"), _status_png("status_right_l1_en-US.png"))
for name in STATES:
    if name in STATUS or name.startswith("eden_") or name in ("dark", "question", "logo"):
        continue
    STATUS[name] = ST_L1
for code in ("el-GR", "fr-FR", "ja-JP", "de-DE", "ko-KR", "hi-IN", "iu-CA", "mi-NZ", "th-TH"):
    STATUS[code] = (_status_png(f"status_left_l1_{code}.png"), _status_png(f"status_right_l1_{code}.png"))
STATUS["@screens_layer8"] = (_status_png("status_left_l8.png"), _status_png("status_right_l8.png"))
# the idle screensaver's status panels: status_idle.c (status_idle_sim.py), in its own
# 150 ms frame steps; the end shot starts STATUS_IDLE_AT ms into the idle session, while
# "Poly Kybd" is being typed
import status_idle_sim as _sis  # noqa: E402
STATUS_IDLE_AT = 6500
for name in list(STATES):
    if name.startswith("eden_idle_"):
        _ms = int(name.rsplit("_", 1)[1]) - 20000 + STATUS_IDLE_AT
        STATUS[name] = _sis.frame(_ms // 150 * 150)
for name in STATES:
    if name == "midi" or name.startswith("midi_"):
        STATUS[name] = STATUS["@screens_layer8"]

# ---- write ----------------------------------------------------------------------
labels = sorted({mp for st in STATES.values() for mp in st})
arr = {}
for name, keys in STATES.items():
    a = np.zeros((len(labels), 40, 72), bool)
    for mp, b in keys.items():
        if mp in labels and b.shape == (40, 72):
            a[labels.index(mp)] = b
    arr[name] = np.packbits(a, axis=-1)
for name, (left, right) in STATUS.items():
    arr["status:" + name] = np.packbits(np.stack([left, right]), axis=-1)
np.savez_compressed(os.path.join(OUT, "states.npz"), **arr)
# on-screen text, advert style: the scene's own captions (kept above for the working
# view) replaced here; None hides one. Languages: the name in its own script · in English
# the layouts the firmware ships besides English (the language shots' last caption)
MORE_LAYOUTS = os.environ.get("PK_MORE_LAYOUTS", "200+")
SAY = {"P: Paintbrush": "Your tools, right on the keys",
       "Tab: edit mode": "Follows program modes",
       "Super held: hints; V: clipboard": "Also OS shortcuts…",
       "The language key": "Write to anyone",
       "Language menu: America": "No matter which language", "Asia": "No matter which language",
       "한국어": "한국어 · Korean", "한국어: ㅇ": "한국어 · Korean", "한국어: ㅏ": "한국어 · Korean",
       "Ελληνικά": "Ελληνικά · Greek", "日本語": "日本語 · Japanese", "हिन्दी": "हिन्दी · Hindi",
       "Te reo Māori": "Te reo Māori · Māori", "ภาษาไทย": "ภาษาไทย · Thai", "ᐃᓄᒃᑎᑐᑦ": "ᐃᓄᒃᑎᑐᑦ · Inuktitut", "English (US)": f"English and {MORE_LAYOUTS} more layouts",
       "1: group 1": "Full game control",
       "Intl held, E: é": "Need an é? Effortless.",
       "MIDI layer: Für Elise": "From typing to playing"}
for fr_ in PLAN:
    c_ = fr_.get("caption")
    if fr_.get("still") in ("key_S_gimp", "key_S_blender", "key_S_blender_down"):
        new_ = "Switch apps. The keys follow."         # on S: GIMP's overlay turns Blender's
    elif c_ == "Esc: Excalidraw":
        new_ = "Even per browser tab"
    elif c_ and c_.startswith("Emoji search"):
        new_ = "Get your emoji"
    elif str(fr_.get("state")).startswith("cake"):
        new_ = "Adjustable to your needs via MCP"
    elif fr_.get("kind") == "gif":
        new_ = "Fonts for fun"
    elif fr_.get("kind") == "eden" and fr_.get("head") == "End":
        new_ = None                                     # the idle board speaks for itself
    else:
        new_ = SAY.get(c_)
    fr_["caption"] = new_
# the language menu, the Korean keys and the emoji search: their view sits in the picture
# above the caption bar, not in the whole frame (promo_comp.py moves it up by half the bar)
for fr_ in PLAN:
    if (str(fr_.get("still") or "").startswith(("key_menu", "key_ko_"))
            or fr_.get("head") == "Emoji search" and fr_.get("kind") == "board"):
        fr_["lift"] = 1
json.dump({"labels": labels, "fps": FPS, "frames": PLAN,
           "kle": {k: v for k, v in KLE.items()}}, open(os.path.join(OUT, "plan.json"), "w"))
# the background music: run audio/music/make_bed.py on this sounds.json after prep, so
# its cues (the 0 A.D. fight, Für Elise) follow the plan
SOUNDS.append({"t": 0.0, "sound": "music", "path": "audio/music/bed.wav", "gain": 0.45})
json.dump(SOUNDS, open(os.path.join(OUT, "sounds.json"), "w"))
print(f"{len(PLAN)} frames ({len(PLAN) / FPS:.1f} s), {len(STATES)} screen states")
