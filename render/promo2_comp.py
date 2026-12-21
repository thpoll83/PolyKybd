"""The second promo ("a quiet evening", Clair de lune, 2:00): every frame computed from one
fireside render of the board, the keyboard's own models and four desktop clips.

    blender-python promo2_comp.py <view> <maps> <assets.npz> <clips> <notes.json> <bed.wav> <out.mp4>
        PK_RANGE=a,b   only frames a..b-1 (a part; PK_JOBS=n runs n parts in parallel and joins them)
        PK_SCALE=s     output scale (0.5 for a quick look)

<view>     closeup_view.py PK_PASSES of the fireside look (look/final_view.sh): light groups
<maps>     its PK_MAP uv / id passes
<assets>   promo2/assets.py: legends at two sizes, macro keys, media keys, status panels, mark
<clips>    snow_chat, legend_size, macro_editor (promo2/scripts/rec_*) and greet_chat
           (promo2/chat/render_chat.js ... compact), .mp4
<notes>    audio/music/perform_clair.py's notes (the melody the MIDI layer plays)
<bed>      audio/music/make_bed_clair.sh (Clair de lune and the fire, 120 s)
PK_PRESSES=<npz>  promo2/press_patches.py's held-key patches: pressed keys go down

The scenes (seconds):
    0-34    the board by the fire on the MIDI layer: its keys play the melody (each played
            key held down and inverted), the Fireplace RGB effect burns, the status panels
            say MIDI / Fireplace
    34-39.6 snow_chat: the assistant calls screen_effect
    39.6-53 snow on every key (the call's spec, render/promo2/snow_spec.json), layer 1
    53-57.9 legend_size: Settings > Keyboard > Keycap Size > Large
    57.9-66.4 the legends grow from small to large (the snow's close shot)
    66.4-81.9 macro_editor: the five greeting macros go onto the number row in the real editor
    81.9-105.4 the board with the greeting keys; each is pressed in turn and greet_chat, over
            the top of the frame, sends that greeting in its language (the firmware's attention
            ring marks each press)
            (promo2/chat)
    105.4-118 one wide shot, slowly closer: the snow, from 109 fireworks (the host's preset)
            for the new year, from 111.5 every key: a garland, ENJOY THE / HOLIDAY SEASON on a
            swapping checker, stars and a snow blanket (promo2/greeting_board.py), fading to
            black from 116.5
    118-120 the end card: PolyKybd, polykybd.org
No captions: what happens is on the keys and in the windows.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fire_light as F  # noqa: E402
import screen_fx_sim as SFX  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "promo2"))
import greeting_board as GB  # noqa: E402
import focus_ring as FR  # noqa: E402

BLANK = np.zeros((40, 72), bool)

FPS, T = 30, 120.0
SCALE = float(os.environ.get("PK_SCALE", 1.0))
W, H = int(1920 * SCALE) // 2 * 2, int(1080 * SCALE) // 2 * 2
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


MACRO_KEYS = ["0,1", "0,2", "0,3", "0,4", "0,5"]   # the greetings, promo2/macro_keys.py


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Promo:
    def __init__(self, view, maps, assets, clips, notes):
        # the Fireplace effect at speed 200 (a step every 62 ms; the status panel's gauge
        # says the same, promo2/status_panels.py) and the room's fire light flickering deeper
        self.fl = F.FireLight(view, led_gain=float(os.environ.get("PK_LED_GAIN", 3.5)),
                              step_ms=F.fire_rgb.step_ms(int(os.environ.get("PK_FIRE_SPEED", 200))),
                              flicker_depth=float(os.environ.get("PK_FLICKER", 0.32)))
        self.sc = F.Screens(maps, self.fl.p["legends"])
        self.vh, self.vw = self.fl.base.shape[:2]
        self.gain = float(os.environ.get("PK_SCREEN_GAIN", 2.2))
        os.environ.setdefault("PK_SCREEN_GLOW", "0.22")
        os.environ.setdefault("PK_STATUS_GAIN", "0.7")       # the status panels a little dimmer than the keys
        d = np.load(assets)
        grp = {}
        for k in d.files:
            if "|" in k:
                g, lab = k.split("|", 1)
                grp.setdefault(g, {})[lab] = d[k]
        self.midi = F.atlas_cells("promo/screens_layer8")
        self.l1 = {**F.atlas_cells("promo/screens_layer1"), **grp["legend_s0"]}
        self.l1_big = {**self.l1, **grp["legend_s2"]}
        self.macro = grp["macro"]
        self.media = grp["media"]
        self.mark = d["mark"]
        self.end = (grp["end0"], grp["end1"])          # promo2/greeting_board.py, two phases
        self.end_plain = grp["endp"]                   # the message without the checker
        self.letter_keys = {key for key, _ch in GB.LETTERS}

        def png(name):
            return np.asarray(Image.open(os.path.join(HERE, "textures", "promo", name)).convert("L"), np.float32) / 255
        self.st_l8 = {"L": png("status_left_l8.png"), "R": d["status_r_l8"].astype(np.float32) / 255}
        self.st_l1 = {"L": png("status_left_l1_en-US.png"), "R": d["status_r_l1"].astype(np.float32) / 255}
        self.notes = F.midi_presses(notes)
        self.clips = clips
        # key centres in view pixels, for framing
        self.cen = {}
        for lab, m in self.sc.masks.items():
            ys, xs = np.nonzero(m)
            self.cen[lab] = (xs.mean() / self.sc.ss / self.vw, ys.mean() / self.sc.ss / self.vh)
        # PK_SNOW_SPEC: another spec file, or a host preset name (a preview of flake sets)
        ss = os.environ.get("PK_SNOW_SPEC", os.path.join(HERE, "promo2", "snow_spec.json"))
        self.snow_spec = json.load(open(ss)) if os.path.exists(ss) else SFX.preset(ss)
        # key travel: patches cut from the held-key renders (promo2/press_patches.py)
        pp = os.environ.get("PK_PRESSES")
        self.presses = None
        if pp:
            sys.path.insert(0, os.path.join(HERE, "promo2"))
            import press_patches
            self.presses = press_patches.Presses(pp, view_w=self.vw)

    # -- framing -------------------------------------------------------------------
    def around(self, labels, z):
        xs = [self.cen[l][0] for l in labels if l in self.cen]
        ys = [self.cen[l][1] for l in labels if l in self.cen]
        return (sum(xs) / len(xs), sum(ys) / len(ys), z)

    def crop(self, img, cam):
        cx, cy, z = cam
        w, h = self.vw / z, self.vh / z
        x0 = min(max(0.0, cx * self.vw - w / 2), self.vw - w)
        y0 = min(max(0.0, cy * self.vh - h / 2), self.vh - h)
        return img.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h))

    # -- the board -----------------------------------------------------------------
    def fx_at(self, spec, t0, t):
        """The effect's particles at time t, run from its start t0 (each worker gets the
        same particles for the same t)."""
        if t < t0:
            return None
        key = (json.dumps(spec, sort_keys=True), t0)
        fx, n = getattr(self, "_fx", (None, 0)) if getattr(self, "_fx_key", None) == key else (None, 0)
        if fx is None:
            fx, n = SFX.ScreenFx(spec, now_ms=int(t0 * 1000)), 0
        want = int((t - t0) * 1000 // fx.frame_ms)
        if want < n:
            fx, n = SFX.ScreenFx(spec, now_ms=int(t0 * 1000)), 0
        while n < want:
            fx.step()
            n += 1
        self._fx, self._fx_key = (fx, n), key
        return fx

    def board(self, t, cells, status, cam, fx=None, down=(), rgb_on=1.0):
        pic = {lab: (~c if lab in down else c) for lab, c in cells.items()}
        if fx is not None:
            for lab, (ink, halo) in fx.by_label().items():
                if lab in pic:
                    pic[lab] = (pic[lab] & ~halo) | ink
        self.fl.legends_light = self.sc.light(pic, self.gain, status=status)
        lin = self.fl.frame_lin(t, rgb_on=rgb_on)
        if down and self.presses is not None:
            self.presses.apply(lin, self.fl, pic, down, self.gain, self.sc.rgb)
        img = Image.fromarray((self.fl.vt(lin) * 255 + 0.5).astype(np.uint8))
        return self.crop(img, cam)

    # -- desktop clips ---------------------------------------------------------------
    def clip(self, name, ct, box=None, size=None):
        """Frame of clip `name` at its own time ct, optionally zoomed to box (x0, y0, x1, y1)
        in 1920x1080 units (a 3840x2160 clip, recorded with REC_SCALE=2, is read at its own
        size and the box scaled to it)."""
        path = os.path.join(self.clips, name + ".mp4")
        sizes = self.__dict__.setdefault("_clip_size", {})
        if name not in sizes:
            wh = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                                 "stream=width,height", "-of", "csv=p=0", path],
                                capture_output=True, text=True, check=True).stdout.split(",")
            sizes[name] = (int(wh[0]), int(wh[1]))
        cw, ch = sizes[name]
        k = cw / 1920
        b = tuple(v * k for v in (box or (0, 0, 1920, 1080)))
        cache = getattr(self, "_clip", None)
        n = int(round(ct * FPS))
        if cache is not None and cache[0] == name and n == cache[1] - 1 and cache[3] is not None:
            img = Image.fromarray(cache[3])            # the frame just read: a hold, no re-seek
            return img.resize(size or (W, H), Image.LANCZOS, box=b)
        if cache is None or cache[0] != name or n < cache[1]:
            if cache:
                cache[2].stdout.close()
                cache[2].kill()
            # half a frame early: "-ss 2.267" (frame 68 rounded up) starts at frame 69
            p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, (n - 0.5) / FPS):.4f}", "-i", path, "-f", "rawvideo",
                                  "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
            cache = [name, n, p, None]
        p = cache[2]
        while cache[1] <= n:
            buf = p.stdout.read(cw * ch * 3)
            if len(buf) < cw * ch * 3:
                break                                   # past its end: hold the last frame
            cache[3] = np.frombuffer(buf, np.uint8).reshape(ch, cw, 3)
            cache[1] += 1
        self._clip = cache
        img = Image.fromarray(cache[3])
        return img.resize(size or (W, H), Image.LANCZOS, box=b)

    # -- the end card ----------------------------------------------------------------
    def end_card(self, t):
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        f1 = ImageFont.truetype(FONT_B, int(96 * SCALE))
        f2 = ImageFont.truetype(FONT, int(44 * SCALE))
        a = ease(t / 0.6)
        for text, f, y in (("PolyKybd", f1, 0.43), ("polykybd.org", f2, 0.58)):
            w_ = d.textlength(text, font=f)
            d.text(((W - w_) / 2, H * y), text, font=f, fill=tuple(int(c * a) for c in (236, 226, 210)))
        return img

    # -- the chat above the board ----------------------------------------------------
    @property
    def chat_size(self):
        h = int(H * 0.44)                      # the compact chat window, 1100 x 500
        return (int(h * 1100 / 500), h)

    def overlay(self, img, win, a):
        """win (the chat window) over the top of img at opacity a, centred, with a soft
        shadow, so the board stays in view beneath it."""
        if a <= 0:
            return img
        w, h = win.size
        x, y = (W - w) // 2, int(H * 0.035)
        sh = getattr(self, "_shadow", None)
        if sh is None or sh.size != (W, H):
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).rounded_rectangle((x - 6, y + 4, x + w + 6, y + h + 14), radius=int(18 * SCALE),
                                                fill=170)
            sh = self._shadow = m.filter(ImageFilter.GaussianBlur(int(22 * SCALE) or 1))
        base = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, sh.point(lambda v: int(v * a)))
        top = base.crop((x, y, x + w, y + h))
        base.paste(Image.blend(top, win, a), (x, y))
        return base

    # -- the timeline ----------------------------------------------------------------
    def frame(self, t):
        if t < 34.0:                                   # 1: the MIDI layer plays
            down = {lab for t0, t1, lab in self.notes if t0 <= t < t1}
            z = 1.0 + 0.22 * ease((t - 4.0) / 28.0)
            img = self.board(t, self.midi, self.st_l8, (0.5, 0.47, z), down=down)
            return fade(img, ease(t / 2.5))
        if t < 39.6:                                   # 2: the assistant, at its scale from the start
            ct = t - 34.0
            return self.clip("snow_chat", ct, zoom_box((260, 300, 1514, 786), 1.0, 1.25))
        snow = self.snow_spec
        snow_t0 = 39.0                                 # the call lands while the chat shows
        close = self.around([f"{r},{c}" for r in range(4) for c in range(7)], 3.2)   # the left half's block
        if t < 53.0:                                   # 3: it snows
            u = (t - 39.6) / 13.4
            cam = lerp_cam((0.5, 0.47, 1.15), close, ease(u * 1.3))
            return self.board(t, self.l1, self.st_l1, cam, fx=self.fx_at(snow, snow_t0, t))
        if t < 57.9:                                   # 4: Settings, Keycap Size (scrolled by 2.3 s)
            ct = t - 53.0
            return self.clip("legend_size", ct, zoom_box((600, 460, 1540, 860), ease((ct - 1.3) / 1.0), 1.5))
        if t < 66.4:                                   # 5: the legends grow, seen as the snow was
            cells = self.l1_big if t >= 59.1 else self.l1
            return self.board(t, cells, self.st_l1, close, fx=self.fx_at(snow, snow_t0, t))
        if t < 81.9:                                   # 6: the greetings go onto the number row,
            ct = t - 66.4                              # all five as they happen (from 0.8 s of the take)
            return self.clip("macro_editor", 0.8 + ct, zoom_box((110, 40, 1810, 1030), ease(ct / 1.0), 1.12))
        cells = {**self.l1_big, **self.macro}
        if t < 105.4:                                  # 7: each greeting key pressed, its chat above
            k, u = int((t - 81.9) // 4.7), (t - 81.9) % 4.7
            cx, cy, _ = self.around(MACRO_KEYS, 2.2)
            cam = (cx + 0.02, cy - 0.09, 2.2)          # the number row in the lower half
            down = {MACRO_KEYS[k]} if 0.3 <= u < 0.55 else set()
            ring = FR.ink(MACRO_KEYS[k], (u - 0.3) * 1000) if u >= 0.3 else {}   # the attention ring
            pic = {lab: (c | ring[lab] if lab in ring else c) for lab, c in cells.items()}
            img = self.board(t, pic, self.st_l1, cam, fx=self.fx_at(snow, snow_t0, t), down=down)
            ct = k * 3.4 + min(max(u - 0.3, 0.0), 3.35)   # from the press; holds on its last frame
            a = 0.9 * ease((t - 81.9) / 0.4) * (1 - ease((t - 105.0) / 0.4))
            return self.overlay(img, self.clip("greet_chat", ct, (410, 90, 1510, 590), self.chat_size), a)
        if t < 118.0:                                  # 8: one wide shot to the end: the snow,
            z = 1.0 + 0.08 * ease((t - 105.4) / 12.6) + 0.07 * ease((t - 111.5) / 3.0)
            cam = (0.5, 0.47, z)                       # fireworks, then the board (a bit closer)
            fx = None                                  # wishes everyone happy holidays
            if t < 109.0:
                fx = self.fx_at(snow, snow_t0, t)
            elif t < 111.5:
                fx = self.fx_at(SFX.preset("fireworks"), 109.0, t)
            else:                                      # every screen, 3,1 and 4,3 included: the
                if t < 112.8:                          # message at once, plain; then the checker
                    end = self.end_plain               # swapping every second
                else:
                    end = self.end[int((t - 112.8) / 1.0) % 2]
                cells = {lab: end.get(lab, BLANK) for lab in self.sc.masks}
            img = self.board(t, cells, self.st_l1, cam, fx=fx)
            return fade(img, 1.0 - ease((t - 116.5) / 1.5))   # to black, then the end card
        return self.end_card(t - 118.0)


def fade(img, a):
    if a >= 1.0:
        return img
    return Image.fromarray((np.asarray(img, np.float32) * a).astype(np.uint8))


def lerp_cam(a, b, u):
    return tuple(x + (y - x) * u for x, y in zip(a, b))


def zoom_box(box, u, z):
    """The 1920x1080 frame eased towards a box around `box`'s centre, z times closer."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    w, h = 1920 / (1 + (z - 1) * u), 1080 / (1 + (z - 1) * u)
    x0 = min(max(0.0, cx - w / 2), 1920 - w)
    y0 = min(max(0.0, cy - h / 2), 1080 - h)
    return (x0, y0, x0 + w, y0 + h)


def run_range(args, a, b, out):
    pr = Promo(*args[:5])
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                           "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for n in range(a, b):
        ff.stdin.write(np.asarray(pr.frame(n / FPS).convert("RGB")).tobytes())
        if n % 60 == 0:
            print(f"frame {n} ({n / FPS:.1f} s)", flush=True)
    ff.stdin.close()
    ff.wait()


def main():
    args = sys.argv[1:]
    view, maps, assets, clips, notes, bed, out = args
    nf = int(T * FPS)
    if os.environ.get("PK_RANGE"):
        a, b = (int(v) for v in os.environ["PK_RANGE"].split(","))
        run_range(args, a, b, out)
        return
    jobs = int(os.environ.get("PK_JOBS", 4))
    cuts = [nf * k // jobs for k in range(jobs + 1)]
    parts = [f"{out}.part{k}.mp4" for k in range(jobs)]
    procs = [subprocess.Popen([sys.executable, __file__, *args[:-1], parts[k]],
                              env={**os.environ, "PK_RANGE": f"{cuts[k]},{cuts[k + 1]}"})
             for k in range(jobs)]
    for p in procs:
        p.wait()
    lst = out + ".parts.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", bed,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out],
                   check=True)
    print(out)


if __name__ == "__main__":
    main()
