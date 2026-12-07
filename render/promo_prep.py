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


def state(name, keys):
    STATES[name] = {mp: (np.asarray(a) > 0.5) for mp, a in keys.items() if a is not None}
    return name


L1 = state("L1", S.layer("_L1").keys)
for a in ("gimp", "blender_object", "blender_edit_mesh", "gmail", "figma_web", "zeroad"):
    state(a, S.app(a).keys)
state("zeroad_ctrl", S.app("zeroad", "ctrl").keys)
for code in ("el-GR", "fr-FR", "ja-JP", "de-DE"):
    state(code, ts.Screens(code).layer("_L1").keys)
state("intl_e", S.intl("e", picker=True).keys)

# emoji search: the reference search the firmware mirrors, English dictionary
DICT = edict.Dict(edict.build("en"))
EMJ = S.emoji_menu(0).keys


def search_state(query):
    keys = dict(EMJ)
    cps = DICT.search(query)[0] if query else []
    for mp, (role, n) in S.emj_roles.items():
        if role == "tab":
            cp = cps[n] if n < len(cps) else None
            a = S.kle._oled_buffer(ts.KeyContent(glyph=chr(cp) if cp else None, blank=cp is None))
            keys[mp] = ts._arr(a) if a is not None else np.zeros((40, 72), np.float32)
        elif role == "slot":
            keys[mp] = S.letter_key(mp)
    return state("search_" + query, keys), cps


# the reminder, all on the left half: PICK on Q W E R, UP on S D, KIDS! on Z X C V B
from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
_BIG = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)


def big_letters(text, mps):
    keys = {}
    for mp, ch in zip(mps, text):
        img = _I.new("L", (72, 40), 0)
        d = _D.Draw(img)
        tb = d.textbbox((0, 0), ch, font=_BIG)
        d.text(((72 - (tb[2] - tb[0])) / 2 - tb[0], (40 - (tb[3] - tb[1])) / 2 - tb[1]), ch, font=_BIG, fill=255)
        keys[mp] = np.asarray(img) > 110
    return keys


ROW1_L = [POSOF[t] for t in ("KC_Q", "KC_W", "KC_E", "KC_R")]
ROW1_R = [POSOF[t] for t in ("KC_S", "KC_D")]
ROW2_L = [POSOF[t] for t in ("KC_Z", "KC_X", "KC_C", "KC_V", "KC_B")]
msg = dict(STATES[L1])
for mp in ROW1_L + ROW1_R + ROW2_L:
    msg.pop(mp, None)
msg.update(big_letters("PICKUPKIDS!", ROW1_L + ROW1_R + ROW2_L))
STATES["kids"] = msg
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
hints = dict(STATES[L1])
_cur = []
for m in _re.finditer(r"case (KC_\w+)|(ICON_HINT_\w+)", _seg):
    if m.group(1):
        _cur.append(m.group(1))
        continue
    for kc in _cur:
        mp = POSOF.get(kc)
        if mp is None or m.group(2) not in _named:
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
STATES["win_hints"] = hints

q_mark = S.spelled(["?"], ["0,0"])
STATES["question"] = {"0,0": q_mark["0,0"] > 0.5}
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
        PLAN.append(d)
    t_now[0] += n / FPS


def board(st, rgb=0.5, zoom=None, ring=None, caption=None):
    return {"kind": "board", "state": st, "rgb": rgb, "zoom": zoom, "ring": ring, "caption": caption}


CLIP_IDS = {'Alt+Tab to GIMP': 'gimp_switch', 'Blender': 'blender_click', 'Tab in Blender': 'blender_tab', 'Browser tab: Gmail': 'gmail_tab', 'Browser tab: Figma': 'figma_tab', '0 A.D.': 'zeroad_open', '0 A.D.: select units, press 1': 'zeroad_group', '0 A.D.: a battle': 'zeroad_battle', 'Win+V': 'win_v', 'é lands in the text': 'intl_e', 'The rocket lands in a chat': 'chat_rocket', 'A piano roll': 'piano_roll', 'Claude Code in a terminal': 'claude_prompt', '14:00 → 15:00': 'clock_jump'}


def card(title, lines):
    """A desktop clip to record: render/promo_clips/<clip>.mp4 replaces the card."""
    return {"kind": "card", "title": title, "lines": lines, "clip": CLIP_IDS[title]}


