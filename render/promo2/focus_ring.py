"""The firmware's attention ring (features/anim/focus_ring.c, poly_focus_start: the small
ripple that points at a key), modelled for the second promo: a ring of ink that leaves the
struck key quickly, slows, thins and dissolves over 2.2 s, drawn over the legends of the
keys it crosses. Ported from base/tutorial_plan.c (radius, width, density, dither) and
poly_focus_overlay() (each key pixel mapped to board units through its SA_GEOM entry).

    ink(label, ms) -> {"r,c": 40x72 bool}   the ring's pixels on each key of that half
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import screen_fx_sim as SFX  # noqa: E402

R0, W0, W1, SOLID_R, MAX_R, MS = 5, 13, 11, 74, 205, 2200   # base/tutorial_plan.h


def _travel(p):
    q = 255 - p
    return ((65025 - q * q) * 255) // 65025


def _radius(p):
    return R0 + ((MAX_R - R0) * _travel(p)) // 255


def _width(p):
    return W0 - ((W0 - W1) * _travel(p)) // 255


def _density(p):
    r = _radius(p)
    if r <= SOLID_R:
        return 255
    if r >= MAX_R:
        return 0
    span, left = MAX_R - SOLID_R, MAX_R - r
    return (255 * left * left) // (span * span)


def _dither(x, y):
    """tut_dither on arrays (uint32 arithmetic, as the C)."""
    h = ((x.astype(np.int64) & 0xFFFF) * 73856093) ^ ((y.astype(np.int64) & 0xFFFF) * 19349663)
    h &= 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return h & 0xFF


_LY, _LX = np.mgrid[0:40, 0:72]
_DY, _DX = _LY - 20, _LX - 36


def _board_px(g):
    if g["rot"]:
        gx = g["cx"] + ((_DX * g["cos"] - _DY * g["sin"]) >> 7)
        gy = g["cy"] + ((_DX * g["sin"] + _DY * g["cos"]) >> 7)
    else:
        gx, gy = g["cx"] + _DX, g["cy"] + _DY
    return gx, gy


_SLOTS = {}
for _side in ("L", "R"):
    for _i in range(len(SFX.GEOM[_side])):
        _g = SFX.key_geom(_side, _i)
        if _g is not None:
            _SLOTS[SFX.disp_label(_side, _i)] = (_side, _g, *_board_px(_g))


def ink(label, ms):
    """The ring's ink on every key of the struck key's half, ms after the strike."""
    if label not in _SLOTS or not 0 <= ms < MS:
        return {}
    side, g0 = _SLOTS[label][:2]
    p = int(ms * 255 // MS)
    r, w, dens = _radius(p), _width(p), _density(p)
    outer2, inner2 = r * r, max(0, r - w) ** 2
    out = {}
    for lab, (s, _g, gx, gy) in _SLOTS.items():
        if s != side:
            continue
        dx, dy = gx - g0["cx"], gy - g0["cy"]
        d2 = dx * dx + dy * dy
        m = (d2 <= outer2) & (d2 >= inner2) & (_dither(gx, gy) < dens)
        if m.any():
            out[lab] = m
    return out
