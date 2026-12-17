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
    fire_light.py <passes dir> <out.mp4> [seconds] [fps]
"""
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
        lin = (self.base + legends * self.p["legends"]
               + self.p["fire0"] * (self.fire_gain * fire_on * self.flicker(t))
               + self.p["leds"] * colour * self.led_gain)
        return self.vt(lin)


if __name__ == "__main__":
    passes, out = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 8
    fps = int(sys.argv[4]) if len(sys.argv) > 4 else 30
    fl = FireLight(passes, led_gain=float(os.environ.get("PK_LED_GAIN", 6.0)))
    h, w = fl.base.shape[:2]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "18", out], stdin=subprocess.PIPE)
    for n in range(int(secs * fps)):
        ff.stdin.write((fl.frame(n / fps) * 255 + 0.5).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"{out}: {int(secs * fps)} frames, {len(fl.pts)} keys matched")
