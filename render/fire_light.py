"""The second promo's fireside light, rebuilt per frame from one render's light groups.

closeup_view.py with PK_FIRE, PK_EMIT, PK_EMIT_WHITE=1 and PK_PASSES=<dir> writes the light
split into groups (Combined_<group>0001.exr): studio (world and studio lights), floor,
fire0 (the fireplace light beside the set), leds (the key LEDs and the caps' glow, white)
and legends (the lit keycap screens). A frame is

    studio + floor + legends + fire0 * flicker(t) + leds * colour(key, t)

then Blender's view transform (AgX, look "AgX - Medium High Contrast", which reproduces
Blender's own PNG to 0.5 of 255) to sRGB. colour(key, t) is the firmware's Fireplace RGB
effect (fire_rgb.py, the same model as qmk_firmware base/fire_plan.c) at the LED under that
key; the light of one key's LED is found as a blob in the leds pass and matched to the
nearest g_led_config point of its half.

Run with Blender's Python (it has OpenImageIO and PyOpenColorIO):
    fire_light.py <passes dir> <out.mp4> [seconds] [fps]   (PK_MAPS, PK_MIDI: see __main__)
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import OpenImageIO as oiio
import PyOpenColorIO as ocio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fire_rgb  # noqa: E402

OCIO_CONFIG = os.environ.get(
    "PK_OCIO", "/tmp/blender-4.1.1-linux-x64/4.1/datafiles/colormanagement/config.ocio")
LOOK = os.environ.get("PK_FIRE_LOOK", "AgX - Medium High Contrast")


def read(d, name):
    p = os.path.join(d, name + "0001.exr")
    return np.asarray(oiio.ImageBuf(p).get_pixels(oiio.FLOAT))[..., :3].astype(np.float32)


class ViewTransform:
    def __init__(self, look=LOOK):
        cfg = ocio.Config.CreateFromFile(OCIO_CONFIG)
        self.look = cfg.getProcessor(ocio.LookTransform(
            src=ocio.ROLE_SCENE_LINEAR, dst=ocio.ROLE_SCENE_LINEAR, looks=look)).getDefaultCPUProcessor()
        self.view = cfg.getProcessor(ocio.DisplayViewTransform(
            src=ocio.ROLE_SCENE_LINEAR, display="sRGB", view="AgX")).getDefaultCPUProcessor()

    def __call__(self, lin):
        x = np.ascontiguousarray(lin, np.float32)
        self.look.applyRGB(x)
        self.view.applyRGB(x)
        return np.clip(x, 0, 1)


def blobs(leds, n_expect=72):
    """Centres (x, y) in pixels of the keys' LED light: the brightest local maxima of the
    blurred leds pass, at least a key pitch apart."""
    lum = leds.mean(2)
    f = max(1, lum.shape[1] // 1280)            # find them on a <=1280 px copy, scale back
    if f > 1:
        lum = lum[:lum.shape[0] // f * f, :lum.shape[1] // f * f]
        lum = lum.reshape(lum.shape[0] // f, f, lum.shape[1] // f, f).mean((1, 3))
    h, w = lum.shape
    k = max(3, w // 120)
    # a box blur by cumulative sums
    c = np.cumsum(np.cumsum(np.pad(lum, k), 0), 1)
    bl = (c[2 * k:, 2 * k:] - c[:-2 * k, 2 * k:] - c[2 * k:, :-2 * k] + c[:-2 * k, :-2 * k])[:h, :w]
    pitch = w / 26.0                       # both halves span about 15 keys of a 26-key wide frame
    order = np.argsort(bl, axis=None)[::-1]
    pts = []
    for idx in order:
        y, x = divmod(int(idx), w)
        if all((x - px) ** 2 + (y - py) ** 2 > (0.7 * pitch) ** 2 for px, py in pts):
            pts.append((x, y))
            if len(pts) == n_expect:
                break
    return (np.array(pts, np.float32) + 0.5) * f - 0.5


def match_leds(pts, leds=fire_rgb.SPLIT72_LEDS):
    """For each blob, the index of the firmware LED it is: per half (the blobs left and
    right of the widest gap, the LEDs 0..35 and 36..71), both sets scaled to their half's
    box, nearest neighbour, each LED used once."""
    fw = np.array(leds, np.float32)
    xs = np.sort(pts[:, 0])
    gap = np.argmax(np.diff(xs))
    split = (xs[gap] + xs[gap + 1]) / 2
    out = np.full(len(pts), -1)
    half = len(fw) // 2
    for side, sel_fw in ((0, np.arange(half)), (1, np.arange(half, len(fw)))):
        sel = np.nonzero((pts[:, 0] < split) if side == 0 else (pts[:, 0] >= split))[0]
        a, b = pts[sel], fw[sel_fw]
        an = (a - a.min(0)) / np.maximum(np.ptp(a, 0), 1)
        bn = (b - b.min(0)) / np.maximum(np.ptp(b, 0), 1)
        d = ((an[:, None, :] - bn[None, :, :]) ** 2).sum(2)
        used = set()
        for i in np.argsort(d.min(1)):
            for j in np.argsort(d[i]):
                if j not in used:
                    used.add(j)
                    out[sel[i]] = sel_fw[j]
                    break
    return out


def key_weights(shape, pts, sigma, k=3):
    """Per pixel, its k nearest keys and their normalised Gaussian weights:
    (idx (k, h, w) int16, weight (k, h, w) float32). Row by row, so a 3840 view needs
    no (72, h, w) array."""
    h, w = shape
    idx = np.empty((k, h, w), np.int16)
    wt = np.empty((k, h, w), np.float32)
    xx = np.arange(w, dtype=np.float32)
    for y0 in range(0, h, 64):
        ys = np.arange(y0, min(h, y0 + 64), dtype=np.float32)
        d2 = ((xx[None, None, :] - pts[:, 0, None, None]) ** 2 +
              (ys[None, :, None] - pts[:, 1, None, None]) ** 2)          # (n, rows, w)
        near = np.argpartition(d2, k, axis=0)[:k]
        g = np.exp(-np.take_along_axis(d2, near, 0) / (2 * sigma ** 2))
        g /= g.sum(0, keepdims=True) + 1e-6
        idx[:, y0:y0 + len(ys)] = near
        wt[:, y0:y0 + len(ys)] = g
    return idx, wt


class Flicker:
    """A fire's brightness: 1 on average, a few slow and fast sines with random phases."""
    def __init__(self, seed=3, depth=0.22):
        r = np.random.default_rng(seed)
        self.parts = [(f, r.uniform(0, 2 * math.pi), a) for f, a in
                      ((0.31, 0.35), (0.73, 0.3), (1.7, 0.22), (3.1, 0.15), (5.3, 0.1), (8.9, 0.06))]
        self.depth = depth / sum(a for _, _, a in self.parts)

    def __call__(self, t):
        return 1 + self.depth * sum(a * math.sin(2 * math.pi * f * t + p) for f, p, a in self.parts)


