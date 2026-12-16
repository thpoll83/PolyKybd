"""The promo video, step 2 (Blender 4.1's Python): light promo_prep.py's screens.

    <blender>/4.1/python/bin/python3.11 render/promo_comp.py <prep dir> <layer dir> <out.mp4>

PK_MAPS: a folder with sharper uv / id maps (the lighting layers are scaled up to them).
PK_CLIPS (default render/promo_clips): <clip>.mp4 files that replace the desktop cards,
named by the clip ids in promo_prep.py (README, "The promo video"). PK_GLYPH_GIF and
PK_IDLE: the glyph-script animation and the idle loop (defaults: polykybd-docs' GIF and
the docs' idle loop, when that checkout sits beside this one).

The keyboard shots are eden_view.py's night top view: base + ambient + the backlight
(w, c1, s1: QMK's rainbow, as eden_video.py) + every keycap screen looked up through
the uv / id maps. Desktop shots stay cards until the clips are recorded. Sound: a
quiet beat, a low hit on every flip, a click for a desktop action, and in the emoji
scene each typed key's switch sound placed and pitched by where the key sits.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np
import OpenImageIO as oiio
import PyOpenColorIO as ocio
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageSequence

PREP, LAYERS, OUT = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
RENDER = os.path.dirname(os.path.abspath(__file__))
DOCS_IMG = os.path.join(RENDER, "..", "..", "polykybd-docs", "public", "img")
W, H = 1920, 1080
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SCREEN, BLOOM = 7.0, 0.25
LIT_TINT = np.array([0.70, 0.84, 1.0], np.float32)
AMBIENT = float(os.environ.get("PK_AMBIENT", 0.07))
HUD = os.environ.get("PK_HUD", "1") == "1"   # the section headline and a seconds counter on every frame

plan = json.load(open(os.path.join(PREP, "plan.json")))
FPS, LABELS, FRAMES, KLE = plan["fps"], plan["labels"], plan["frames"], plan["kle"]
STATES = np.load(os.path.join(PREP, "states.npz"))
SOUNDS = json.load(open(os.path.join(PREP, "sounds.json")))
CACHE = {}


def screens(name):
    if name not in CACHE:
        CACHE[name] = np.unpackbits(STATES[name], axis=-1)[..., :72].astype(np.float32)
    return CACHE[name]


def exr(p):
    return np.asarray(oiio.ImageBuf(os.path.join(LAYERS, p + ".exr")).get_pixels(oiio.FLOAT))[..., :3]


MAPS = os.environ.get("PK_MAPS", LAYERS)          # sharper screen maps, rendered separately
uv = np.asarray(oiio.ImageBuf(os.path.join(MAPS, "uv.exr")).get_pixels(oiio.FLOAT))[..., :3]
idm = np.asarray(oiio.ImageBuf(os.path.join(MAPS, "id.exr")).get_pixels(oiio.FLOAT))[..., :3]
# PK_NIGHT_SS: map pixels per night-view pixel along each side (2: the maps are sampled 2x2
# per pixel; 1: lighting layers rendered at the maps' own size, layers.sh LRW=2560)
NSS = int(os.environ.get("PK_NIGHT_SS", "2"))
LH, LW = uv.shape[0] // NSS, uv.shape[1] // NSS


def up(a):
    """A lighting layer, smooth, scaled up to the maps' size."""
    if a.shape[:2] == (LH, LW):
        return a
    return np.stack([np.asarray(Image.fromarray(a[..., c]).resize((LW, LH), Image.BILINEAR)) for c in range(3)], -1)


base = up(exr("base") + exr("ambient") * AMBIENT)
w, c1, s1 = up(exr("w")), up(exr("c1")), up(exr("s1"))
cos_l, sin_l = 2 * c1 - w, 2 * s1 - w
sys.path.insert(0, RENDER)
import keymatch                                    # noqa: E402  (json, math and numpy only)
# the cell numbers the map passes drew: the exported atlas plus a cell for each KLE key it
# left out (6,1 was blank then), sorted, as closeup_view.py and eden_view.py number them
KLE_PATH = os.environ.get("PK_KLE", os.path.join(RENDER, "..", "..", "PolyKybdHost", "polyhost", "res",
                                                 "polykybd-split72.json"))
cells = sorted(keymatch.code_atlas(json.load(open(os.path.join(RENDER, "textures", "screens_layer0.json"),
                                                  encoding="utf-8")), KLE_PATH))
seen = idm[..., 2] > 0.05
raw_cell = np.floor(idm[..., 0] / np.maximum(idm[..., 2], 1e-6) * 128).astype(int)
cell = np.clip(raw_cell, 0, len(cells) - 1)
px = np.clip(np.floor(uv[..., 0] / np.maximum(uv[..., 2], 1e-6) * 72), 0, 71).astype(int)
py = np.clip(np.floor(uv[..., 1] / np.maximum(uv[..., 2], 1e-6) * 40), 0, 39).astype(int)
trans = np.where(seen, uv[..., 2], 0.0).astype(np.float32)
MASKS = {}
for ci, lab in enumerate(cells):
    m = seen & (cell == ci)
    if m.any() and lab in LABELS:
        MASKS[lab] = (m, LABELS.index(lab))
# the status panels: id cells 126 (left) and 127 (right), uv over their 128x64 pixels
# with the top row at v = 0 (eden_view.py)
SMASK = {}
for k, side in ((126, 0), (127, 1)):
    m = seen & (raw_cell == k)
    if m.any():
        SMASK[side] = m
spx = np.clip(np.floor(uv[..., 0] / np.maximum(uv[..., 2], 1e-6) * 128), 0, 127).astype(int)
spy = np.clip(np.floor(uv[..., 1] / np.maximum(uv[..., 2], 1e-6) * 64), 0, 63).astype(int)
print(f"layers {LW}x{LH}, {len(MASKS)} screens and {len(SMASK)} status panels in view")

# PK_DAY: a folder with a daylight view of the board (closeup_view.py PK_SIDE=both): off.png
# (the screens dark, as the camera shows it) and its uv.exr / id.exr maps. Every board frame
# but the MIDI atlas is then drawn on it: the lit screen pixels added in display space, in
# the colour PK_DAY_RGB (fitted from a lit pass, render/README.md).
DAY = os.environ.get("PK_DAY")
DAY_RGB = np.array([float(v) for v in os.environ.get("PK_DAY_RGB", "0.25,0.62,1.0").split(",")], np.float32)


def centroids(masks, lw, lh, ss=2):
    out = {}
    for lab, (m, _) in masks.items():
        yy, xx = np.nonzero(m)
        out[lab] = (xx.mean() / ss / lw, yy.mean() / ss / lh)
    return out


DAY_NAMES = ("DS", "DLH", "DLW", "D_OFF", "d_seen", "d_raw", "d_cell", "d_px", "d_py", "d_spx", "d_spy", "d_trans",
             "D_MASKS", "D_SMASK", "D_CEN", "D_GLOW", "d_rast", "D_FULLW", "D_UV", "D_GRID")
