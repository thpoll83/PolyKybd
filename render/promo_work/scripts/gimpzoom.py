"""GIMP close zooms from 2x screenshots (g2/s0..s3: Crop, Paintbrush, Airbrush, Ink active)."""
import math, os, subprocess, sys
from PIL import Image
D = os.path.dirname(os.path.abspath(__file__))
FPS, OW, OH = 30, 1920, 1080
S = [Image.open(f"{D}/g2/s{i}.png" if os.path.exists(f"{D}/g2/s{i}.png") else f"{D}/g2/s{i}.jpg").convert("RGB") for i in range(4)]
ICON = {"P": (927, 990), "A": (858, 1047), "K": (927, 1047)}
CLOSE = 400                        # crop width in 2x pixels: about six icons across
FULL = (1920, 1080, 3840)          # the whole desktop, as the 1x clips show it


def smoother(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def frame(img, cx, cy, w):
    h = w * 9 / 16
    cx = min(max(cx, w / 2), img.width - w / 2); cy = min(max(cy, h / 2), img.height - h / 2)
    return img.resize((OW, OH), Image.LANCZOS, box=(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))


def close(k):  # the toolbox from its left edge, the icon's row in the middle
    x, y = ICON[k]
    # the comp's screen angle shows the clip's point (0.464, 0.489) at the frame centre
    return (x + (0.5 - 0.4636) * CLOSE, y + (0.5 - 0.4891) * CLOSE * 9 / 16, CLOSE)


def zoom(a, b, s, p=None):  # width in log space; p (the icon) slides linearly across the frame
    if p is not None:
        w = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * s)
        ra = ((p[0] - a[0]) / a[2], (p[1] - a[1]) / a[2]); rb = ((p[0] - b[0]) / b[2], (p[1] - b[1]) / b[2])
        r = (ra[0] + (rb[0] - ra[0]) * s, ra[1] + (rb[1] - ra[1]) * s)
        return (p[0] - r[0] * w, p[1] - r[1] * w, w)
    return (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * s))


def whip(ka, kb, s):  # a fast slide: the screen leaves to the left, the next view comes in from the right
    a, b = close(ka), close(kb)
    off = 1.6 * CLOSE
    if s < 0.5:
        u = (s * 2) ** 2                       # speeds up
        return (a[0] + u * off, a[1], a[2])
    u = 1 - (1 - (s - 0.5) * 2) ** 2           # slows down
    return (b[0] - (1 - u) * off, b[1], b[2])


def write(name, frames):
    out = f"{D}/slots/{name}.mp4"
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    import numpy as np
    for img, cam in frames:
        if isinstance(cam, list):              # sub-frames: motion blur
            acc = sum(np.asarray(frame(img, *c), np.float32) for c in cam) / len(cam)
            p.stdin.write(acc.astype(np.uint8).tobytes())
        else:
            p.stdin.write(frame(img, *cam).tobytes())
    p.stdin.close(); p.wait(); print("wrote", out, len(frames))


def seg(img, secs, f):
    n = int(round(secs * FPS))
    return [(img, f(i / max(n - 1, 1))) for i in range(n)]


HOLD = lambda c: (lambda s: c)
# 1: the whole window, straight in to the Paintbrush (Crop still active)
write("gimp_z_P", seg(S[0], 0.2, HOLD(FULL)) + seg(S[0], 0.8, lambda s: zoom(FULL, close("P"), smoother(s), ICON["P"]))
      + seg(S[0], 0.5, HOLD(close("P"))))
# kept for later: the slide between tools (gimp_z_P_A, gimp_z_A_K), not used in the cut now
if os.environ.get("GZ_SLIDE"):
    for name, img, a, b in (("gimp_z_P_A", S[1], "P", "A"), ("gimp_z_A_K", S[2], "A", "K")):
        write(name, seg(img, 1.1, HOLD(close(a))) + [(img, [whip(a, b, (i + j / 24) / 12) for j in range(24)]) for i in range(12)]
              + seg(img, 0.5, HOLD(close(b))))
# after each key: the icon inactive for a moment, then active
write("gimp_on_P", seg(S[0], 0.25, HOLD(close("P"))) + seg(S[1], 1.25, HOLD(close("P"))))
write("gimp_on_A", seg(S[1], 0.25, HOLD(close("A"))) + seg(S[2], 0.75, HOLD(close("A"))))
# two tools in the cut (Paintbrush, then Ink): Ink follows the Paintbrush state
write("gimp_on_K_end", seg(S[1], 0.25, HOLD(close("K"))) + seg(S[3], 0.85, HOLD(close("K")))
      + seg(S[3], 0.65, lambda s: zoom(close("K"), FULL, smoother(s), ICON["K"])))
