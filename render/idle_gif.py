"""The Idle page's night close-up as a loop: the legends, their fade, the Eden screensaver, wake.

    <blender dir>/4.1/python/bin/python3.11 render/idle_gif.py <pass dir> <out.gif|out.mp4> [fps] [width]

<pass dir> holds closeup_view.py's renders of one camera: lit.png (the legends at the
still's strength), off.png (the same with PK_STRENGTH=0: every legend dark), the
screen maps uv.exr / id.exr (PK_MAP, twice the size) and, optional, dark.png (off.png
with the RGB lights off too: PK_EMIT=0 PK_GLOW=0 PK_LED=0). Each frame is built in 2D:

- the legends' light is lit - off; the firmware fades it out (idle_fade_tick) and a key
  press brings it back at once, so the frame is off + level * (lit - off);
- with dark.png, the RGB lights (off - dark) fade with the legends down to PK_RGB_FLOOR
  of their light and come back on wake;
- the Eden screensaver (sa_render_idle_frame) is PolyKybdHost's tools/fw_anim_sim.py with
  idle set, drawn into every display through the uv and id maps with the OLED pixel grid
  (PK_FILL of each pixel's pitch lit), averaged down 2x2, in the legends' own colour (read
  off lit - off) at the dim EDEN level, plus a faint bloom.

The timeline (seconds, LOOP long): the legends until FADE_AT, a fade of FADE_S, dark
until EDEN_AT, Eden until WAKE_AT, then the legends again to the end, so the loop's seam
is the moment the board is woken.
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import OpenImageIO as oiio
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "PolyKybdHost", "tools"))
import keymatch  # noqa: E402
from fw_anim_sim import FwSim, mp_to_half_idx  # noqa: E402

LOOP, FADE_AT, FADE_S, EDEN_AT, WAKE_AT = 15.0, 2.5, 2.0, 4.6, 14.3
EDEN = float(os.environ.get("PK_EDEN_LEVEL", 1.6))   # the idle glow, a share of the legends' level
FILL = float(os.environ.get("PK_FILL", 0.70))         # the OLED pixel grid, as PK_RASTER in the still
BLOOM = float(os.environ.get("PK_BLOOM_GAIN", 0.5))
RGB_FLOOR = float(os.environ.get("PK_RGB_FLOOR", 0.15))  # the RGB lights' share left when idle
FW = os.path.join(HERE, "..", "..", "qmk_firmware", "keyboards", "polykybd", "features", "anim")
KLE = os.path.join(HERE, "..", "..", "PolyKybdHost", "polyhost", "res", "polykybd-split72.json")


def png(path):
    return np.asarray(Image.open(path).convert("RGB"), np.float32) / 255.0


def exr(path):
    return np.asarray(oiio.ImageBuf(path).get_pixels(oiio.FLOAT))[..., :3]


def blur(a, r):
    for axis in (0, 1):
        for _ in range(3):
            pad = [(0, 0)] * a.ndim
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
            hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
            lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
            a = (hi - lo) / (2 * r + 1)
    return a


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def main():
    d, out = sys.argv[1], sys.argv[2]
    fps = int(sys.argv[3]) if len(sys.argv) > 3 else 15
    width = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    lit, off = png(os.path.join(d, "lit.png")), png(os.path.join(d, "off.png"))
    dark_path = os.path.join(d, "dark.png")
    dark = png(dark_path) if os.path.exists(dark_path) else off
    uv, idm = exr(os.path.join(d, "uv.exr")), exr(os.path.join(d, "id.exr"))
    H, W = lit.shape[:2]
    assert uv.shape[:2] == (2 * H, 2 * W), (uv.shape, lit.shape)
    legend = lit - off
    # the legends' own colour: the brightest tenth of the pixels the legends light
    lum = legend.sum(2)
    sel = lum > np.percentile(lum[lum > 0.02], 90)
    colour = legend[sel].mean(0) / max(legend[sel].mean(0).max(), 1e-6)
    print("legend colour", np.round(colour, 3))

    # every map pixel: which key, where on its 72 x 40 display
    ref = json.load(open(os.path.join(HERE, "textures", "screens_layer0.json"), encoding="utf-8"))
    labels = sorted(keymatch.code_atlas(ref, KLE))
    on = idm[..., 2] > 0.5
    cell = np.clip((idm[..., 0] * 128).astype(int), 0, len(labels) - 1)
    u, v = uv[..., 0], uv[..., 1]
    px, py = np.clip((u * 72).astype(int), 0, 71), np.clip((v * 40).astype(int), 0, 39)
    fu, fv = u * 72 - np.floor(u * 72), v * 40 - np.floor(v * 40)
    grid = (np.abs(fu - 0.5) < FILL / 2) & (np.abs(fv - 0.5) < FILL / 2)
    half_idx = mp_to_half_idx()
    keys = {}
    for n in np.unique(cell[on]):
        hx = half_idx.get(labels[n])
        if hx is not None:
            keys[n] = (hx, on & (cell == n))
    print(len(keys), "key displays in view")
    sim = FwSim(os.path.join(FW, "startup_anim.c"), os.path.join(FW, "startup_anim_geom.h"))
    sim.idle = True

    def eden(ms):
        e = np.zeros((2 * H, 2 * W), np.float32)
        for (hx, m) in keys.values():
            b = sim.panel(hx[0], hx[1], ms)
            if b is None:
                continue
            b = np.asarray(b, bool)
            e[m] = b[py[m], px[m]] & grid[m]
        return e.reshape(H, 2, W, 2).mean((1, 3))

    with tempfile.TemporaryDirectory() as tmp:     # the frames go when the export ends, either way
        encode(tmp, out, fps, render_frames(tmp, fps, width, off, dark, legend, colour, eden, H, W))


def render_frames(tmp, fps, width, off, dark, legend, colour, eden, H, W):
    """Write the loop's frames as PNGs into tmp; return how many. A resized frame keeps
    both sides even: libx264 with yuv420p refuses an odd width or height."""
    n_frames = int(round(LOOP * fps))
    for f in range(n_frames):
        t = f / fps
        if t < FADE_AT or t >= WAKE_AT:
            level = 1.0
        else:
            level = 1.0 - smooth((t - FADE_AT) / FADE_S)
        img = dark + (RGB_FLOOR + (1 - RGB_FLOOR) * level) * (off - dark) + level * legend
        if EDEN_AT <= t < WAKE_AT:
            ramp = smooth((t - EDEN_AT) / 0.4)
            e = eden(int((t - EDEN_AT) * 1000)) * EDEN * ramp
            glow = blur(e, 6) * BLOOM
            img = img + (e + glow)[..., None] * colour[None, None, :]
        frame = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
        if width:
            frame = frame.resize((width // 2 * 2, round(H * width / W / 2) * 2), Image.LANCZOS)
        frame.save(os.path.join(tmp, f"{f:04d}.png"))
    return n_frames


def encode(tmp, out, fps, n_frames):
    src = ["-framerate", str(fps), "-i", os.path.join(tmp, "%04d.png")]
    if out.endswith(".gif"):
        pal = os.path.join(tmp, "pal.png")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-vf", "palettegen=stats_mode=full", pal], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-i", pal, "-lavfi",
                        "paletteuse=dither=sierra2_4a", "-loop", "0", out], check=True)
    else:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-c:v", "libx264", "-crf", "16",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True)
    print("wrote", out, n_frames, "frames")


if __name__ == "__main__":
    main()
