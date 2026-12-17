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
    return np.array(pts, np.float32)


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


def key_weights(shape, pts, sigma):
    """Per pixel, the normalised Gaussian weight of each key: (n, h, w), float16."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ws = np.stack([np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2)) for x, y in pts])
    ws /= ws.sum(0, keepdims=True) + 1e-6
    return ws.astype(np.float16)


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
    def __init__(self, passes, fire_gain=1.0, led_gain=1.0, val=255, step_ms=None):
        self.p = {g: read(passes, "Combined_" + g) for g in ("studio", "floor", "fire0", "leds", "legends")}
        self.base = self.p["studio"] + self.p["floor"]
        self.pts = blobs(self.p["leds"])
        self.led_of = match_leds(self.pts)
        pitch = self.p["leds"].shape[1] / 26.0
        self.w = key_weights(self.p["leds"].shape[:2], self.pts, 0.45 * pitch)
        self.vt = ViewTransform()
        self.flicker = Flicker()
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

    def frame(self, t, rgb_on=1.0, fire_on=1.0, legends=1.0):
        cols = self.led_rgb(t) * rgb_on
        colour = np.tensordot(cols.T, self.w.astype(np.float32), axes=(1, 0)).transpose(1, 2, 0)
        leg = self.legends_light if self.legends_light is not None else self.p["legends"]
        lin = (self.base + legends * leg
               + self.p["fire0"] * (self.fire_gain * fire_on * self.flicker(t))
               + self.p["leds"] * colour * self.led_gain)
        return self.vt(lin)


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


class Screens:
    """The keycap screens painted per frame from closeup_view.py's PK_MAP=uv / id passes
    (twice the view's size), in linear light: each key's 72x40 picture through the uv map,
    times a colour fitted so that painting the atlas the passes were rendered with
    reproduces their legends pass. The status panels keep the legends pass."""

    def __init__(self, maps, legends, fit_atlas="promo/screens_layer1"):
        import json
        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, here)
        import keymatch
        kle = os.environ.get("PK_KLE", os.path.join(here, "..", "..", "PolyKybdHost", "polyhost", "res",
                                                    "polykybd-split72.json"))
        cells = sorted(keymatch.code_atlas(json.load(open(os.path.join(here, "textures", "screens_layer0.json"),
                                                          encoding="utf-8")), kle))
        uv = np.asarray(oiio.ImageBuf(os.path.join(maps, "uv.exr")).get_pixels(oiio.FLOAT))[..., :3]
        idm = np.asarray(oiio.ImageBuf(os.path.join(maps, "id.exr")).get_pixels(oiio.FLOAT))[..., :3]
        H, W = legends.shape[:2]
        self.ss = uv.shape[1] // W
        seen = idm[..., 2] > 0.05
        raw = np.floor(idm[..., 0] / np.maximum(idm[..., 2], 1e-6) * 128).astype(int)
        self.px = np.clip(np.floor(uv[..., 0] / np.maximum(uv[..., 2], 1e-6) * 72), 0, 71).astype(np.int16)
        self.py = np.clip(np.floor(uv[..., 1] / np.maximum(uv[..., 2], 1e-6) * 40), 0, 39).astype(np.int16)
        self.trans = np.where(seen, uv[..., 2], 0).astype(np.float32)
        self.masks = {}
        for ci, lab in enumerate(cells):
            m = seen & (raw == ci)
            if m.any():
                self.masks[lab] = m
        st = (seen & (raw >= 126)).astype(np.float32)
        self.status = self.down(st)[..., None]
        self.legends = legends
        ref = self.paint(atlas_cells(fit_atlas))
        keys = (self.status[..., 0] < 0.01)
        k = [(legends[..., c] * ref * keys).sum() / max((ref * ref * keys).sum(), 1e-9) for c in range(3)]
        self.rgb = np.array(k, np.float32)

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

    def light(self, cells, gain=1.0):
        """The screens' light; gain brightens the key screens and status panels alike."""
        return gain * (self.legends * self.status + self.paint(cells)[..., None] * self.rgb)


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