class FireLight:
    def __init__(self, passes, fire_gain=1.0, led_gain=1.0, val=255, step_ms=None, flicker_depth=0.22):
        self.p = {g: read(passes, "Combined_" + g) for g in ("studio", "floor", "fire0", "leds", "legends")}
        self.base = self.p["studio"] + self.p["floor"]
        self.pts = blobs(self.p["leds"])
        self.led_of = match_leds(self.pts)
        pitch = self.p["leds"].shape[1] / 26.0
        self.kidx, self.kw = key_weights(self.p["leds"].shape[:2], self.pts, 0.45 * pitch)
        self.vt = ViewTransform()
        self.flicker = Flicker(depth=flicker_depth)
        self.fire_gain, self.led_gain, self.val = fire_gain, led_gain, val
        self.step_s = (step_ms or fire_rgb.step_ms(128)) / 1000
        self.fires = (fire_rgb.Fire(11), fire_rgb.Fire(12 | 1 << 31))
        for f in self.fires:
            for _ in range(fire_rgb.ROWS * 2):
                f.step()
        self.t_model = 0.0
        self.legends_light = None   # the screens' light for the next frame (Screens.light); None: the pass

    def led_rgb(self, t):
        while self.t_model + self.step_s <= t:
            for f in self.fires:
                f.step()
            self.t_model += self.step_s
        cols = np.array(fire_rgb.led_colors(self.fires, self.val), np.float32) / 255
        return cols[self.led_of]                      # per blob

    def frame_lin(self, t, rgb_on=1.0, fire_on=1.0, legends=1.0):
        """The frame in linear light, before the view transform. Keeps the terms a patch
        needs (fire_term, colour) in self.last."""
        cols = self.led_rgb(t) * rgb_on
        colour = sum(cols[self.kidx[j]] * self.kw[j][..., None] for j in range(self.kidx.shape[0]))
        leg = self.legends_light if self.legends_light is not None else self.p["legends"]
        fire_term = self.fire_gain * fire_on * self.flicker(t)
        self.last = {"colour": colour, "leg": leg, "fire": fire_term, "legends": legends}
        return (self.base + legends * leg
                + self.p["fire0"] * fire_term
                + self.p["leds"] * colour * self.led_gain)

    def frame(self, t, rgb_on=1.0, fire_on=1.0, legends=1.0):
        return self.vt(self.frame_lin(t, rgb_on, fire_on, legends))


