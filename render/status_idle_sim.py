#!/usr/bin/env python3
"""Faithful Python port of the split72 status panel's idle screen.

This is NOT a design mock: it re-implements ``status_idle_task()`` from
``qmk_firmware/keyboards/polykybd/lib/display/status_idle.c`` with the SAME integer
semantics (uint8 sine index wrap, uint32 clocks, 64-bit column masks, C truncating
division), and it reads everything it draws FROM THE FIRMWARE SOURCES by regex:

  * the ``SI_*`` tuning defines              (lib/display/status_idle.c)
  * ``IDLE_POEM_*`` timing and the poems     (base/idle_poem_plan.h / .c)
  * Eden's sine table ``SA_SIN``             (features/anim/startup_anim_geom.h)
  * FreeSansBold24pt7b ("Poly Kybd")         (fonts/FreeSansBold24pt7b.h)
  * NotoSans_Regular_Base_14pt7b (the poem)  (fonts/generated/latin_fonts.h)

The fonts are PolyKybd COLUMN-NATIVE GFX fonts (fonts/gfxfont.h): per glyph,
``width`` columns of ``(height+7)>>3`` page bytes, LSB = top row. That is exactly what
``si_glyph_col()`` reads, so a column comes straight out of the bitmap here as well.

    frame(t_ms, seed=0) -> (left, right)

returns the two 128x64 panels (numpy bool, shape (64, 128), rows x cols, True = lit)
``t_ms`` after the idle session started (``s_t0``). ``seed`` is ``s_seed`` (the last
latin keycode typed, ``get_local_last_latin_keycode()``), which picks the poems.

Orientation: the firmware writes a page buffer ``buf[page * 128 + x]`` (bit b = row
page*8+b) with ``oled_write_raw()``; split72 sets no OLED rotation on either half
(``oled_init_user`` returns the default OLED_ROTATION_0, no per-side flip), the same
path the normal status screen uses, so buffer column x / row y is panel pixel (x, y),
upright, on both halves -- the orientation of textures/promo/status_*_l1_en-US.png.
This port composes that page buffer and unpacks it with the same mapping.

Usage:  status_idle_sim.py [out.png]   renders a check strip (t = 0, 1.5, 3, 6, 12 s).
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = os.path.dirname(os.path.dirname(HERE))          # /home/user
PK = os.path.join(WORKSPACE, "qmk_firmware", "keyboards", "polykybd")

W, H = 128, 64
M64 = (1 << 64) - 1
M32 = (1 << 32) - 1


# ---- C source readers ------------------------------------------------------------

def _src(rel):
    with open(os.path.join(PK, rel), encoding="utf-8") as f:
        return f.read()


def _strip_comments(text):
    # one left-to-right pass, so a "//" inside /* */ (or vice versa) cannot confuse it
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def _defines(text):
    """``#define NAME <int>[u]`` pairs (integer literals only; expressions are
    recomputed in Python from their parts)."""
    out = {}
    for m in re.finditer(r"^\s*#define\s+(\w+)\s+\(?(-?\d+)u?\)?\s*(?://.*)?$", text, re.M):
        out[m.group(1)] = int(m.group(2))
    return out


def _ints(body):
    return [int(t, 0) for t in re.findall(r"(?<![\w.])-?(?:0x[0-9a-fA-F]+|\d+)\b", body)]


def _array(text, name):
    m = re.search(r"\b" + re.escape(name) + r"\s*\[[^\]]*\]\s*(?:PROGMEM\s*)?=\s*\{(.*?)\}\s*;",
                  text, re.S)
    if not m:
        raise ValueError(f"array {name} not found")
    return _ints(m.group(1))


def _c_string(literals):
    """Concatenate C string literals, resolving the escapes the poems use."""
    out = []
    for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', literals):
        out.append(lit.encode("utf-8").decode("unicode_escape"))
    return "".join(out)


class GfxFont:
    """A PolyKybd column-native GFX font read from its generated header."""

    def __init__(self, header_text, name):
        t = _strip_comments(header_text)
        self.bitmap = bytes(_array(t, name + "Bitmaps"))
        g = _array(t, name + "Glyphs")
        self.glyphs = [tuple(g[i:i + 6]) for i in range(0, len(g), 6)]  # bo,w,h,adv,xo,yo
        m = re.search(r"\bGFXfont\s+" + re.escape(name) + r"\s*(?:PROGMEM\s*)?=\s*\{(.*?)\}\s*;", t, re.S)
        first, last, _yadv = _ints(m.group(1))[-3:]
        self.first, self.last = first, last

    def glyph(self, ch):
        """kdisp_gfx_glyph_font() with one font: None when not covered / padding."""
        if self.first <= ch <= self.last:
            bo, w, h, adv, xo, yo = self.glyphs[ch - self.first]
            if w == 0 and h == 0 and adv == 0:
                return None
            # glyph_width/height/x_advance read the bytes unsigned, offsets signed
            return dict(bo=bo, w=w & 0xFF, h=h & 0xFF, adv=adv & 0xFF, xo=xo, yo=yo)
        return None

    def col(self, bo, h, gx):
        """si_glyph_col(): column gx as an int, bit 0 = the glyph's top row."""
        cb = (h + 7) >> 3
        p = bo + gx * cb
        v = int.from_bytes(self.bitmap[p:p + cb], "little")
        if h < 64:
            v &= (1 << h) - 1
        return v