# the OLEDs' pixel grid in a sharp tile (PK_DAY_TILES): each pixel lit over RASTER_FILL of
# its pitch with a soft 5% edge, as screens.py PK_RASTER draws it in the close-ups; scaled by
# 1 / (fill - 0.05)^2 so a display keeps its mean brightness and a tile matches the main view
RASTER_FILL = float(os.environ.get("PK_DAY_RASTER", "0.86"))


def raster(f, n, w):
    """The grid's light at display coordinate f (0..1) across n pixels, averaged over a
    footprint w display pixels wide (box-filtered, so a grid finer than the output pixels
    fades to its mean instead of beating against them as moire); mean 1."""
    fe = RASTER_FILL - 0.05                    # the lit width, the soft edge's midpoint
    w = np.clip(w, 1e-3, None)

    def integ(x):
        return np.floor(x) * fe + np.clip(x - np.floor(x) - (0.5 - fe / 2), 0, fe)
    x = f * n
    return ((integ(x + w / 2) - integ(x - w / 2)) / (w * fe)).astype(np.float32)


def grid_for(scale):
    """This view's OLED grid for an output pixel `scale` map pixels wide (cached per view)."""
    key = round(scale, 3)
    if key not in D_GRID:
        D_GRID.clear()
        u, v = D_UV
        gu = np.abs(np.gradient(u, axis=1)) + np.abs(np.gradient(u, axis=0))
        gv = np.abs(np.gradient(v, axis=1)) + np.abs(np.gradient(v, axis=0))
        st = d_raw >= 126
        g = raster(u, 72, gu * 72 * scale) * raster(v, 40, gv * 40 * scale)
        g[st] = (raster(u, 128, gu * 128 * scale) * raster(v, 64, gv * 64 * scale))[st]
        D_GRID[key] = g
    return D_GRID[key]