def box_blur(a, k):
    """A (2k+1)-wide box blur of a 2D array, by cumulative sums."""
    h, w = a.shape
    c = np.cumsum(np.cumsum(np.pad(a, k + 1, mode="edge"), 0), 1)
    n = 2 * k + 1
    return (c[n:n + h, n:n + w] - c[:h, n:n + w] - c[n:n + h, :w] + c[:h, :w]) / (n * n)


def atlas_cells(name):
    """{label "row,col": 40x72 bool} of an exported screen atlas (textures/<name>.png/.json),
    as promo_prep.py reads it."""
    from PIL import Image
    here = os.path.dirname(os.path.abspath(__file__))
    import json
    j = json.load(open(os.path.join(here, "textures", name + ".json"), encoding="utf-8"))
    im = np.asarray(Image.open(os.path.join(here, "textures", name + ".png")).convert("L")) > 127
    return {lab: im[y:y + 40, x:x + 72] for lab, (x, y) in j["keys"].items()}


def screen_cells():
    """The key labels in the order closeup_view.py numbers the screens in the PK_MAP=id pass
    (index i: raw cell value i)."""
    import json
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import keymatch
    kle = os.environ.get("PK_KLE", os.path.join(here, "..", "..", "PolyKybdHost", "polyhost", "res",
                                                "polykybd-split72.json"))
    return sorted(keymatch.code_atlas(json.load(open(os.path.join(here, "textures", "screens_layer0.json"),
                                                     encoding="utf-8")), kle))


def read_maps(maps):
    """(uv, id) of a PK_MAP pass pair, each (2h, 2w, 3) float32."""
    return (np.asarray(oiio.ImageBuf(os.path.join(maps, "uv.exr")).get_pixels(oiio.FLOAT))[..., :3],
            np.asarray(oiio.ImageBuf(os.path.join(maps, "id.exr")).get_pixels(oiio.FLOAT))[..., :3])


def screen_index(uv, idm):
    """Per map pixel of a key screen: seen (bool), raw cell index (the screen_cells()
    index; 126/127 the status panels), px (0..71), py (0..39) and the light it passes."""
    seen = idm[..., 2] > 0.05
    raw = np.floor(idm[..., 0] / np.maximum(idm[..., 2], 1e-6) * 128).astype(int)
    px = np.clip(np.floor(uv[..., 0] / np.maximum(uv[..., 2], 1e-6) * 72), 0, 71).astype(np.int16)
    py = np.clip(np.floor(uv[..., 1] / np.maximum(uv[..., 2], 1e-6) * 40), 0, 39).astype(np.int16)
    return seen, raw, px, py, np.where(seen, uv[..., 2], 0).astype(np.float32)