def _cdiv(a, b):           # C integer division (truncates toward zero)
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def _spread(v, k):         # si_spread(): grown k px up and down, 64-bit
    r = v
    for i in range(1, k + 1):
        r |= ((v << i) & M64) | (v >> i)
    return r


# ---- the simulator ------------------------------------------------------------------

class StatusIdleSim:
    def __init__(self):
        c = _src("lib/display/status_idle.c")
        d = _defines(c)
        ph = _src("base/idle_poem_plan.h")
        d.update(_defines(ph))
        self.d = d
        self.GAP = d["SI_GAP_PX"]
        self.RIGHT_X0 = W + self.GAP
        self.FIELD_CX = (2 * W + self.GAP) // 2
        self.FIELD_CY = H // 2
        for k in ("KEY_MS", "STEP_MS", "WAIT_MS", "DONE_MS", "APPEAR_MS", "PAUSE_MS", "GAP_MS",
                  "BLINK_MS", "RING", "POEM_X0", "POEM_MARGIN", "POEM_NL_SP", "POEM_VIS_MAX",
                  "PLASMA_NUM", "PLASMA_DEN", "SP"):
            setattr(self, k, d["SI_" + k])
        self.REACH = self.RING + 1
        self.WIN = 2 * self.REACH + 1
        self.word_left = re.search(r'SI_WORD_LEFT\[\]\s*=\s*U"([^"]*)"', c).group(1)
        self.word_right = re.search(r'SI_WORD_RIGHT\[\]\s*=\s*U"([^"]*)"', c).group(1)
        self.NL, self.NR = len(self.word_left), len(self.word_right)
        self.SLOTS = self.NL + self.SP + self.NR
        S = self.SLOTS
        self.NAME_MS = (self.WAIT_MS + S * self.KEY_MS + self.DONE_MS + self.APPEAR_MS +
                        (S - 1) * self.STEP_MS + self.PAUSE_MS + S * self.KEY_MS)

        geom = _strip_comments(_src("features/anim/startup_anim_geom.h"))
        self.SIN = np.array(_array(geom, "SA_SIN"), np.int64)
        assert len(self.SIN) == 256

        # "Poly Kybd" face: poly_heavy_font() = &FreeSansBold24pt7b (lib/system/poly_util.c)
        heavy = re.search(r"poly_heavy_font\(void\)\s*\{\s*return\s*&(\w+)", _src("lib/system/poly_util.c")).group(1)
        self.heavy = GfxFont(_src(f"fonts/{heavy}.h"), heavy)
        self.noto = GfxFont(_src("fonts/generated/latin_fonts.h"), "NotoSans_Regular_Base_14pt7b")

        # the poems, in idle_poems[] order
        pc = _src("base/idle_poem_plan.c")
        order = re.search(r"idle_poems\[\]\s*=\s*\{([^}]*)\}", pc).group(1)
        texts = {m.group(1): _c_string(m.group(2))
                 for m in re.finditer(r"const char (idle_poem_\d+)\[\]\s*=\s*((?:\s*\"(?:[^\"\\]|\\.)*\")+)\s*;", pc)}
        self.poems = [texts[n.strip()] for n in order.split(",") if n.strip()]

        self._layout()
        self._poem_layout()
        self.y = np.arange(H, dtype=np.int64)[:, None]
        self.ybits = np.arange(H, dtype=np.uint64)[:, None]

    # -- "Poly Kybd" layout (si_layout_word / si_layout) --------------------------
    def _layout_word(self, text, first, panel_x0):
        pen, left, right, top = 0, 32767, -32767, 127
        i = first
        for ch in text:
            g = self.heavy.glyph(ord(ch))
            if g is None:         # the C `continue` still runs `++c, ++i`
                i += 1
                continue
            s = dict(x=pen + g["xo"], pen0=pen, pen1=pen + g["adv"], bo=g["bo"], w=g["w"], h=g["h"],
                     top=g["yo"])
            self.slot[i] = s
            left = min(left, s["x"])
            right = max(right, s["x"] + s["w"])
            top = min(top, g["yo"])
            pen = s["pen1"]
            i += 1
        dx = panel_x0 + _cdiv(W - (right - left), 2) - left
        for k in range(first, i):
            for f in ("x", "pen0", "pen1"):
                self.slot[k][f] += dx
        return top

    def _layout(self):
        self.slot = [None] * self.SLOTS
        tl = self._layout_word(self.word_left, 0, 0)
        tr = self._layout_word(self.word_right, self.NL + self.SP, self.RIGHT_X0)
        top = min(tl, tr)
        for k in range(self.SLOTS):
            if k < self.NL or k >= self.NL + self.SP:
                self.slot[k]["top"] = (self.slot[k]["top"] - top) & 0xFF
        a, b = self.slot[self.NL - 1]["pen1"], self.slot[self.NL + self.SP]["pen0"]
        for k in range(self.SP):
            p0 = a + _cdiv((b - a) * k, self.SP)
            p1 = a + _cdiv((b - a) * (k + 1), self.SP)
            self.slot[self.NL + k] = dict(x=p0, pen0=p0, pen1=p1, bo=0, w=0, h=0, top=0)
        self.base = (-top) & 0xFF

    # -- poem layout (si_poem_layout) ------------------------------------------
    def _poem_advance(self, c):
        g = self.noto.glyph(ord(" " if c == "\n" else c))
        a = g["adv"] if g else 0
        return (a * self.POEM_NL_SP) & 0xFF if c == "\n" else a

    def _poem_layout(self):
        top = 0
        for p in self.poems:
            for c in p:
                if c in " \n":
                    continue
                g = self.noto.glyph(ord(c))
                if g is not None and g["yo"] < top:
                    top = g["yo"]
        self.pbase = (-top) & 0xFF
        n = self._poem_advance("n")
        self.pcur_w = n - 2 if n > 2 else n
        self.cycle_ms = self.NAME_MS + self._poem_phase_ms() + self.GAP_MS

    # -- base/idle_poem_plan.c ---------------------------------------------------
    def _key_ms(self, c):
        return self.d["IDLE_POEM_KEY_MS"] + (self.d["IDLE_POEM_LINE_MS"] if c == "\n" else 0)

    def _pblink(self, u):
        return ((u // self.d["IDLE_POEM_BLINK_MS"]) & 1) == 0

    def _type_ms(self, poem):
        return sum(self._key_ms(c) for c in poem)

    def _poem_phase_ms(self):
        d = self.d
        longest = max(self._type_ms(p) + len(p) * d["IDLE_POEM_BS_MS"] for p in self.poems)
        return d["IDLE_POEM_LEAD_MS"] + longest + d["IDLE_POEM_HOLD_MS"] + d["IDLE_POEM_EMPTY_MS"]

    def _poem_frame(self, poem, u):
        """idle_poem_frame(): (typed, cursor) or None."""
        d = self.d
        n, typ = len(poem), self._type_ms(poem)
        if u < d["IDLE_POEM_LEAD_MS"]:
            return 0, self._pblink(u)
        u -= d["IDLE_POEM_LEAD_MS"]
        if u < typ:
            at = last = typed = 0
            while typed < n and at <= u:
                last = at
                at += self._key_ms(poem[typed])
                typed += 1
            since = u - last
            return typed, since < d["IDLE_POEM_KEY_MS"] or self._pblink(since - d["IDLE_POEM_KEY_MS"])
        u -= typ
        if u < d["IDLE_POEM_HOLD_MS"]:
            return n, self._pblink(u)
        u -= d["IDLE_POEM_HOLD_MS"]
        if u < n * d["IDLE_POEM_BS_MS"]:
            return (n - 1 - u // d["IDLE_POEM_BS_MS"]) & 0xFF, True
        u -= n * d["IDLE_POEM_BS_MS"]
        if u < d["IDLE_POEM_EMPTY_MS"]:
            return 0, self._pblink(u)
        return None

    @staticmethod
    def _mix(a, b):
        x = ((a * 0x9E3779B1) & M32) ^ ((b * 0x85EBCA6B) & M32)
        x ^= x >> 15
        x = (x * 0x2C1B3C6D) & M32
        x ^= x >> 12
        return x

    def poem_pick(self, seed, cycle):
        """idle_poem_pick(seed, cycle)."""
        N = len(self.poems)
        seed &= 0xFFFF
        p = self._mix(seed, 0xFFFFFFFF) % N
        for c in range(cycle + 1):
            p = (p + 1 + self._mix(seed, c & M32) % (N - 1)) % N
        return p

    # -- "Poly Kybd" timeline (si_state / si_line_col) --------------------------
    def _blink(self, u):
        return ((u // self.BLINK_MS) & 1) == 0

    def _state(self, u):
        S = self.SLOTS
        if u < self.WAIT_MS:
            return 0, 0, 0, 0 if self._blink(u) else -1
        u -= self.WAIT_MS
        if u < S * self.KEY_MS:
            typed = u // self.KEY_MS + 1
            return 0, typed, 0, typed if typed < S else -1
        u -= S * self.KEY_MS
        if u < self.DONE_MS:
            return 0, S, 0, -1
        u -= self.DONE_MS
        if u < self.APPEAR_MS:
            return 0, S, 0, S - 1 if self._blink(u) else -1
        u -= self.APPEAR_MS
        if u < (S - 1) * self.STEP_MS:
            return 0, S, 0, S - 2 - u // self.STEP_MS
        u -= (S - 1) * self.STEP_MS
        if u < self.PAUSE_MS:
            return 0, S, 0, 0 if self._blink(u) else -1
        u -= self.PAUSE_MS
        if u < S * self.KEY_MS:
            gone = u // self.KEY_MS + 1
            if gone >= S:
                return 0, 0, 0, -1
            return gone, S, self.slot[gone]["pen0"] - self.slot[0]["pen0"], gone
        return 0, 0, 0, -1

    def _line_col(self, fx, st):
        frm, to, shift, cur = st
        col = 0
        fx += shift
        if cur >= 0:
            c = self.slot[cur]
            x0 = c["pen0"] + (1 if c["w"] else 2)
            x1 = c["pen1"] - (1 if c["w"] else 2)
            if x0 <= fx < x1:
                col = 0x1F << (self.base + 2)
        for i in range(frm, to):
            g = self.slot[i]
            gx = fx - g["x"]
            if gx < 0 or gx >= g["w"]:
                continue
            col |= (self.heavy.col(g["bo"], g["h"], gx) << g["top"]) & M64
        return col & M64

    # -- the poem in view (si_poem_visible / si_poem_col) ----------------------------
    def _poem_visible(self, poem, u, fx0):
        """Returns (glyphs, cursor_x) or None for phase 8."""
        f = self._poem_frame(poem, u)
        if f is None:
            return None
        typed, cursor = f
        pen = self.POEM_X0
        for i in range(typed):
            pen += self._poem_advance(poem[i])
        right = self.RIGHT_X0 + W - self.POEM_MARGIN - self.pcur_w - 1
        shift = pen - right if pen > right else 0
        pen = self.POEM_X0 - shift
        vis = []
        for i in range(typed):
            c = poem[i]
            if c not in " \n":
                g = self.noto.glyph(ord(c))
                if g is not None:
                    x = pen + g["xo"]
                    if (x + g["w"] > fx0 - self.REACH and x < fx0 + W + self.REACH
                            and len(vis) < self.POEM_VIS_MAX):
                        vis.append((x, g["bo"], g["w"], g["h"], (g["yo"] + self.pbase) & 0xFF))
            pen += self._poem_advance(c)
        return vis, (pen + 1 if cursor else -1)

    def _poem_col(self, fx, pv):
        vis, cur_x = pv
        col = 0
        if cur_x >= 0 and cur_x <= fx < cur_x + self.pcur_w:
            col = 0x7 << (self.pbase + 2)
        for x, bo, w, h, top in vis:
            gx = fx - x
            if gx < 0 or gx >= w:
                continue
            col |= (self.noto.col(bo, h, gx) << top) & M64
        return col & M64

    # -- one panel (status_idle_task) -------------------------------------------
    def page_buffer(self, t, fx0, seed=0):
        """The 1024-byte page buffer status_idle_task() hands to oled_write_raw()."""
        t &= M32
        u = t % self.cycle_ms
        poem_on = u >= self.NAME_MS
        st = (0, 0, 0, -1) if poem_on else self._state(u)
        pv = None
        if poem_on:
            poem = self.poems[self.poem_pick(seed, t // self.cycle_ms)]
            pv = self._poem_visible(poem, u - self.NAME_MS, fx0)
            any_ = pv is not None
        else:
            any_ = st[1] > st[0] or st[3] >= 0
        parity = (t // self.cycle_ms) & 1
        tp = ((t * self.PLASMA_NUM) & M32) // self.PLASMA_DEN
        wy0 = ((H - (self.pbase if poem_on else self.base)) // 2) & 0xFF

        def colf(fx):
            if not any_:
                return 0
            v = self._poem_col(fx, pv) if poem_on else self._line_col(fx, st)
            return (v << wy0) & M64

        # the line's columns, window x-REACH .. x+REACH for every x (same as the sliding win[])
        cols = [colf(fx0 - self.REACH + k) for k in range(W + 2 * self.REACH)]
        shape = np.zeros(W, np.uint64)
        edge = np.zeros(W, np.uint64)
        ring = np.zeros(W, np.uint64)
        for x in range(W):
            win = cols[x:x + self.WIN]
            ink = win[3]
            if poem_on:
                sh = _spread(win[2], 1) | _spread(ink, 1) | _spread(win[4], 1)
                ed = sh & ~ink & M64
                rg = (_spread(win[2], 3) | _spread(ink, 3) | _spread(win[4], 3) |
                      _spread(win[1], 2) | _spread(win[5], 2) |
                      _spread(win[0], 1) | _spread(win[6], 1)) & ~sh & M64
            else:
                core = ink & ((ink << 1) & M64) & (ink >> 1) & win[2] & win[4]
                sh = ink
                ed = ink & ~core & M64
                rg = _spread(ink, 2) | _spread(win[2], 1) | _spread(win[4], 1) | win[1] | win[5]
            shape[x], edge[x], ring[x] = sh, ed, rg

        bit = lambda a: ((a[None, :] >> self.ybits) & np.uint64(1)).astype(bool)   # (64, 128)
        shape_b, edge_b, ring_b = bit(shape), bit(edge), bit(ring)

        # plasma bands on the rows of this cycle's parity
        fx = (fx0 + np.arange(W, dtype=np.int64))[None, :]
        y = self.y
        s8 = lambda a: self.SIN[a & 0xFF] - 128
        a = np.abs((fx - self.FIELD_CX) * 2)
        b = np.abs((y - self.FIELD_CY) * 4)
        mx, mn = np.maximum(a, b), np.minimum(a, b)
        dist = (mx * 123 + mn * 51) >> 7                       # sa_dist (uint16; small here)
        v = (s8(fx * 2 + (tp >> 4)) + s8(y * 3 - tp // 22) +
             s8(fx + y + tp // 13) + s8(dist // 2 + tp // 9))   # dist >= 0: // == C /
        band = (((v + 512) >> 4) & 3) == 0
        band &= (y & 1) == parity
        lit = np.where(shape_b, edge_b, band & ~ring_b)

        # pack into the OLED page buffer exactly as the firmware does
        buf = np.zeros(W * (H // 8), np.uint8)
        for p in range(H // 8):
            buf[p * W:(p + 1) * W] = np.packbits(lit[p * 8:(p + 1) * 8, :][::-1, :], axis=0)[0]
        return buf

    @staticmethod
    def unpack(buf):
        """QMK OLED_ROTATION_0 mapping: buf[page*128 + x] bit b -> pixel (x, page*8 + b)."""
        pages = np.asarray(buf, np.uint8).reshape(H // 8, W)
        bits = (pages[:, None, :] >> np.arange(8, dtype=np.uint8)[None, :, None]) & 1
        return bits.reshape(H, W).astype(bool)

    def frame(self, t_ms, seed=0):
        t = int(t_ms)
        return (self.unpack(self.page_buffer(t, 0, seed)),
                self.unpack(self.page_buffer(t, self.RIGHT_X0, seed)))


_SIM = None


def frame(t_ms, seed=0):
    """(left, right): bool (64, 128) panels t_ms after the idle session started."""
    global _SIM
    if _SIM is None:
        _SIM = StatusIdleSim()
    return _SIM.frame(t_ms, seed)


def _check(out):
    from PIL import Image
    ts = (0, 1500, 3000, 6000, 12000)
    gap = 4
    rows = []
    for t in ts:
        l, r = frame(t)
        sep = np.ones((H, 2), bool)
        rows.append(np.hstack([l, sep, r]))
        rows.append(np.zeros((gap, rows[-1].shape[1]), bool))
    img = np.vstack(rows[:-1])
    im = Image.fromarray((img * 255).astype(np.uint8)).resize((img.shape[1] * 4, img.shape[0] * 4), Image.NEAREST)
    im.save(out)
    return out


if __name__ == "__main__":
    print(_check(sys.argv[1] if len(sys.argv) > 1 else "status_idle_check.png"))