def load_day(path, ds=None, grid=False, fullw=None):
    """A day view's passes (off.png, uv.exr, id.exr) into the module's D_* names; returns
    them as a dict, so another view (PK_DAY_PRESS, a tile) can be swapped in for a frame.
    ds: map pixels per view pixel (default PK_DAY_SS); grid: draw the OLED pixel grid;
    fullw: the width of the whole frame at this view's scale (a tile's render width)."""
    global DS, DLH, DLW, D_OFF, d_seen, d_raw, d_cell, d_px, d_py, d_spx, d_spy, d_trans, D_MASKS, D_SMASK, D_CEN
    global D_GLOW, d_rast, D_FULLW, D_UV, D_GRID
    ds = ds or DS_ENV
    _uv = np.asarray(oiio.ImageBuf(os.path.join(path, "uv.exr")).get_pixels(oiio.FLOAT))[..., :3]
    _id = np.asarray(oiio.ImageBuf(os.path.join(path, "id.exr")).get_pixels(oiio.FLOAT))[..., :3]
    _off = Image.open(os.path.join(path, "off.png")).convert("RGB")
    # maps larger than this view needs (sun_hi_S: 10240 px maps under a 5120 px image):
    # every other map pixel, so the view's per-key masks stay the size of the main view's
    # (full-size masks of 72 keys at 10240 px take about 4 GB)
    _k = _uv.shape[1] // (_off.width * ds)
    if _k > 1:
        _uv, _id = _uv[::_k, ::_k], _id[::_k, ::_k]
    DS = ds
    _uv = _uv[:_uv.shape[0] // ds * ds, :_uv.shape[1] // ds * ds]
    _id = _id[:_uv.shape[0], :_uv.shape[1]]
    DLH, DLW = _uv.shape[0] // DS, _uv.shape[1] // DS
    D_OFF = np.asarray(_off.resize((DLW, DLH), Image.LANCZOS), np.float32) / 255
    d_seen = _id[..., 2] > 0.05
    d_raw = np.floor(_id[..., 0] / np.maximum(_id[..., 2], 1e-6) * 128).astype(int)
    d_cell = np.clip(d_raw, 0, len(cells) - 1)
    _u = _uv[..., 0] / np.maximum(_uv[..., 2], 1e-6)
    _v = _uv[..., 1] / np.maximum(_uv[..., 2], 1e-6)
    d_px = np.clip(np.floor(_u * 72), 0, 71).astype(np.int16)
    d_py = np.clip(np.floor(_v * 40), 0, 39).astype(np.int16)
    d_spx = np.clip(np.floor(_u * 128), 0, 127).astype(np.int16)
    d_spy = np.clip(np.floor(_v * 64), 0, 63).astype(np.int16)
    d_trans = np.where(d_seen, _uv[..., 2], 0.0).astype(np.float32)
    D_MASKS = {}
    for ci, lab in enumerate(cells):
        m = d_seen & (d_cell == ci)
        if m.any() and lab in LABELS:
            D_MASKS[lab] = (m, LABELS.index(lab))
    D_SMASK = {side: d_seen & (d_raw == k) for k, side in ((126, 0), (127, 1)) if (d_seen & (d_raw == k)).any()}
    D_CEN = centroids(D_MASKS, DLW, DLH, DS)
    D_GLOW = {}
    D_FULLW = fullw or DLW
    d_rast, D_GRID = None, {}
    # the keys' 72x40 grid, the status panels' 128x64: drawn per frame (grid_for) at the
    # output pixel's footprint, so it needs the display coordinates kept
    D_UV = (_u.astype(np.float32), _v.astype(np.float32)) if grid else None
    del _u, _v
    return {k: globals()[k] for k in DAY_NAMES}


# PK_DAY_SS: map pixels per view pixel along each side (2: the maps are sampled 2x2 per
# pixel; 1: the view at the maps' own size, for a sharper view in the close overlay shots,
# with an off.png rendered at that size)
DS_ENV = DS = int(os.environ.get("PK_DAY_SS", "2"))
# PK_DAY_PRESS="2,2=<folder>": the same day view rendered with that key held down
# (scripts/sun_hi_S.sh); a frame whose "press" lists the key is drawn on it
DAY_PRESS = dict(kv.split("=", 1) for kv in os.environ.get("PK_DAY_PRESS", "").split(";") if "=" in kv)
DAY_VIEWS = {}
if DAY:
    N_CEN = centroids(MASKS, LW, LH, NSS)
    for _lab, _dir in DAY_PRESS.items():
        DAY_VIEWS[_lab] = load_day(_dir)
    DAY_VIEWS[None] = load_day(DAY)
    print(f"day view {DLW}x{DLH}, {len(D_MASKS)} screens and {len(D_SMASK)} status panels")
# PK_DAY_TILES="<dir>;<dir>...": sharp tiles of the day view (scripts/day_tiles.sh), each a
# box of it rendered larger: off.png, uv.exr and id.exr (the maps 2x2 per pixel), box.txt
# ("x0,y0,x1,y1 <full width>", fractions of the main view) and press.txt (the key held down
# in it, if any). A day frame whose view lies inside a tile is drawn on that tile, with the
# OLED pixel grid; one tile is held in memory at a time.
TILES = []
for _dir in [d for d in os.environ.get("PK_DAY_TILES", "").split(";") if d]:
    _b, _wf = open(os.path.join(_dir, "box.txt")).read().split()
    _p = os.path.join(_dir, "press.txt")
    TILES.append({"dir": _dir, "box": [float(v) for v in _b.split(",")], "fullw": int(_wf),
                  "press": open(_p).read().strip() if os.path.exists(_p) else None})
TILE_CUR = {"dir": None, "view": None}


def tile_for(b, press):
    """The smallest tile holding the box b (fractions of the main view) with this key down."""
    fits = [t for t in TILES if t["press"] == press and t["box"][0] <= b[0] + 1e-4 and t["box"][1] <= b[1] + 1e-4
            and t["box"][2] >= b[2] - 1e-4 and t["box"][3] >= b[3] - 1e-4]
    return min(fits, key=lambda t: (t["box"][2] - t["box"][0]) * (t["box"][3] - t["box"][1])) if fits else None


def day_shot(st, stat, ring, dz, lift, press):
    """A day frame: the main view (or the held key's view) framed by dz, or a sharp tile."""
    b = crop_box(DLW, DLH, dz, True, lift)
    fb = (0.0, 0.0, 1.0, 1.0) if b is None else (b[0] / DLW, b[1] / DLH, b[2] / DLW, b[3] / DLH)
    t = None
    for k_ in (press or []) + [None]:
        t = tile_for(fb, k_)
        if t:
            break
    if t and (t["press"] is None) == (not press):
        main = {k: globals()[k] for k in DAY_NAMES}
        if TILE_CUR["dir"] != t["dir"]:
            TILE_CUR["dir"], TILE_CUR["view"] = None, None     # free the old one first
            TILE_CUR["view"] = load_day(t["dir"], ds=2, grid=True, fullw=t["fullw"])
            TILE_CUR["dir"] = t["dir"]
            print(f"tile {os.path.basename(t['dir'])}: {DLW}x{DLH}", flush=True)
        globals().update(TILE_CUR["view"])
        tx0, ty0, tx1, ty1 = t["box"]
        box = ((fb[0] - tx0) / (tx1 - tx0) * DLW, (fb[1] - ty0) / (ty1 - ty0) * DLH,
               (fb[2] - tx0) / (tx1 - tx0) * DLW, (fb[3] - ty0) / (ty1 - ty0) * DLH)
        globals()["d_rast"] = grid_for((box[2] - box[0]) / W * DS)   # map pixels per output pixel
        img = day_board(st, stat, ring)
        TILE_CUR["view"]["D_GRID"] = D_GRID
        globals().update(main)
        return img.resize((W, H), Image.LANCZOS, box=box)
    held = [k_ for k_ in press or [] if k_ in DAY_VIEWS]
    if held:                               # the view rendered with that key down
        globals().update(DAY_VIEWS[held[0]])
    db = day_board(st, stat, ring)
    if held:
        globals().update(DAY_VIEWS[None])
    elif press:                            # no such render: the 2D stand-in
        db = day_press(db, press)
    return fit(db, dz, day=True, lift=lift)


def day_glow(ring):
    """The keys' own RGB light seen around their caps: a soft halo per key, {label: rgb};
    "*" lights every key (the MCP server's set_lighting is keyboard-wide)."""
    out = np.zeros((DLH, DLW, 3), np.float32)
    for lab, col in ring.items():
        labs = list(D_MASKS) if lab == "*" else [lab]
        key = "*" if lab == "*" else lab
        if key not in D_GLOW:
            m = np.zeros(d_seen.shape, np.float32)
            for l_ in labs:
                if l_ in D_MASKS:
                    m[D_MASKS[l_][0]] = 1
            m = m.reshape(DLH, DS, DLW, DS).mean((1, 3))
            D_GLOW[key] = np.clip(blur(m, max(2, D_FULLW // 110)) * 2.2, 0, 1)
        out += D_GLOW[key][..., None] * np.array(col, np.float32)
    return np.clip(out, 0, 1)


def day_press(img, labs):
    """Keys pressed in the day view: each cap (its screen's box, widened to the cap's rim)
    moves down a little and darkens, as a cap does when it travels."""
    a = np.asarray(img).astype(np.float32)
    for lab in labs:
        if lab not in D_MASKS:
            continue
        ys, xs = np.nonzero(D_MASKS[lab][0])
        y0, y1, x0, x1 = ys.min() / DS, ys.max() / DS, xs.min() / DS, xs.max() / DS
        w, h = x1 - x0, y1 - y0
        X0, X1 = int(x0 - 0.22 * w), int(x1 + 0.22 * w)
        Y0, Y1 = int(y0 - 0.30 * h), int(y1 + 0.45 * h)
        dy = max(2, int(round(0.10 * h)))
        cap = a[Y0:Y1, X0:X1].copy()
        yy, xx = np.mgrid[Y0:Y1, X0:X1]
        # a soft-edged cap mask, so the moved block has no hard seam
        ex = np.minimum((xx - X0) / (0.12 * w), (X1 - xx) / (0.12 * w))
        ey = np.minimum((yy - Y0) / (0.12 * h), (Y1 - yy) / (0.12 * h))
        m = np.clip(np.minimum(ex, ey), 0, 1)[..., None]
        moved = np.empty_like(cap)
        moved[dy:] = cap[:-dy]
        moved[:dy] = cap[:1]
        a[Y0:Y1, X0:X1] = cap * (1 - m) + moved * 0.8 * m
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def day_board(scr_stack, status=None, ring=None):
    lit = np.zeros(d_seen.shape, np.float32)
    for lab, (m, li) in D_MASKS.items():
        lit[m] = scr_stack[li][d_py[m], d_px[m]]
    if status is not None:
        for side, m in D_SMASK.items():
            lit[m] = status[side][d_spy[m], d_spx[m]]
    if d_rast is not None:
        lit *= d_rast
    scr = (lit * d_trans).reshape(DLH, DS, DLW, DS).mean((1, 3))
    scr = scr + 0.12 * blur(scr, max(1, D_FULLW // 400))
    out = 1 - (1 - D_OFF) * (1 - np.clip(scr[..., None] * DAY_RGB, 0, 1))   # screen blend: light on dark glass
    if ring:
        out = 1 - (1 - out) * (1 - day_glow(ring))
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


def day_zoom(zoom):
    """A night framing (cx, cy, z) moved onto the day view: through the keys it shows."""
    if not zoom or isinstance(zoom, dict):
        return zoom
    cx, cy, z = zoom
    hw, hh = 0.5 / z, 0.5 / z * (H / W) * (LW / LH)
    keys = [l for l, (x, y) in N_CEN.items() if abs(x - cx) < hw and abs(y - cy) < hh and l in D_CEN]
    if len(keys) < 2:
        return zoom
    nx = [N_CEN[l][0] for l in keys]
    dx = [D_CEN[l][0] for l in keys]
    dy = [D_CEN[l][1] for l in keys]
    ny = [N_CEN[l][1] for l in keys]
    if max(nx) - min(nx) > 0.02:                  # day span per night span, both in frame fractions
        r = (max(dx) - min(dx)) / (max(nx) - min(nx))
    else:
        r = (max(dy) - min(dy)) / max(max(ny) - min(ny), 1e-6)
    ox, oy = cx - (max(nx) + min(nx)) / 2, cy - (max(ny) + min(ny)) / 2
    return ((max(dx) + min(dx)) / 2 + ox * r, (max(dy) + min(dy)) / 2 + oy * r, max(1.0, z / r))


def status_of(name):
    key = "status:" + str(name)
    if key not in STATES.files:
        return None
    if key not in CACHE:
        CACHE[key] = np.unpackbits(STATES[key], axis=-1)[..., :128].astype(np.float32)
    return CACHE[key]

# the rainbow, as eden_video.py
HUE_SPAN, HUE_PER_MS, INTRO_MS = 224 / 256, (40 // 4 + 1) / 256 / 256, 5000
THETA = np.linspace(0, 2 * math.pi * HUE_SPAN, 400)
BASIS = np.stack([np.ones_like(THETA), np.cos(THETA), np.sin(THETA)], 1)


def hsv(h):
    h6 = (h % 1.0) * 6
    i = np.floor(h6).astype(int) % 6
    f = h6 - np.floor(h6)
    one, zero = np.ones_like(f), np.zeros_like(f)
    tab = [(one, f, zero), (1 - f, one, zero), (zero, one, f), (zero, 1 - f, one), (f, zero, one), (one, zero, 1 - f)]
    out = np.zeros((len(h), 3))
    for k, (r, g, b) in enumerate(tab):
        out[i == k] = np.stack([r[i == k], g[i == k], b[i == k]], 1)
    return out


def coeff(el):
    return np.linalg.lstsq(BASIS, hsv(THETA / (2 * math.pi) - HUE_PER_MS * el), rcond=None)[0]


def rainbow_level(el):
    a, b = INTRO_MS * 180 // 256, INTRO_MS * 240 // 256
    return 1.0 if el <= a else 0.0 if el >= b else 1.0 - (el - a) / (b - a)


def blur(a, r):
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0)] * a.ndim
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
            a = (np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
                 - np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)) / (2 * r + 1)
    return a


cfg = ocio.Config.CreateFromFile(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.realpath(sys.executable)))), "datafiles", "colormanagement", "config.ocio"))
grp = ocio.GroupTransform()
grp.appendTransform(ocio.LookTransform(src="Linear Rec.709", dst="Linear Rec.709", looks="AgX - High Contrast"))
grp.appendTransform(ocio.DisplayViewTransform(src="Linear Rec.709", display="sRGB", view="AgX"))
CPU = cfg.getProcessor(grp).getDefaultCPUProcessor()
RING_GLOW = {}