class Screens:
    """The keycap screens painted per frame from closeup_view.py's PK_MAP=uv / id passes
    (twice the view's size), in linear light: each key's 72x40 picture through the uv map,
    times a colour fitted so that painting the atlas the passes were rendered with
    reproduces their legends pass. The status panels keep the legends pass."""

    def __init__(self, maps, legends, fit_atlas="promo/screens_layer1"):
        cells = screen_cells()
        uv, idm = read_maps(maps)
        H, W = legends.shape[:2]
        self.ss = uv.shape[1] // W
        seen, raw, self.px, self.py, self.trans = screen_index(uv, idm)
        self.masks = {}
        for ci, lab in enumerate(cells):
            m = seen & (raw == ci)
            if m.any():
                self.masks[lab] = m
        st = (seen & (raw >= 126)).astype(np.float32)
        self.status = self.down(st)[..., None]
        # the legends pass OUTSIDE the screens: the light the displays throw on the glass
        # edges under them, the driver chips and the caps; kept when the screens are
        # repainted (PK_SCREEN_SPILL scales it, 0 drops it)
        cover = np.clip(self.down(seen.astype(np.float32)) * 1.5, 0, 1)[..., None]
        self.spill = legends * (1 - cover) * float(os.environ.get("PK_SCREEN_SPILL", 1.0))
        # the status panels, 128x64 each: 126 the left half's, 127 the right's
        self.smask = {side: seen & (raw == k) for k, side in ((126, "L"), (127, "R"))}
        self.spx = np.clip(np.floor(uv[..., 0] / np.maximum(uv[..., 2], 1e-6) * 128), 0, 127).astype(np.int16)
        self.spy = np.clip(np.floor(uv[..., 1] / np.maximum(uv[..., 2], 1e-6) * 64), 0, 63).astype(np.int16)
        self.legends = legends
        ref = self.paint(atlas_cells(fit_atlas))
        keys = (self.status[..., 0] < 0.01)
        k = [(legends[..., c] * ref * keys).sum() / max((ref * ref * keys).sum(), 1e-9) for c in range(3)]
        self.rgb = np.array(k, np.float32)
        # the panels' own colour, fitted the same way against the status pictures the
        # passes were rendered with (closeup_view PK_STATUS=_l1: v1's l1 en-US panels)
        here = os.path.dirname(os.path.abspath(__file__))
        from PIL import Image
        fit_status = {side: np.asarray(Image.open(os.path.join(here, "textures", "promo", f"status_{n}_l1_en-US.png"))
                                       .convert("L"), np.float32) / 255 for side, n in (("L", "left"), ("R", "right"))}
        sref = self.paint_status(fit_status)
        sk = self.status[..., 0] > 0.5
        self.srgb = np.array([(legends[..., c] * sref * sk).sum() / max((sref * sref * sk).sum(), 1e-9)
                              for c in range(3)], np.float32)

    def paint_status(self, panels):
        """Status light (h, w) of {"L"/"R": 64x128 picture 0..1}, as paint() does for keys."""
        lit = np.zeros(self.trans.shape, np.float32)
        for side, m in self.smask.items():
            if side in panels:
                lit[m] = np.asarray(panels[side], np.float32)[self.spy[m], self.spx[m]]
        p = self.down(lit * self.trans)
        return p + float(os.environ.get("PK_SCREEN_GLOW", 0.12)) * box_blur(p, max(1, p.shape[1] // 400))

    def down(self, a):
        h, w = a.shape[0] // self.ss, a.shape[1] // self.ss
        return a[:h * self.ss, :w * self.ss].reshape(h, self.ss, w, self.ss).mean((1, 3))

    def paint(self, cells):
        """Screen light (h, w) of {label: 40x72 bool or float}: the picture through the maps,
        averaged down to the view, plus a faint glow."""
        lit = np.zeros(self.trans.shape, np.float32)
        for lab, m in self.masks.items():
            if lab in cells:
                lit[m] = np.asarray(cells[lab], np.float32)[self.py[m], self.px[m]]
        p = self.down(lit * self.trans)
        return p + float(os.environ.get("PK_SCREEN_GLOW", 0.12)) * box_blur(p, max(1, p.shape[1] // 400))

    def light(self, cells, gain=1.0, status=None):
        """The screens' light; gain brightens the key screens and status panels alike.
        status: {"L"/"R": 64x128 picture} painted on the panels; None keeps the pass's."""
        st = (self.legends * self.status if status is None
              else self.paint_status(status)[..., None] * self.srgb)
        st = st * float(os.environ.get("PK_STATUS_GAIN", 1.0))
        return gain * (st + self.paint(cells)[..., None] * self.rgb) + self.spill


# the note keys of the MIDI layer (keymap _ML) at the default octave: C4..F5, as promo_prep.py
MIDI_KEY = {60: "2,1", 61: "1,2", 62: "2,2", 63: "1,3", 64: "2,3", 65: "2,4", 66: "1,5", 67: "2,5",
            68: "6,2", 69: "7,2", 70: "6,3", 71: "7,3", 72: "7,4", 73: "6,5", 74: "7,5", 75: "6,6",
            76: "7,6", 77: "7,7"}


def midi_presses(notes_json, hands=("upper",), top_only=True, min_s=0.12):
    """[(t0, t1, key label)] of the played notes (perform_clair.py's notes list), each folded
    into the default octave's C4..F5 keys; with top_only only the highest note of each onset
    (the melody)."""
    import json
    notes = [n for n in json.load(open(notes_json))["notes"] if n["hand"] in hands]
    if top_only:
        by = {}
        for n in notes:
            k = round(n["t0"], 2)
            if k not in by or n["note"] > by[k]["note"]:
                by[k] = n
        notes = sorted(by.values(), key=lambda n: n["t0"])
    out = []
    for n in notes:
        p = n["note"]
        while p > 77:
            p -= 12
        while p < 60:
            p += 12
        out.append((n["t0"], max(n["t1"], n["t0"] + min_s), MIDI_KEY[p]))
    return out


if __name__ == "__main__":
    # fire_light.py <passes> <out.mp4> [seconds] [fps]; PK_MAPS=<uv/id dir> paints the screens,
    # PK_MIDI=<clair_notes.json> shows the MIDI layer playing the melody
    passes, out = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 8
    fps = int(sys.argv[4]) if len(sys.argv) > 4 else 30
    fl = FireLight(passes, led_gain=float(os.environ.get("PK_LED_GAIN", 4.0)))
    scr, presses, cells = None, [], None
    if os.environ.get("PK_MAPS"):
        scr = Screens(os.environ["PK_MAPS"], fl.p["legends"])
        print("screen colour", scr.rgb)
    if os.environ.get("PK_MIDI"):
        cells = atlas_cells("promo/screens_layer8")
        presses = midi_presses(os.environ["PK_MIDI"])
    fx, fx_t0 = None, float(os.environ.get("PK_FX_START", 0))
    if os.environ.get("PK_FX"):                 # a screen effect (screen_fx_sim): snow, stars, ...
        import screen_fx_sim
        _name = os.environ["PK_FX"]
        _spec = json.loads(_name) if _name.startswith("{") else screen_fx_sim.preset(_name)
        fx = screen_fx_sim.ScreenFx(_spec, now_ms=4242)
        fx_frames = 0
        cells = cells or atlas_cells("promo/screens_layer1")
    h, w = fl.base.shape[:2]
    crop = [int(v) for v in os.environ["PK_CROP"].split(",")] if os.environ.get("PK_CROP") else None
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "18", out], stdin=subprocess.PIPE)
    for n in range(int(secs * fps)):
        t = n / fps
        if scr is not None and cells is not None:
            down = {lab for t0, t1, lab in presses if t0 <= t < t1}
            pic = {lab: (~c if lab in down else c) for lab, c in cells.items()}
            if fx is not None and t >= fx_t0:
                while fx_frames * fx.frame_ms / 1000 <= t - fx_t0:
                    fx.step()
                    fx_frames += 1
                for lab, (ink, halo) in fx.by_label().items():
                    if lab in pic:
                        pic[lab] = (pic[lab] & ~halo) | ink
            fl.legends_light = scr.light(pic, float(os.environ.get("PK_SCREEN_GAIN", 1.0)))
        img = (fl.frame(t) * 255 + 0.5).astype(np.uint8)
        if crop:
            from PIL import Image
            img = np.asarray(Image.fromarray(img[crop[1]:crop[3], crop[0]:crop[2]]).resize((w, h), Image.LANCZOS))
        ff.stdin.write(img.tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"{out}: {int(secs * fps)} frames, {len(fl.pts)} keys matched")
