"""Key travel for the second promo: a held key is taken from a render where it IS held.

promo2/scripts/press_views.sh renders the board view four more times, each with a quarter
of the keys held 3.5 mm down (by row and column parity, so a held key's eight neighbours
are all up). build() cuts, per key, a patch around it out of its class's render: the five
light-group passes, the key's screen in both renders (uv/id maps, to repaint the inverted
picture where the held screen now is), and a soft mask of where the held render differs
from the base one. Presses.apply() blends the patches into a frame in linear light, with
the same light terms as the frame (fire flicker, per-key RGB colour, the screens).

Build once, with Blender's Python (OpenImageIO):
    press_patches.py <base view> <base maps> <press dir with P00 P01 P10 P11> <out.npz>
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import fire_light as F  # noqa: E402

GROUPS = ("studio", "floor", "fire0", "leds", "legends")


def _cls(lab):
    return "".join(str(int(v) % 2) for v in lab.split(","))


def _screen_crop(seen, raw, px, py, trans, ci, ys, xs):
    m = seen[ys, xs] & (raw[ys, xs] == ci)
    return (np.where(m, px[ys, xs], 0).astype(np.uint8), np.where(m, py[ys, xs], 0).astype(np.uint8),
            np.where(m, trans[ys, xs], 0).astype(np.float16))


def build(base, base_maps, press_dir, out):
    cells = F.screen_cells()
    bp = {g: F.read(base, "Combined_" + g) for g in GROUPS}
    s_base = sum(bp.values())
    h, w = s_base.shape[:2]
    pitch = w / 26.0
    b_idx = F.screen_index(*F.read_maps(base_maps))
    ss = b_idx[0].shape[1] // w
    data = {"ss": np.array(ss), "w": np.array(w)}
    for cls in ("00", "01", "10", "11"):
        d = os.path.join(press_dir, "P" + cls)
        vp = {g: F.read(d, "Combined_" + g) for g in GROUPS}
        s_var = sum(vp.values())
        v_idx = F.screen_index(*F.read_maps(os.path.join(d, "M")))
        for ci, lab in enumerate(cells):
            if _cls(lab) != cls:
                continue
            ys_, xs_ = np.nonzero(b_idx[0] & (b_idx[1] == ci))
            if not len(ys_):
                continue
            cx, cy = xs_.mean() / ss, ys_.mean() / ss
            x0, x1 = int(max(0, cx - 0.8 * pitch)), int(min(w, cx + 0.8 * pitch))
            y0, y1 = int(max(0, cy - 0.8 * pitch)), int(min(h, cy + 0.9 * pitch))
            sl = (slice(y0, y1), slice(x0, x1))
            # where the held render differs: above the render noise, grown and softened
            dd = np.abs(s_var[sl] - s_base[sl]).sum(2)
            a = 3 * float(np.median(dd)) + 1e-4
            m = np.clip((dd - a) / a, 0, 1)
            m = np.clip(F.box_blur(m, 4) * 3, 0, 1)
            m = np.clip(F.box_blur(m, 6) * 2, 0, 1)
            # the whole cap, whatever the difference says: its top is dark in both renders,
            # and a hole there lets the base frame's screen (at the old place) show through
            ms = (slice(y0 * ss, y1 * ss), slice(x0 * ss, x1 * ss))
            scr = ((b_idx[0][ms] & (b_idx[1][ms] == ci)) | (v_idx[0][ms] & (v_idx[1][ms] == ci)))
            scr = scr.astype(np.float32)
            if ss > 1:
                scr = scr.reshape(scr.shape[0] // ss, ss, scr.shape[1] // ss, ss).mean((1, 3))
            cap = np.clip(F.box_blur(scr, int(0.22 * pitch)) * 4, 0, 1)
            m = np.maximum(m, cap)
            m = np.clip(F.box_blur(m, 8) * 1.6, 0, 1)        # close the small holes left
            yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
            edge = np.minimum.reduce([yy, xx, y1 - y0 - 1 - yy, x1 - x0 - 1 - xx]).astype(np.float32)
            m *= np.clip(edge / 12.0, 0, 1)
            ms = (slice(y0 * ss, y1 * ss), slice(x0 * ss, x1 * ss))
            key = lab + "|"
            data[key + "box"] = np.array([y0, y1, x0, x1])
            data[key + "mask"] = m.astype(np.float16)
            for g in GROUPS:
                data[key + g] = vp[g][sl].astype(np.float16)
            for tag, idx in (("b", b_idx), ("v", v_idx)):
                px, py, tr = _screen_crop(*idx, ci, *ms)
                data[key + tag + "px"], data[key + tag + "py"], data[key + tag + "tr"] = px, py, tr
            print(lab, "patch", (y1 - y0, x1 - x0), f"mask {m.mean():.2f}", flush=True)
        del vp, s_var, v_idx
    np.savez(out, **data)
    print(out, sum(1 for k in data if k.endswith("|box")), "keys")


class Presses:
    """The patches of build(), applied to a frame in linear light."""

    def __init__(self, npz, view_w=None):
        """view_w: the width of the view they go on; twice the patches' (the 4K build's
        7680 view, promo2_comp.py) repeats each patch pixel 2x2, enough for a key held
        a quarter second."""
        d = np.load(npz)
        self.ss = int(d["ss"])
        r = 1 if view_w is None else view_w // int(d["w"])
        self.glow_k = max(1, int(d["w"]) * r // 400)
        self.keys = {}
        for k in d.files:
            if k.endswith("|box"):
                lab = k[:-4]
                p = {n: d[lab + "|" + n] for n in ("box", "mask", *GROUPS,
                                                    "bpx", "bpy", "btr", "vpx", "vpy", "vtr")}
                if r > 1:
                    p = {n: (v * r if n == "box" else v.repeat(r, 0).repeat(r, 1)) for n, v in p.items()}
                p["mask"] = p["mask"].astype(np.float32)[..., None]
                for g in GROUPS:
                    p[g] = p[g].astype(np.float32)
                p["base"] = p["studio"] + p["floor"]
                for t in "bv":
                    p[t + "tr"] = p[t + "tr"].astype(np.float32)
                self.keys[lab] = p

    def _paint(self, px, py, tr, cell):
        lit = np.asarray(cell, np.float32)[py, px] * tr
        h, w = lit.shape[0] // self.ss, lit.shape[1] // self.ss
        p = lit[:h * self.ss, :w * self.ss].reshape(h, self.ss, w, self.ss).mean((1, 3))
        return p + float(os.environ.get("PK_SCREEN_GLOW", 0.12)) * F.box_blur(p, self.glow_k)

    def apply(self, lin, fl, pic, down, gain, rgb):
        """Blend the held keys `down` into lin (h, w, 3), in place. fl: the FireLight that
        made lin (its .last terms); pic: the screen pictures lin was painted with."""
        last = fl.last
        for lab in down:
            p = self.keys.get(lab)
            if p is None or lab not in pic:
                continue
            y0, y1, x0, x1 = (int(v) for v in p["box"])
            sl = (slice(y0, y1), slice(x0, x1))
            cell = pic[lab]
            leg = (last["leg"][sl]
                   + (gain * (self._paint(p["vpx"], p["vpy"], p["vtr"], cell)
                              - self._paint(p["bpx"], p["bpy"], p["btr"], cell)))[..., None] * rgb)
            held = (p["base"] + last["legends"] * leg + p["fire0"] * last["fire"]
                    + p["leds"] * last["colour"][sl] * fl.led_gain)
            m = p["mask"]
            lin[sl] = lin[sl] * (1 - m) + held * m


if __name__ == "__main__":
    build(*sys.argv[1:5])