def lit_board(scr_stack, k, ring=None, status=None):
    lin = base + w * k[0] + cos_l * k[1] + sin_l * k[2]
    lit = np.zeros(seen.shape, np.float32)
    for lab, (m, li) in MASKS.items():
        lit[m] = scr_stack[li][py[m], px[m]]
    if status is not None:
        for side, m in SMASK.items():
            lit[m] = status[side][spy[m], spx[m]]
    scr = (lit * trans).reshape(LH, NSS, LW, NSS).mean((1, 3))
    lin = lin + (scr + BLOOM * blur(scr, max(1, LW // 320)))[..., None] * LIT_TINT * SCREEN
    for lab, col in (ring or {}).items():      # an agent key's light: a soft glow at that key
        if lab not in RING_GLOW and lab in MASKS:
            m = MASKS[lab][0].reshape(LH, NSS, LW, NSS).mean((1, 3))
            RING_GLOW[lab] = blur(m, max(2, LW // 90)) * 6
        if lab in RING_GLOW:
            lin = lin + RING_GLOW[lab][..., None] * np.array(col, np.float32)
    img = np.ascontiguousarray(np.clip(lin, 0, None).astype(np.float32))
    CPU.applyRGB(img)
    return Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))


def key_zoom(keys, pad=1.5, day=False):
    """A zoom that frames these keys' screens, from where the render put them."""
    ys, xs = [], []
    masks, lw, lh, ss = (D_MASKS, DLW, DLH, DS) if day else (MASKS, LW, LH, NSS)
    for lab in keys:
        if lab in masks:
            yy, xx = np.nonzero(masks[lab][0])
            ys += [yy.min() / ss, yy.max() / ss]
            xs += [xx.min() / ss, xx.max() / ss]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    z = min(lw / ((x1 - x0) * pad), lh / ((y1 - y0) * pad))
    return ((x0 + x1) / 2 / lw, (y0 + y1) / 2 / lh, max(1.0, z))


def lift_of(fr):
    """Half the caption bar, for a frame whose view should sit centred above it."""
    return CAPBAR / 2 if CAPBAR and fr.get("lift") and fr.get("caption") else 0


def crop_box(iw, ih, zoom, day=False, lift=0):
    """The part of an iw x ih picture a zoom shows, (x0, y0, x1, y1) in its pixels, or None
    for the whole picture."""
    if isinstance(zoom, dict):
        zoom = key_zoom(zoom["keys"], zoom.get("pad", 1.5), day)
    if not zoom:
        return None
    cx, cy, z = zoom
    if lift:
        z = max(z, iw * H / W / ih * (1 + 2 * lift / H))
    cw, ch = iw / z, iw / z * H / W
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2 + lift * ch / H, 0), ih - ch)
    return (x0, y0, x0 + cw, y0 + ch)


def fit(im, zoom=None, day=False, lift=0):
    """lift: move the view up by this many output pixels (to centre it above the caption
    bar); at a zoom with no room to move, the zoom grows just enough."""
    box = crop_box(im.width, im.height, zoom, day, lift)
    if box:
        # a sub-pixel box, so a slow camera move does not step a whole pixel at a time
        return im.resize((W, H), Image.LANCZOS, box=box)
    s = W / im.width
    im = im.resize((W, int(im.height * s)), Image.LANCZOS)
    f = Image.new("RGB", (W, H))
    f.paste(im, (0, (H - im.height) // 2) if im.height <= H else (0, -(im.height - H) // 2))
    return f


def _caption_font(text):
    if any(0x0900 <= ord(ch) < 0x0980 for ch in text):       # Devanagari (shaped by raqm)
        return "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
    if any(0x0E00 <= ord(ch) < 0x0E80 for ch in text):       # Thai
        return "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf"
    if any(0x1400 <= ord(ch) < 0x1680 for ch in text):       # Canadian syllabics (Inuktitut)
        return "/usr/share/fonts/truetype/noto/NotoSansCanadianAboriginal-Regular.ttf"
    if any(0xAC00 <= ord(ch) < 0xD7B0 or 0x1100 <= ord(ch) < 0x1200 for ch in text):   # Hangul
        return "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
    if any(ord(ch) >= 0x2E80 for ch in text):
        return "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
    return FONT


CAPBAR = int(os.environ.get("PK_CAPBAR", "160"))   # the caption bar's height (0: none)
CAP_Y = H - 120 if CAPBAR else H - 155               # the caption's top: centred in the bar


def caption(f, text):
    """Plain white text at the bottom: a soft shadow and a thin, half-transparent outline;
    "native · English" lines draw each part in its own font."""
    if not text:
        return f
    parts = text.split(" · ")
    segs = [(parts[0], _caption_font(parts[0]))] + [(" · " + p_, FONT) for p_ in parts[1:]]
    segs = [(t_, ImageFont.truetype(fp_ if os.path.exists(fp_) else FONT, 77)) for t_, fp_ in segs]
    layer = Image.new("RGBA", f.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw = sum(d.textlength(t_, font=f_) for t_, f_ in segs)
    # a soft blurred shadow under it, then the thin outline
    sh = Image.new("L", f.size, 0)
    ds = ImageDraw.Draw(sh)
    x = (W - tw) / 2
    for t_, f_ in segs:
        ds.text((x + 2, CAP_Y + 3), t_, font=f_, fill=255)
        x += d.textlength(t_, font=f_)
    f = f.copy()
    sh = sh.filter(ImageFilter.GaussianBlur(7)).point(lambda v: min(255, v * 2.6))
    f.paste((0, 0, 0), (0, 0), sh)
    x = (W - tw) / 2
    for t_, f_ in segs:
        d.text((x, CAP_Y), t_, font=f_, fill=(0, 0, 0, 0), stroke_width=3, stroke_fill=(0, 0, 0, 255))
        x += d.textlength(t_, font=f_)
    x = (W - tw) / 2
    top = ImageDraw.Draw(layer)
    for t_, f_ in segs:
        top.text((x, CAP_Y), t_, font=f_, fill=(255, 255, 255, 255))
        x += d.textlength(t_, font=f_)
    return Image.alpha_composite(f.convert("RGBA"), layer).convert("RGB")


SCREEN_LOOK = os.environ.get("PK_SCREEN_LOOK", "1") == "1"


def _persp_coeffs(src):
    """PIL PERSPECTIVE coefficients sending the output frame's corners to src (TL TR BR BL)."""
    dst = [(0, 0), (W, 0), (W, H), (0, H)]
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float))


# the screen as a camera left of and above the monitor sees it. PK_SCREEN_CAM="yaw,pitch,dist":
# the camera turns yaw degrees to the side and pitch degrees down, at dist screen widths from
# the screen centre. The lens zooms in until the screen fills the frame, so a far camera keeps
# the angle but the edges converge less.
def screen_cam(yaw, pitch, dist):
    a, b = np.radians(yaw), np.radians(pitch)
    asp = H / W
    fwd = np.array([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)])  # x right, y down, z into screen
    cam = -fwd * dist
    right = np.cross(fwd, np.array([0.0, -1.0, 0.0])); right /= np.linalg.norm(right)
    down = np.cross(fwd, right)

    def proj(x, y):  # screen point in widths, centre at 0
        d = np.array([x, y, 0.0]) - cam
        z = d @ fwd
        return np.array([d @ right / z, d @ down / z])
    corners = [(-0.5, -asp / 2), (0.5, -asp / 2), (0.5, asp / 2), (-0.5, asp / 2)]
    q = np.array([proj(*c) for c in corners])
    # roll the camera so the screen's middle row stays level, like a camera on a tripod
    e = proj(0.5, 0.0) - proj(-0.5, 0.0)
    r = -np.arctan2(e[1], e[0])
    q = q @ np.array([[np.cos(r), np.sin(r)], [-np.sin(r), np.cos(r)]])
    # source pixel -> image plane homography, to map the chosen output rect back
    src_px = [(0, 0), (W, 0), (W, H), (0, H)]
    A, B = [], []
    for (u, v), (x, y) in zip(src_px, q):
        A.append([u, v, 1, 0, 0, 0, -x * u, -x * v]); B.append(x)
        A.append([0, 0, 0, u, v, 1, -y * u, -y * v]); B.append(y)
    h = np.append(np.linalg.solve(np.array(A), np.array(B)), 1).reshape(3, 3)
    hi = np.linalg.inv(h)

    def inside(pts):
        for i in range(4):
            p0, p1 = q[i], q[(i + 1) % 4]
            e = p1 - p0
            if np.any(e[0] * (pts[:, 1] - p0[1]) - e[1] * (pts[:, 0] - p0[0]) < -1e-9):
                return False
        return True
    # the largest 16:9 rectangle inside the projected screen
    best = None
    lo_, hi_ = q.min(0), q.max(0)
    for cx in np.linspace(lo_[0], hi_[0], 61):
        for cy in np.linspace(lo_[1], hi_[1], 61):
            lo, up = 0.0, (hi_[0] - lo_[0])
            if best and not inside(np.array([[cx - best[0] / 2, cy - best[0] * asp / 2], [cx + best[0] / 2, cy - best[0] * asp / 2],
                                             [cx + best[0] / 2, cy + best[0] * asp / 2], [cx - best[0] / 2, cy + best[0] * asp / 2]])):
                continue
            for _ in range(30):
                w = (lo + up) / 2
                pts = np.array([[cx - w / 2, cy - w * asp / 2], [cx + w / 2, cy - w * asp / 2],
                                [cx + w / 2, cy + w * asp / 2], [cx - w / 2, cy + w * asp / 2]])
                lo, up = (w, up) if inside(pts) else (lo, w)
            if best is None or lo > best[0]:
                best = (lo, cx, cy)
    w, cx, cy = best
    out = []
    for x, y in [(cx - w / 2, cy - w * asp / 2), (cx + w / 2, cy - w * asp / 2), (cx + w / 2, cy + w * asp / 2), (cx - w / 2, cy + w * asp / 2)]:
        u, v, t = hi @ np.array([x, y, 1.0])
        out.append((u / t, v / t))
    return out


# default: fixed corners, the top left nearest; PK_SCREEN_CAM switches to the camera model
if os.environ.get("PK_SCREEN_CAM"):
    PERSP = _persp_coeffs(screen_cam(*[float(v) for v in os.environ["PK_SCREEN_CAM"].split(",")]))
else:
    PERSP = _persp_coeffs([(0.065 * W, 0.11 * H), (0.955 * W, 0.03 * H), (0.985 * W, 0.985 * H), (0.04 * W, 0.885 * H)])
_xs = np.arange(W) % 3
STRIPES = np.ones((1, W, 3), np.float32) * 0.86
for c in range(3):
    STRIPES[0, _xs == c, c] = 1.0
_yy, _xx = np.mgrid[0:H, 0:W]
VIGNETTE = (1 - 0.22 * (((_xx - W * 0.42) / W) ** 2 + ((_yy - H / 2) / H) ** 2) * 2.2)[..., None].astype(np.float32)


def screen_look(im):
    im = im.transform((W, H), Image.PERSPECTIVE, tuple(PERSP), Image.BICUBIC)
    a = np.asarray(im, np.float32) / 255
    a = a * STRIPES / 0.95 * VIGNETTE
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def card(title, lines):
    f = Image.new("RGB", (W, H), (26, 30, 40))
    d = ImageDraw.Draw(f)
    d.rectangle((60, 60, W - 60, H - 60), outline=(90, 110, 150), width=3)
    d.text((100, 90), "DESKTOP CLIP (to record)", font=ImageFont.truetype(FONTB, 34), fill=(120, 170, 255))
    d.text((100, 170), title, font=ImageFont.truetype(FONTB, 64), fill=(255, 255, 255))
    for i, ln in enumerate(lines):
        d.text((100, 290 + 62 * i), ln, font=ImageFont.truetype(FONT, 40), fill=(210, 215, 225))
    return f


def text(lines):
    f = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(f)
    fnt = ImageFont.truetype(FONTB, 104)
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=fnt)
        d.text(((W - tw) / 2, (H - len(lines) * 135) / 2 + i * 135), ln, font=fnt, fill=(255, 255, 255))
    return f


