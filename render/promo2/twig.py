"""A fir twig (Nordmann fir: flat sprays, dark glossy needles in two side rows and a short
top row) lying on the desk, for the second promo's fireside view. Built as two meshes, the
wood and the needles, from numpy arrays; closeup_view.py places it with PK_TWIG.

All sizes in metres. The twig lies on the plane z = floor_z: its stem starts at `base` and
points along `turn` (radians in the floor plane, 0 = +x).
"""
import math

import numpy as np


def _frame(a):
    """Unit side and up vectors for a branch along unit vector a (roughly horizontal)."""
    up = np.array([0.0, 0.0, 1.0])
    s = np.cross(up, a)
    s /= np.linalg.norm(s)
    u = np.cross(a, s)
    return s, u


def _path(p0, a0, length, bend, droop, n):
    """A gently bent polyline: n+1 points from p0, starting along a0 (unit, horizontal),
    turning by `bend` radians in the floor plane and sinking by `droop` m at the tip."""
    pts, dirs = [], []
    ang0 = math.atan2(a0[1], a0[0])
    p = np.array(p0, float)
    for i in range(n + 1):
        f = i / n
        ang = ang0 + bend * f
        d = np.array([math.cos(ang), math.sin(ang), 0.0])
        pts.append(p.copy() + np.array([0, 0, -droop * f * f]))
        dirs.append(d)
        p = p + d * length / n
    return np.array(pts), np.array(dirs)


def _tube(pts, r0, r1, sides=6):
    verts, faces = [], []
    n = len(pts)
    for i, p in enumerate(pts):
        a = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        a /= np.linalg.norm(a)
        s, u = _frame(a)
        r = r0 + (r1 - r0) * i / (n - 1)
        for k in range(sides):
            t = 2 * math.pi * k / sides
            verts.append(p + r * (math.cos(t) * s + math.sin(t) * u))
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    return verts, faces


def _needle(base, d, wv, length, width, thick, droop):
    """16 vertices and 14 quads: a flat needle from base along d, width along wv."""
    tv = np.cross(wv, d)
    secs = ((0.0, 0.45), (0.15, 1.0), (0.85, 0.95), (1.0, 0.35))
    verts = []
    for f, wf in secs:
        c = base + d * length * f + np.array([0, 0, -droop * length * f * f])
        hw, ht = width * wf / 2, thick / 2
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(c + sx * hw * wv + sy * ht * tv)
    faces = []
    for i in range(3):
        for k in range(4):
            a, b = i * 4 + k, i * 4 + (k + 1) % 4
            faces.append((a, b, b + 4, a + 4))
    faces.append((3, 2, 1, 0))
    faces.append((12, 13, 14, 15))
    return verts, faces