# intro
shot(5, lambda t: {"kind": "eden", "state": eden_state(int(t * 1000)), "ms": int(t * 1000)}, "hit")
shot(3, lambda t: {"kind": "eden", "state": eden_state(2500 + int(t * 1000)), "ms": 2500 + int(t * 1000)})
shot(2, {"kind": "text", "lines": ["Every key is a screen."]}, "hit")
# it follows your app
shot(2, card("Alt+Tab to GIMP", ["The GIMP window comes to the front."]), "key")
shot(2, board("gimp", zoom=(0.26, 0.47, 2.1), caption="GIMP"), "hit")
shot(1, card("Blender", ["Click into Blender."]), "key")
shot(1, board("blender_object", zoom=(0.74, 0.47, 2.1), caption="Blender"), "hit")
shot(1, card("Tab in Blender", ["Object mode to edit mode."]), "key")
shot(1, board("blender_edit_mesh", zoom=(0.74, 0.47, 2.1), caption="Blender: edit mode"), "hit")
shot(1, card("Browser tab: Gmail", ["Click the Gmail tab."]), "key")
shot(1, board("gmail", zoom=(0.26, 0.47, 2.1), caption="Gmail"), "hit")
shot(1, card("Browser tab: Figma", ["Click the Figma tab."]), "key")
shot(1, board("figma_web", zoom=(0.74, 0.47, 2.1), caption="Figma"), "hit")
# 0 A.D.
shot(1, card("0 A.D.", ["The game opens on a battle map."]), "key")
shot(2, board("zeroad", caption="0 A.D."), "hit")
shot(1, card("0 A.D.: select units, press 1", ["Group 1 is selected."]), "key")
shot(2, board("zeroad_ctrl", zoom=(0.24, 0.40, 2.6), caption="Ctrl held: save groups"), "hit")
shot(4, card("0 A.D.: a battle", ["Camera moves over the fight."]))
# shortcut hints (keyboard shot not built yet)
shot(4, board("win_hints", zoom=(0.26, 0.47, 2.1), caption="Win held: shortcut hints"), "key")
shot(2, card("Win+V", ["Clipboard history opens."]), "key")
# languages
for code, cap in (("el-GR", "Ελληνικά"), ("fr-FR", "Français"), ("ja-JP", "日本語"), ("de-DE", "Deutsch")):
    shot(1, board(code, zoom=(0.26, 0.47, 2.1) if code in ("el-GR", "ja-JP") else (0.74, 0.47, 2.1), caption=cap), "hit")
shot(2, board("intl_e", zoom=(0.26, 0.42, 2.4), caption="Intl held: é è ê ë"), "hit")
shot(2, card("é lands in the text", ["A text editor; the accented letter appears."]), "key")
# emoji search: each letter sounds from its own key
q = "rokcet"
for i in range(1, len(q) + 1):
    st, _ = search_state(q[:i])
    shot(0.5, board(st, zoom=(0.26, 0.42, 2.2), caption="Emoji search: " + q[:i]), "type", POSOF["KC_" + q[i - 1].upper()])
st, cps = search_state(q)
rocket = next(mp for mp, (r, n) in S.emj_roles.items() if r == "tab" and n == 0)
shot(1, board(st, zoom={"keys": [rocket], "pad": 8.0}, caption="Found the rocket, typo and all"), "type", rocket)
shot(2, card("The rocket lands in a chat", ["Any chat window."]), "key")
# glyph scripts, MIDI, idle
shot(6, {"kind": "gif"}, "hit")
shot(2, card("A piano roll", ["Notes appear as the keys play."]))
shot(2, {"kind": "atlas", "atlas": "screens_layer8", "rgb": 0.5, "caption": "MIDI layer"}, "hit")
shot(8, lambda t: {"kind": "idle", "t": t})
# MCP
shot(4, card("Claude Code in a terminal", ["> Remind me to pick up the kids in an hour"]), "key")
shot(2, board(L1, ring={"0,1": [1.0, 0.55, 0.1]}, zoom=(0.18, 0.38, 2.6), caption="Agent key 1: working"))
shot(2, board(L1, ring={"0,1": [0.2, 1.0, 0.3]}, zoom=(0.18, 0.38, 2.6), caption="Agent key 1: done"), "hit")
shot(3, card("14:00 → 15:00", ["Clock jumps (edit)."]))
shot(5, board("kids", zoom={"keys": ROW1_L + ROW1_R + ROW2_L, "pad": 1.6}, caption="PICK UP KIDS!"), "hit")
shot(2, board(L1))
# climax montage
for m in ("gimp", "zeroad", "el-GR", "search_rokcet", "gmail", "ja-JP", "intl_e", "kids", "figma_web",
          "zeroad_ctrl", "fr-FR", "blender_edit_mesh", eden_state(1200), L1, "gimp", "kids"):
    shot(0.5, board(m), "hit")
shot(2, board("dark", rgb=0.0))
shot(2, board("question", rgb=0.0, zoom={"keys": ["0,0"], "pad": 10.0}), "key", "0,0")
shot(6, {"kind": "text", "lines": ["PolyKybd", "polykybd.org"]})

# ---- write ----------------------------------------------------------------------
labels = sorted({mp for st in STATES.values() for mp in st})
arr = {}
for name, keys in STATES.items():
    a = np.zeros((len(labels), 40, 72), bool)
    for mp, b in keys.items():
        if mp in labels and b.shape == (40, 72):
            a[labels.index(mp)] = b
    arr[name] = np.packbits(a, axis=-1)
np.savez_compressed(os.path.join(OUT, "states.npz"), **arr)
json.dump({"labels": labels, "fps": FPS, "frames": PLAN,
           "kle": {k: v for k, v in KLE.items()}}, open(os.path.join(OUT, "plan.json"), "w"))
json.dump(SOUNDS, open(os.path.join(OUT, "sounds.json"), "w"))
print(f"{len(PLAN)} frames ({len(PLAN) / FPS:.1f} s), {len(STATES)} screen states")