GIF_PATH = os.environ.get("PK_GLYPH_GIF", os.path.join(DOCS_IMG, "glyph-scripts.gif"))
GIF = [g.convert("RGB") for g in ImageSequence.Iterator(Image.open(GIF_PATH))] if os.path.exists(GIF_PATH) else []
IDLE_SRC = os.environ.get("PK_IDLE", os.path.join(DOCS_IMG, "idle-loop.gif"))
CLIPS = os.environ.get("PK_CLIPS", os.path.join(RENDER, "promo_clips"))
tmp = tempfile.mkdtemp()
# a stopped build (SIGTERM, Ctrl+C) removes its frames too; a full build's frames take
# about 3 GB and stopped builds used to leave them behind until the disk was full
import atexit, signal  # noqa: E402
atexit.register(shutil.rmtree, tmp, True)
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))


def frames_of(src, prefix):
    """A video or GIF as PNG frames at FPS, W wide; [] when it is not there."""
    if not os.path.exists(src):
        return []
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", src, "-vf", f"fps={FPS},scale={W}:-2",
                    os.path.join(tmp, prefix + "_%05d.png")], check=True)
    return sorted(os.path.join(tmp, p) for p in os.listdir(tmp) if p.startswith(prefix + "_"))


IDLE = frames_of(IDLE_SRC, "idle")
CLIP_FRAMES = {}
# the product name at the top: from 1 s it types itself in, a letter at a time with a
# short fade per letter, holds, and fades out as the intro ends
TITLE_TOP = "PolyKybd Split72"
INTRO_END = next((i for i, f in enumerate(FRAMES) if f.get("head") != "Intro"), 0)


