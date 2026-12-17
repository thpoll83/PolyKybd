"""The firmware's screen effects (qmk_firmware keyboards/polykybd/features/anim/screen_fx.c,
cmd 52) in Python, step for step: snow, stars and fireworks over the keycaps for the
second promo, as the board draws them for an MCP `screen_effect` call.

    fx = ScreenFx(preset("snow"), now_ms=12345)
    fx.step()                                    # one frame (every frame_ms)
    ink, halo = fx.key_masks("L", 9)             # 40x72 bool masks of key slot 9
    picture = (legend & ~halo) | ink

The request comes from PolyKybdHost's own encoder (polyhost/services/screen_fx.py), so a
preset means what the host sends. The board geometry is the firmware's generated
startup_anim_geom.h. C integer semantics are kept: division and % truncate towards 0,
>> is an arithmetic shift, int8 speeds clamp. EPX-smoothed sprites are not modelled.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.path.join(HERE, "..", "..", "PolyKybdHost")
FW = os.environ.get("PK_QMK", os.path.join(HERE, "..", "..", "qmk_firmware", "keyboards", "polykybd"))
sys.path.insert(0, HOST)
from polyhost.services import screen_fx as host_fx  # noqa: E402

SW, SH = 72, 40
FX_MARGIN = 12
SPAWNS = host_fx.SPAWNS
M32 = 0xFFFFFFFF


def tdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def tmod(a, b):
    return a - b * tdiv(a, b)


def preset(name):
    return host_fx.preset(name)


def _geometry():
    src = open(os.path.join(FW, "features", "anim", "startup_anim_geom.h"), encoding="utf-8").read()
    def arr(name):
        body = re.search(name + r"\[\d+\]\s*=\s*\{(.*?)\};", src, re.S).group(1)
        return body
    geom = {}
    for side, name in (("L", "SA_GEOM_LEFT"), ("R", "SA_GEOM_RIGHT")):
        geom[side] = [tuple(int(v) for v in m) for m in re.findall(r"\{(-?\d+),(-?\d+),(\d+),(\d+)\}", arr(name))]
    sin = [int(v) for v in re.findall(r"\d+", arr("SA_SIN"))]
    board_h = int(re.search(r"#define SA_BOARD_H (\d+)", src).group(1))
    return geom, sin, board_h


GEOM, SA_SIN, BOARD_H = _geometry()


def key_geom(side, i):
    cx, cy, ang, valid = GEOM[side][i]
    if not valid:
        return None
    return {"cx": cx, "cy": cy, "rot": ang != 0,
            "cos": SA_SIN[(ang + 64) & 255] - 128, "sin": SA_SIN[ang & 255] - 128}


def disp_label(side, i):
    """The matrix label "r,c" of display slot i (fw_anim_sim.disp_mp)."""
    dr, dc = divmod(i, 8)
    left = side == "L"
    mr = dr if left else dr + 5
    mc = dc if left else (dc + 1 if dr < 4 else dc)
    return f"{mr},{mc}"


def drift(d, period, age):
    if d == 0 or period == 0:
        return 0
    t = age % period
    half = period // 2
    tri = t if t <= half else period - t
    return tdiv(tri * 2 * d, half if half else 1) - d


def _s8(b):
    return b - 256 if b > 127 else b


class Request:
    def __init__(self, spec, seconds=60):
        p = host_fx.encode(spec, seconds)
        (self.op, self.count, self.n_sprites, vx, vy, self.jitter, self.drift, self.period,
         spawn, self.life, self.flags, self.gravity) = p[:12]
        self.vx, self.vy = _s8(vx), _s8(vy)
        self.spawn = SPAWNS[spawn]
        self.frame_ms = p[14] | p[15] << 8
        self.sprites = [p[16 + 8 * n:24 + 8 * n] for n in range(self.n_sprites)]
        if self.flags & host_fx.FLAG_EPX:
            raise NotImplementedError("EPX sprites are not modelled")


class Half:
    def __init__(self, side, req, rng):
        self.side, self.r, self.rng = side, req, rng
        keys = [key_geom(side, i) for i in range(len(GEOM[side]))]
        self.keys = keys
        xs = [g["cx"] for g in keys if g]
        self.x0, self.x1, self.h = min(xs) - 40, max(xs) + 40, BOARD_H
        f = req.flags
        doubled = f & 0xF0
        self.half_px = 4 if not doubled else (16 if f & host_fx.FLAG_QUAD else 8)
        self.p = [dict(x=0, y=0, vx=0, vy=0, look=0, age=0) for _ in range(req.count)]
        if self.burst:
            self.new_burst()
        else:
            for q in self.p:
                self.respawn(q, True)

    # -- the firmware's helpers ------------------------------------------------------
    def rnd(self):
        x = self.rng
        x ^= (x << 13) & M32
        x ^= x >> 17
        x ^= (x << 5) & M32
        self.rng = x
        return x

    def rnd_in(self, lo, hi):
        return lo + self.rnd() % (hi - lo if hi > lo else 1)

    def with_jitter(self, v):
        if v == 0 or self.r.jitter == 0:
            return v
        r = self.rnd() % (self.r.jitter + 1)
        w = v + r if v > 0 else v - r
        return max(-127, min(127, w))

    @property
    def per_key(self):
        return bool(self.r.flags & host_fx.FLAG_PER_KEY)

    @property
    def burst(self):
        return self.r.spawn == "burst"

    @property
    def cell_w(self):
        return SW + 2 * self.half_px

    @property
    def cell_h(self):
        return SH + 2 * self.half_px

    def respawn(self, p, fill):
        x, y = self.rnd_in(self.x0, self.x1), self.rnd_in(0, self.h)
        if self.per_key:
            x, y = self.rnd_in(0, self.cell_w), self.rnd_in(0, self.cell_h)
        elif not fill:
            s = self.r.spawn
            if s == "top":
                y = -8 - self.rnd_in(0, 60)
            elif s == "bottom":
                y = self.h + 8 + (0 if self.r.gravity else self.rnd_in(0, 60))
            elif s == "left":
                x = self.x0 - 8 - self.rnd_in(0, 60)
            elif s == "right":
                x = self.x1 + 8 + self.rnd_in(0, 60)
        p["x"], p["y"] = 4 * x, 4 * y
        p["vx"], p["vy"] = self.with_jitter(self.r.vx), self.with_jitter(self.r.vy)
        phase = self.rnd() % self.r.period if self.r.period else 0
        p["look"] = (self.rnd() % self.r.n_sprites) | (phase << 2)
        p["age"] = 0

    COS16 = [64, 59, 45, 24, 0, -24, -45, -59, -64, -59, -45, -24, 0, 24, 45, 59]

    def hidden(self, p):
        return self.burst and p["age"] >= self.r.life

    def new_burst(self):
        cx = self.rnd_in(self.x0 + 30, self.x1 - 30)
        cy = self.rnd_in(tdiv(self.h, 6), tdiv(self.h * 2, 3))
        for p in self.p:
            k = self.rnd() & 15
            spd = self.with_jitter(self.r.vx)
            p["x"], p["y"] = 4 * cx, 4 * cy
            p["vx"] = tdiv(spd * self.COS16[k], 64)
            p["vy"] = tdiv(spd * self.COS16[(k + 12) & 15], 64) + self.r.vy
            p["look"] = self.rnd() % self.r.n_sprites
            p["age"] = 0

    def gone(self, p):
        if self.r.life and p["age"] >= self.r.life:
            return True
        x, y = tdiv(p["x"], 4), tdiv(p["y"], 4)
        return ((p["vy"] > 0 and y > self.h + FX_MARGIN) or
                (p["vy"] < 0 and y < -FX_MARGIN and self.r.gravity == 0) or
                (p["vx"] > 0 and x > self.x1 + FX_MARGIN) or (p["vx"] < 0 and x < self.x0 - FX_MARGIN))

    def step(self):
        r = self.r
        for p in self.p:
            if self.hidden(p):
                continue
            p["x"] = ((p["x"] + p["vx"] + 32768) & 0xFFFF) - 32768
            p["y"] = ((p["y"] + p["vy"] + 32768) & 0xFFFF) - 32768
            if r.gravity:
                p["vy"] = min(127, p["vy"] + r.gravity)
            if p["age"] < 255:
                p["age"] += 1
            if r.period:
                phase = ((p["look"] >> 2) + 1) % r.period
                p["look"] = (p["look"] & 3) | (phase << 2)
            if self.per_key:
                p["x"] = tmod(p["x"], 4 * self.cell_w)
                p["x"] += 4 * self.cell_w if p["x"] < 0 else 0
                p["y"] = tmod(p["y"], 4 * self.cell_h)
                p["y"] += 4 * self.cell_h if p["y"] < 0 else 0
                if r.life and p["age"] >= r.life:
                    self.respawn(p, False)
            elif self.burst:
                if self.gone(p):
                    p["age"] = r.life
            elif self.gone(p):
                self.respawn(p, False)
        if self.burst and all(self.hidden(p) for p in self.p):
            self.new_burst()

    # -- drawing -----------------------------------------------------------------
    def board_pos(self, p):
        return tdiv(p["x"], 4) + drift(self.r.drift, self.r.period, p["look"] >> 2), tdiv(p["y"], 4)

    @staticmethod
    def to_key(bx, by, g):
        dx, dy = bx - g["cx"], by - g["cy"]
        if g["rot"]:
            return ((dx * g["cos"] + dy * g["sin"]) >> 7) + 36, ((dy * g["cos"] - dx * g["sin"]) >> 7) + 20
        return dx + 36, dy + 20

    def key_pos(self, p, i, n):
        h = ((i * 131 + n * 37 + 11) * 40503) & 0xFFFF
        bx, by = self.board_pos(p)
        wx = tmod(bx + h % self.cell_w, self.cell_w)
        wy = tmod(by + (h >> 7) % self.cell_h, self.cell_h)
        wx += self.cell_w if wx < 0 else 0
        wy += self.cell_h if wy < 0 else 0
        return wx - self.half_px, wy - self.half_px

    def on_key(self, kx, ky):
        m = self.half_px + 1
        return -m <= kx < SW + m and -m <= ky < SH + m

    def key_masks(self, i):
        import numpy as np
        ink = np.zeros((SH, SW), bool)
        halo = np.zeros((SH, SW), bool)
        g = self.keys[i] if i < len(self.keys) else None
        if g is None:
            return ink, halo
        for n, p in enumerate(self.p):
            if self.hidden(p):
                continue
            if self.per_key:
                kx, ky = self.key_pos(p, i, n)
            else:
                kx, ky = self.to_key(*self.board_pos(p), g)
            if self.on_key(kx, ky):
                self.draw_sprite(ink, halo, kx, ky, p["look"] & 3)
        return ink, halo & ~ink

    def draw_sprite(self, ink, halo, cx, cy, s):
        f = self.r.flags
        big = bool(f & (host_fx.FLAG_DOUBLE_0 << s))
        size = (32 if f & host_fx.FLAG_QUAD else 16) if big else 8
        sc = size // 8
        x0, y0 = cx - size // 2, cy - size // 2
        rows = self.r.sprites[s]
        pix = [(c, r) for r in range(8) for c in range(8) if rows[r] & (0x80 >> c)]
        def rect(m, x, y, w, h):
            xa, ya, xb, yb = max(0, x), max(0, y), min(SW, x + w), min(SH, y + h)
            if xa < xb and ya < yb:
                m[ya:yb, xa:xb] = True
        if f & host_fx.FLAG_HALO:
            for c, r in pix:
                rect(halo, x0 + c * sc - 1, y0 + r * sc - 1, sc + 2, sc + 2)
        for c, r in pix:
            rect(ink, x0 + c * sc, y0 + r * sc, sc, sc)


class ScreenFx:
    """Both halves of one running effect; step() is one frame (frame_ms)."""
    def __init__(self, spec, seconds=60, now_ms=0, rng=0x6D2B79F5):
        self.req = Request(spec, seconds)
        self.frame_ms = self.req.frame_ms
        self.halves = {s: Half(s, self.req, (rng ^ now_ms ^ c) & M32 or 1)
                       for s, c in (("L", 0x9E3779B9), ("R", 0x85EBCA6B))}

    def step(self):
        for h in self.halves.values():
            h.step()

    def key_masks(self, side, i):
        return self.halves[side].key_masks(i)

    def by_label(self):
        """{"r,c": (ink, halo)} for every key."""
        out = {}
        for side, h in self.halves.items():
            for i, g in enumerate(h.keys):
                if g:
                    out[disp_label(side, i)] = h.key_masks(i)
        return out