def build(bpy, base, turn, floor_z, length=0.30, seed=7):
    rng = np.random.default_rng(seed)
    a0 = np.array([math.cos(turn), math.sin(turn), 0.0])
    r_stem = 0.0028
    p0 = np.array([base[0], base[1], floor_z + r_stem])
    stem, sdirs = _path(p0, a0, length, rng.uniform(-0.15, 0.15), 0.0, 40)

    branches = [(stem, r_stem, 0.0011)]
    k, side = 0, 1
    for f in np.arange(0.12, 0.86, 0.085):
        i = int(f * 40)
        side = -side
        rest = 1 - f
        bl = (0.06 + 0.10 * rest) * rng.uniform(0.85, 1.1)
        ang = math.atan2(sdirs[i][1], sdirs[i][0]) + side * math.radians(rng.uniform(45, 60))
        bp = stem[i] + np.array([0, 0, 0.0005])
        pts, _ = _path(bp, np.array([math.cos(ang), math.sin(ang), 0]), bl,
                       -side * rng.uniform(0.05, 0.25), 0.0008, 14)
        branches.append((pts, 0.0016, 0.0008))
        k += 1

    wood_v, wood_f = [], []
    for pts, r0, r1 in branches:
        v, f_ = _tube(pts, r0, r1)
        off = len(wood_v)
        wood_v += v
        wood_f += [tuple(x + off for x in q) for q in f_]

    nv, nf, ncol = [], [], []
    up = np.array([0.0, 0.0, 1.0])
    for bi, (pts, r0, r1) in enumerate(branches):
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seg)])
        total = cum[-1]
        start = 0.03 if bi == 0 else 0.004
        for s_ in np.arange(start, total - 0.002, 0.0017):
            i = min(int(np.searchsorted(cum, s_)) - 1, len(pts) - 2)
            i = max(i, 0)
            t = (s_ - cum[i]) / max(seg[i], 1e-9)
            p = pts[i] + (pts[i + 1] - pts[i]) * t
            a = (pts[i + 1] - pts[i]) / max(seg[i], 1e-9)
            sv, uv = _frame(a)
            tipf = 1 - s_ / total
            rows = [(+1, rng.uniform(62, 88)), (-1, rng.uniform(62, 88))]
            if rng.random() < 0.55:
                rows.append((rng.choice((-1, 1)), rng.uniform(15, 35)))
            for sg, phi in rows:
                ph = math.radians(phi) * sg
                d = 0.32 * a + math.cos(ph) * uv + math.sin(ph) * sv
                d /= np.linalg.norm(d)
                L = (0.016 + 0.012 * min(1.0, tipf * 1.6)) * rng.uniform(0.85, 1.1)
                if phi < 40:
                    L *= 0.7
                wv = np.cross(d, up)
                wv /= max(np.linalg.norm(wv), 1e-9)
                base_p = p + (r0 + (r1 - r0) * (1 - tipf)) * 0.8 * (math.cos(ph) * uv + math.sin(ph) * sv)
                v, f_ = _needle(base_p, d, wv, L, 0.0019, 0.0005, rng.uniform(0.04, 0.12))
                off = len(nv)
                nv += v
                nf += [tuple(x + off for x in q) for q in f_]
                c = rng.uniform(0.75, 1.25)
                ncol += [c] * len(v)

    def mesh(name, v, f):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(x) for x in v], [], f)
        me.update()
        for poly in me.polygons:
            poly.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob, me

    wood, _ = mesh("twig wood", wood_v, wood_f)
    needles, me = mesh("twig needles", nv, nf)
    attr = me.color_attributes.new("shade", "FLOAT_COLOR", "POINT")
    cols = np.ones((len(ncol), 4), np.float32)
    cols[:, :3] = np.array(ncol, np.float32)[:, None]
    attr.data.foreach_set("color", cols.ravel())

    def mat(name, rgb, rough, shade=False, translucent=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes["Principled BSDF"]
        bs.inputs["Roughness"].default_value = rough
        if shade:
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_name = "shade"
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs["Factor"].default_value = 1.0
            mul.inputs[6].default_value = (*rgb, 1)
            nt.links.new(at.outputs["Color"], mul.inputs[7])
            nt.links.new(mul.outputs[2], bs.inputs["Base Color"])
        else:
            bs.inputs["Base Color"].default_value = (*rgb, 1)
        if translucent > 0:
            out = nt.nodes["Material Output"]
            tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
            tr.inputs["Color"].default_value = (rgb[0] * 2, rgb[1] * 3, rgb[2] * 1.5, 1)
            mix = nt.nodes.new("ShaderNodeMixShader")
            mix.inputs["Fac"].default_value = translucent
            nt.links.new(bs.outputs["BSDF"], mix.inputs[1])
            nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
            nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        return m

    wood.data.materials.append(mat("twig bark", (0.05, 0.03, 0.012), 0.65))
    needles.data.materials.append(mat("twig needles", (0.010, 0.040, 0.013), 0.32, shade=True,
                                      translucent=0.12))
    print("twig:", len(branches) - 1, "branches,", len(nv) // 16, "needles")
    return wood, needles