def draw_title(img, n):
    """Typed like a terminal: one letter every 0.08 s, no fade, a block cursor ▌ after
    the last letter that blinks once the line is complete; all of it fades with the intro."""
    t = (n - 30) / FPS
    fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 83)
    k = min(len(TITLE_TOP), int(t / 0.08) + 1)
    done = k == len(TITLE_TOP) and t > len(TITLE_TOP) * 0.08
    cursor = not done or int((t - len(TITLE_TOP) * 0.08) / 0.4) % 2 == 0
    text = TITLE_TOP[:k] + ("▌" if cursor else "")
    out_a = min(1.0, max(0.0, (INTRO_END - n) / (0.6 * FPS)))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x = (W - d.textlength(TITLE_TOP + "▌", font=fnt)) / 2       # the full line stays put
    d.text((x, 130), text, font=fnt, fill=(255, 255, 255, int(255 * out_a)))   # half a line lower
    sh = layer.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda v: v * 0.7)
    img = img.convert("RGBA")
    img.paste((0, 0, 0, 255), (2, 3), sh)
    return Image.alpha_composite(img, layer).convert("RGB")




def atlas_stack(name):
    a = np.asarray(Image.open(os.path.join(RENDER, "textures", name + ".png")).convert("L"), np.float32) / 255
    cl = json.load(open(os.path.join(RENDER, "textures", name + ".json"), encoding="utf-8"))["keys"]
    st = np.zeros((len(LABELS), 40, 72), np.float32)
    for lab, (x, y) in cl.items():
        if lab in LABELS:
            st[LABELS.index(lab)] = a[y:y + 40, x:x + 72] > 0.5
    return st


def day_frame_zoom(fr):
    """A day frame's zoom on the main day view and its lift: (zoom, lift)."""
    if fr["kind"] == "eden":
        dz = day_zoom(fr.get("zoom"))
        path = fr.get("zoom_path")         # a camera move planned on the day view itself:
        if path:                           # from a night framing (moved onto the day view
            a_ = day_zoom(tuple(path["from"]))   # once) to the whole board, z eased in log
            b_ = (0.5, 0.5, 1.0) if path["to"] == "full" else day_zoom(tuple(path["to"]))
            u_ = float(path["s"])
            dz = (a_[0] + (b_[0] - a_[0]) * u_, a_[1] + (b_[1] - a_[1]) * u_,
                  math.exp(math.log(a_[2]) + (math.log(b_[2]) - math.log(a_[2])) * u_))
        return dz, 0
    dz = day_zoom(fr.get("zoom"))
    if isinstance(dz, dict):               # framed on the keys where they rest
        dz = key_zoom(dz["keys"], dz.get("pad", 1.5), True)
    return dz, lift_of(fr)


def day_box(fr):
    """The part of the main day view a day frame shows, as fractions (x0, y0, x1, y1); None
    for a frame that is not drawn on the day view."""
    if fr["kind"] == "eden":
        if fr.get("look", "day") == "night":
            return None
    elif fr["kind"] != "board" or (fr.get("still") and STILLS and still_path(fr["still"])):
        return None
    dz, lift = day_frame_zoom(fr)
    b = crop_box(DLW, DLH, dz, True, lift)
    return (0.0, 0.0, 1.0, 1.0) if b is None else (b[0] / DLW, b[1] / DLH, b[2] / DLW, b[3] / DLH)


K_STATIC = coeff(0)
STILLS = os.environ.get("PK_STILLS")              # a folder of close-up renders (key_P.png, ...)


def still_path(name):
    """<name>.png, or <name>.jpg as kept in promo_work/stills."""
    for ext in (".png", ".jpg"):
        if os.path.exists(os.path.join(STILLS, name + ext)):
            return os.path.join(STILLS, name + ext)
    return None
STILL_IMG = {}
gif_start = None
memo = {}
ONLY = {int(v) for v in os.environ.get("PK_ONLY", "").split(",") if v}
# PK_RANGE="first,last": only these frames, written as a video with its own sound (a scene
# to look at on its own)
R0, R1 = (int(v) for v in os.environ["PK_RANGE"].split(",")) if os.environ.get("PK_RANGE") else (0, len(FRAMES))
R1 = min(R1, len(FRAMES))
# PK_AUDIO_ONLY=<a finished video>: no pictures, only the sound mixed again and put on
# that video's pictures (minutes instead of a full build, for music and sound changes)
AUDIO_ONLY = os.environ.get("PK_AUDIO_ONLY")
ZOOM_DUMP = [] if os.environ.get("PK_ZOOM_DUMP") else None
for n, fr in ([] if AUDIO_ONLY else enumerate(FRAMES)):
    if (ONLY and n not in ONLY) or not R0 <= n < R1:
        continue
    kind = fr["kind"]
    if ZOOM_DUMP is not None:                     # PK_ZOOM_DUMP: where each day frame looks, no pictures
        b_ = day_box(fr) if DAY else None
        if b_:
            ZOOM_DUMP.append([n, fr.get("head", ""), fr.get("still") or fr.get("state", ""),
                              *[round(v, 5) for v in b_]])
        continue
    if kind == "eden":
        # look: "night" (the rainbow top view), "day" (PK_DAY) or "mix" (night faded into
        # day by fr["mix"]); zoom: a night framing, moved onto the day view
        look = fr.get("look", "day" if DAY else "night")
        z = fr.get("zoom")

        def _night():
            st_ = status_of(fr["state"])
            if st_ is not None and fr.get("status_gain"):      # the status panels dimmed
                st_ = tuple(np.asarray(a_, np.float32) * float(fr["status_gain"]) for a_ in st_)
            return fit(lit_board(screens(fr["state"]), coeff(fr["ms"]) * rainbow_level(fr["ms"]),
                                 status=st_), z)

        def _day():
            dz, _ = day_frame_zoom(fr)
            return day_shot(screens(fr["state"]), status_of(fr["state"]), None, dz, 0, None)
        if look == "night" or not DAY:
            img = _night()
        elif look == "day":
            img = _day()
        else:
            img = Image.blend(_night(), _day(), float(fr.get("mix", 0.5)))
    elif kind == "board" and fr.get("still") and STILLS and still_path(fr["still"]):
        # a close-up rendered in 3D (closeup_view.py PK_AIM_KEY), pushed in slowly
        if fr["still"] not in STILL_IMG:
            _im = Image.open(still_path(fr["still"])).convert("RGB")
            if _im.width > W * 1.05:           # a close-up rendered larger (RW=2880): a soft
                # low-pass before the downscale, so the displays' pixel grid, near the output's
                # resolution limit, does not beat against the output pixels (moire)
                _im = _im.filter(ImageFilter.GaussianBlur(0.4 * _im.width / W))
            if fr["still"] == "key_logo":      # the end mark: a soft glow around its lit pixels
                _a = np.asarray(_im, np.float32) / 255
                _lit = np.clip((_a[..., 2] - 0.45) / 0.4, 0, 1) * (_a[..., 2] > _a[..., 0] + 0.15)
                _src = Image.fromarray((_a * _lit[..., None] * 255).astype(np.uint8))
                _r = _im.width / W
                _g = sum(k_ * np.asarray(_src.filter(ImageFilter.GaussianBlur(r_ * _r)), np.float32)
                         for k_, r_ in ((1.3, 8), (1.0, 28), (0.5, 70))) / 255
                _im = Image.fromarray(((1 - (1 - _a) * (1 - np.clip(_g, 0, 1))) * 255 + 0.5).astype(np.uint8))
            STILL_IMG[fr["still"]] = _im
        im_ = STILL_IMG[fr["still"]]
        if "drift" in fr:     # a sideways move at a fixed zoom, u 0..1 over the shot
            cx_ = 0.5 + 0.055 * float(fr["drift"]) * (float(fr.get("u", 0.0)) - 0.5)   # half the pan
            img = caption(fit(im_, (cx_, 0.5, 1.15)), fr.get("caption"))
        else:
            z_ = 1.0 + 0.06 * float(fr.get("push", 0.0))
            img = caption(fit(im_, (0.5, 0.5, z_), lift=lift_of(fr)), fr.get("caption"))
    elif kind in ("board", "atlas"):
        key = json.dumps(fr, sort_keys=True)
        if key not in memo:
            st = screens(fr["state"]) if kind == "board" else atlas_stack(fr["atlas"])
            stat = status_of(fr["state"] if kind == "board" else fr.get("status"))
            if DAY and kind == "board":           # the MIDI atlas stays a night shot
                _dz, _lift = day_frame_zoom(fr)
                memo[key] = caption(day_shot(st, stat, fr.get("ring"), _dz, _lift, fr.get("press")),
                                    fr.get("caption"))
            else:
                memo[key] = caption(fit(lit_board(st, K_STATIC * fr["rgb"], fr.get("ring"), stat), fr.get("zoom"),
                                        lift=lift_of(fr)),
                                    fr.get("caption"))
        img = memo[key]
    elif kind == "card":
        clip = fr.get("clip")
        if clip not in CLIP_FRAMES:
            CLIP_FRAMES[clip] = frames_of(os.path.join(CLIPS, f"{clip}.mp4"), "clip_" + str(clip))
        if CLIP_FRAMES[clip]:                     # the recorded clip, from its start
            k = n - next(i for i in range(n, -1, -1) if i == 0 or FRAMES[i - 1].get("clip") != clip)
            img = fit(Image.open(CLIP_FRAMES[clip][min(k, len(CLIP_FRAMES[clip]) - 1)]).convert("RGB"))
            if SCREEN_LOOK:
                img = screen_look(img)
        else:
            img = card(fr["title"], fr["lines"])
    elif kind == "text":
        img = text(fr["lines"])
    elif kind == "gif":
        gif_start = n if gif_start is None or FRAMES[n - 1]["kind"] != "gif" else gif_start
        img = fit(GIF[min(int((n - gif_start) / (6 * 0.5 * FPS) * len(GIF)), len(GIF) - 1)]) if GIF \
            else card("Glyph scripts", ["PK_GLYPH_GIF: the glyph-script animation is missing."])
    elif kind == "idle":
        img = fit(Image.open(IDLE[min(int(fr["t"] * FPS), len(IDLE) - 1)]).convert("RGB")) if IDLE \
            else card("Idle", ["PK_IDLE: the idle loop is missing."])
    if kind in ("idle", "gif", "eden") and fr.get("caption"):
        img = caption(img.copy(), fr["caption"])
    if fr.get("over_title"):                      # a title over the picture, on a soft dark band
        img = img.copy()
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(band)
        fnt = ImageFont.truetype(FONTB, 104)
        tw = dd.textlength(fr["over_title"], font=fnt)
        dd.rounded_rectangle(((W - tw) / 2 - 60, H / 2 - 90, (W + tw) / 2 + 60, H / 2 + 90), 30,
                             fill=(0, 0, 0, int(170 * fr.get("title_a", 1.0))))
        dd.text(((W - tw) / 2, H / 2 - 62), fr["over_title"], font=fnt,
                fill=(255, 255, 255, int(255 * fr.get("title_a", 1.0))))
        img = Image.alpha_composite(img.convert("RGBA"), band).convert("RGB")
    if CAPBAR and fr.get("caption"):              # the black bar the caption sits in, at the very bottom
        img = img.copy()
        ImageDraw.Draw(img).rectangle((0, H - CAPBAR, W, H), fill=(0, 0, 0))
        if fr.get("caption"):
            img = caption(img, fr["caption"])
    if fr.get("fade", 1.0) < 1.0:                 # a fade to (or from) black
        img = Image.fromarray((np.asarray(img, np.float32) * max(0.0, float(fr["fade"]))).astype(np.uint8))
    if INTRO_END and 30 <= n < INTRO_END and os.environ.get("PK_TITLE", "1") == "1":   # PK_TITLE=0: clean stills         # PolyKybd Split72 types itself in at the top
        img = draw_title(img, n)
    if HUD:                                       # working aid: the section and the time
        img = img.copy()
        d = ImageDraw.Draw(img)
        f = ImageFont.truetype(FONTB, 30)
        d.rectangle((0, 0, W, 52), fill=(0, 0, 0))
        d.text((24, 9), fr.get("head", ""), font=f, fill=(255, 210, 90))
        t = f"{n / FPS:5.2f} s"
        d.text((W - 24 - d.textlength(t, font=f), 9), t, font=f, fill=(255, 210, 90))
    img.save(os.path.join(tmp, f"{n - R0:05d}.png"))
    if n % 150 == 0:
        print(f"frame {n}/{len(FRAMES)}", flush=True)
if ZOOM_DUMP is not None:
    json.dump(ZOOM_DUMP, open(os.environ["PK_ZOOM_DUMP"], "w"))
    print(f"wrote {len(ZOOM_DUMP)} day frames to {os.environ['PK_ZOOM_DUMP']}")
    sys.exit(0)
if ONLY:
    for n in sorted(ONLY):
        os.replace(os.path.join(tmp, f"{n - R0:05d}.png"), OUT[:-4] + f"_{n}.png")
    shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(0)
total = len(FRAMES) / FPS
T0 = R0 / FPS                                      # the sound of frames R0..R1 only

# ---- sound ------------------------------------------------------------------------
SR = 48000
L = np.zeros(int((R1 - R0) / FPS * SR) + SR, np.float32)
R = np.zeros_like(L)


def wav(path):
    with wave.open(path) as f:
        a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
        if f.getnchannels() == 2:
            a = a.reshape(-1, 2).mean(1)
        return a, f.getframerate()


def add(sig, t, pan=0.0, gain=1.0):
    s0 = int((t - T0) * SR)
    if s0 < 0:                                    # started before the excerpt (PK_RANGE): its tail
        sig = sig[-s0:]
        s0 = 0
    if not len(sig) or s0 >= len(L):
        return
    n = min(len(sig), len(L) - s0)
    L[s0:s0 + n] += sig[:n] * gain * math.cos((pan + 1) * math.pi / 4)
    R[s0:s0 + n] += sig[:n] * gain * math.sin((pan + 1) * math.pi / 4)


# the typed word: six strokes of one real typed word, played in order (audio/keys/README.md)
STROKES = [wav(os.path.join(RENDER, "audio", "keys", f"stu556_{i}.wav")) for i in range(1, 7)]
n_type = 0
mouse, _ = wav(os.path.join(RENDER, "audio", "keys", "tactile_1.wav"))
tick = np.sin(2 * np.pi * 1000 * np.arange(int(0.02 * SR)) / SR) * np.exp(-np.arange(int(0.02 * SR)) / 200) * 0.12
boom = np.sin(2 * np.pi * 55 * np.arange(int(0.3 * SR)) / SR) * np.exp(-np.arange(int(0.3 * SR)) / 3500) * 0.7
# the beat ticks only at the start, until the music is in (PK_TICK_UNTIL s, stopping sharp);
# PK_TICK=1 ticks all through
TICK_UNTIL = total if os.environ.get("PK_TICK", "0") == "1" else float(os.environ.get("PK_TICK_UNTIL", "6.94"))
# on a grid that puts the first tick NOT played on TICK_UNTIL (the music's entry note),
# so the ticks run at TICK_UNTIL - 0.5, - 1.0, ... down to 0; full level, stopping sharp
# PK_TICK_END_GAIN: the ticks' level falls linearly from full on the first to this on the last
TICK_END_GAIN = float(os.environ.get("PK_TICK_END_GAIN", "0.65"))
_tb = sorted(np.arange(TICK_UNTIL - 0.5, -1e-6, -0.5) if TICK_UNTIL < total else np.arange(0, total, 0.5))
for b in _tb:
    add(tick, b, gain=1.0 + (TICK_END_GAIN - 1.0) * (b - _tb[0]) / max(_tb[-1] - _tb[0], 1e-6))
BOOM = os.environ.get("PK_BOOM", "0") == "1"      # the low boom on each scene change: off
xs = [v[0] for v in KLE.values()]
ys = [v[1] for v in KLE.values()]
xmid, xhalf = (min(xs) + max(xs)) / 2, (max(xs) - min(xs)) / 2
for s in SOUNDS:
    if s["sound"] == "hit":
        if BOOM:
            add(boom, s["t"])
    elif s["sound"] == "key":
        add(mouse, s["t"], gain=0.8)
    elif s["sound"] == "file":
        # a sound file (render/audio/...), resampled to SR; "fade" seconds in and out
        src, src_sr = wav(os.path.join(RENDER, s["path"]))
        sig = np.interp(np.arange(0, len(src) - 1, src_sr / SR), np.arange(len(src)), src)
        if s.get("dur"):
            sig = sig[:int(s["dur"] * SR)]
        fd = int(s.get("fade", 0.0) * SR)
        if fd:
            ramp = np.linspace(0, 1, min(fd, len(sig) // 2))
            sig[:len(ramp)] *= ramp
            sig[len(sig) - len(ramp):] *= ramp[::-1]
        add(sig, s["t"], pan=s.get("pan", 0.0), gain=s.get("gain", 1.0))
    elif s["sound"] == "music":
        # the background music (audio/music/make_bed.py), stereo, from t on
        with wave.open(os.path.join(RENDER, s["path"])) as f_:
            m_ = np.frombuffer(f_.readframes(f_.getnframes()), np.int16).astype(np.float32).reshape(-1, 2) / 32768
        add(m_[:, 0], s["t"], pan=-1.0, gain=s.get("gain", 1.0))
        add(m_[:, 1], s["t"], pan=1.0, gain=s.get("gain", 1.0))
    elif s["sound"] == "type":
        # where the key sits: left/right half pans the sound, the row sets the pitch
        # (a higher row sounds a little brighter), the edge keys a little quieter
        x, y = KLE.get(s["key"], (xmid, 2.0))
        pan = float(np.clip((x - xmid) / xhalf, -1, 1)) * 0.85
        pitch = 1.0 + 0.07 * (2.0 - (y - min(ys)))
        src, src_sr = STROKES[n_type % len(STROKES)]
        n_type += 1
        idx = np.arange(0, len(src) - 1, pitch * src_sr / SR)
        sig = np.interp(idx, np.arange(len(src)), src)
        add(sig, s["t"] - 0.012, pan=pan, gain=1.0 - 0.25 * abs(pan))
peak = max(np.abs(L).max(), np.abs(R).max(), 1e-6)
st = (np.stack([L, R], 1) / max(peak, 1.0) * 32767).astype(np.int16)
with wave.open(os.path.join(tmp, "a.wav"), "w") as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
    f.writeframes(st.tobytes())
if AUDIO_ONLY:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", AUDIO_ONLY, "-i", os.path.join(tmp, "a.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", OUT], check=True)
    print("wrote", OUT, "(sound only)")
    sys.exit(0)
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(tmp, "%05d.png"),
                "-i", os.path.join(tmp, "a.wav"), "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT], check=True)
print("wrote", OUT, len(FRAMES), "frames")
shutil.rmtree(tmp, ignore_errors=True)            # a full run leaves gigabytes of PNG frames
