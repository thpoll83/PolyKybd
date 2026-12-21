"""A close-up of a block of the left half's keys, lit from a legend atlas.

    blender -b render/out/hero.blend --python render/closeup_view.py -- \
        out.png samples width atlas fx fy dist elev yaw lens [fstop]

`atlas` names textures/<atlas>.png/.json (export_screens.py, overlay_atlas.py);
fx, fy place the camera target as fractions of the framed half's display decals'
bounding box (x from the left, y from the front); dist is in metres, elev and
yaw in degrees, lens in mm, fstop > 0 turns on depth of field. PK_STRENGTH sets
the legends' emission (6 saturates to white at close range; 3 keeps the
LIT_TINT visible), PK_STATUS the status-panel suffix (_l1), PK_STATUS_STRENGTH its light (4; 0 = off), PK_BORDER a crop, PK_SIDE=right
frames the right half, PK_CLEAR_CASE=1 makes the case clear in the studio,
PK_COVE_RGB="r,g,b" colours the studio floor, PK_COVE_GRAIN="cells_per_m,depth[,x_density]" gives it a leather grain, PK_COVE_CLOUDS="patches_per_m,darkness" uneven soft shadows, PK_NO_GLOSS_LIGHTS=1 keeps the lights out of reflections, PK_NO_SEEN_THROUGH=1 out of refraction through the caps, PK_MAP=uv|id the screen-map passes for a 2D compositor (an EXR at twice the size), PK_COVE_LIGHT="dx,dy,dz,size[,energy]" moves its light for a soft shadow, PK_MAT_GRID="r,g,b[,lr,lg,lb]" lays a cutting mat
of that colour with a 10 mm grid (lines lr,lg,lb) under the board, PK_STEM_RGB="r,g,b"
recolours the keycap stems and PK_CAP_ROUGH frosts the caps, PK_SPLAY the left
half's turn (default -2; 0 squares its columns to the frame), PK_SPLAY_RIGHT
the right half's (default -9), PK_BLOOM="threshold,mix[,size]"
a compositor fog glow around bright pixels, PK_LIGHT_RGB="r,g,b" tints the studio lights, PK_ROLL=<deg> turns the camera about its view axis, PK_SHEEN="W[,size]" a panel the cap tops mirror, PK_PASSES=<dir> light-group EXRs for a tuning page, PK_CHIP=1 the OLED driver chips (PK_CHIP_GLOSS="gain,roughness", PK_CHIP_GLOW a faint glow for dark scenes, PK_CHIP_FADE the fade exponent, PK_CHIP_TOP_ONLY=1 a reflection on the top face only; all only add light), PK_PANEL_FLOOR="r,g,b"
(screens.py) gives every key panel a faint glow of that colour, PK_LIGHT scales
the studio lights (0.15 is a dim room, for the docs' idle close-up).
PK_RGB="h0,h1" is the night shot: the studio off, the case clear, and every
per-key LED lit along a hue gradient from h0 (left) to h1 (right), in degrees;
PK_LED sets each LED's power in W, PK_GLOW the caps' glow and
PK_CASE_GLOW="h0,h1,strength" the clear case's own gradient, and
PK_FALLOFF="mm,strength" adds a glow that fades over that distance from each
cap's own LED (rgb.py). PK_POWER_LED=<W> lights the three indicator LEDs (D1 red, D5 green,
D6 yellow) on the back of both halves; PK_CASE_LEDS=<strength> adds their
light to the clear case's edges.
PK_FOCUS="fx,fy" moves the focus to
another point of the displays' box. PK_PROFILE re-poses the caps to
a stem profile: stepped, stepped-uniform or curved, PK_DENT="depth,rim" (mm) dents
the cap tops into a shallow tray with a soft rim, and PK_DISH=<mm> fakes a
dish in the shading normal only (profile.py).
The docs' overlays close-up: screens_gimp_l1 0.47 0.6 0.15 52 0 55, strength 3.
"""
import bpy, sys, os, math, mathutils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import materials, lighting, screens, studio, textured_parts, bridge_cable, rgb, profile
a = sys.argv[sys.argv.index("--") + 1:]
out, samples, width, atlas = os.path.abspath(a[0]), int(a[1]), int(a[2]), a[3]
fx, fy, dist, elev, yaw, lens = map(float, a[4:10])
aperture = float(a[10]) if len(a) > 10 else 0.0
if os.environ.get("PK_PRESS") and os.environ.get("PK_PRESS_INVERT", "1") == "1":
    # a held key shows its display inverted, as the firmware does: a copy of the atlas with
    # those cells inverted (the legend colour becomes the background), from a temp folder
    import json as _json, tempfile as _tf
    import numpy as _np
    from PIL import Image as _Image
    _tex = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
    _j = _json.load(open(os.path.join(_tex, atlas + ".json"), encoding="utf-8"))
    _px = _np.asarray(_Image.open(os.path.join(_tex, atlas + ".png")).convert("RGB")).astype(_np.float32)
    _cw, _ch = _j["cell"]
    for _p in os.environ["PK_PRESS"].split(";"):
        _c = _j["keys"].get(_p.split(":")[0].strip())
        if _c is None:
            continue
        _cell = _px[_c[1]:_c[1] + _ch, _c[0]:_c[0] + _cw]
        _lum = _cell.max(axis=2)
        _fg = _cell.reshape(-1, 3)[_lum.argmax()] if _lum.max() > 0 else _np.full(3, 255.0)
        _px[_c[1]:_c[1] + _ch, _c[0]:_c[0] + _cw] = (1 - _lum / max(_lum.max(), 1))[..., None] * _fg
    _d = _tf.mkdtemp(prefix="pk_press_")
    _name = os.path.basename(atlas) + "_pressed"
    _Image.fromarray(_px.clip(0, 255).astype(_np.uint8)).save(os.path.join(_d, _name + ".png"))
    _json.dump(_j, open(os.path.join(_d, _name + ".json"), "w"))
    atlas = os.path.join(_d, _name)                # absolute: os.path.join(TEX, atlas) keeps it


sc = bpy.context.scene
materials.tag(bpy)
SIDE = os.environ.get("PK_SIDE", "left")           # PK_SIDE=right frames the right half, =both the whole board
SIDES = ["left", "right"] if SIDE == "both" else [SIDE]
OTHER = None if SIDE == "both" else ("right" if SIDE == "left" else "left")


def half(s_):
    """A half's root object and its board file."""
    return (bpy.data.objects[f"split72_{s_}.wrl"],
            os.path.join(textured_parts.REPO, "poly_kybd", f"poly_kybd_split72_{s_}.kicad_pcb"))


for s_ in SIDES:
    textured_parts.add(half(s_)[0], textured_parts.board_keys(half(s_)[1]))
root, board = half(SIDES[0])
materials.apply(bpy)
for _m in bpy.data.materials:                      # PK_STEM_RGB="r,g,b": light stems, so the clear caps read
    _b = _m.node_tree.nodes.get("Principled BSDF") if _m.use_nodes else None   # grey, not black;
    if _b is None:                                 # PK_CAP_ROUGH: a frosted cap surface (0 = clear glass)
        continue
    if _m.get("pk_role") == "stem" and os.environ.get("PK_STEM_RGB"):
        _b.inputs["Base Color"].default_value = (*(float(v) for v in os.environ["PK_STEM_RGB"].split(",")), 1)
    if _m.get("pk_role") == "keycap glass" and os.environ.get("PK_CAP_ROUGH"):
        _b.inputs["Roughness"].default_value = float(os.environ["PK_CAP_ROUGH"])
PROFILE = os.environ.get("PK_PROFILE")
MAP = os.environ.get("PK_MAP")                     # "uv" | "id": the screen-map pass for a 2D compositor
if MAP:                                            # (eden_view.py's, for this camera): every display shows
    import json, tempfile                          # its own pixel coordinates (uv) or cell number (id)
    import numpy as np
    import keymatch
    import OpenImageIO as oiio
    assert MAP in ("uv", "id"), MAP
    ref = json.load(open(os.path.join(screens.TEX, "screens_layer0.json"), encoding="utf-8"))
    ref["keys"] = keymatch.code_atlas(ref, screens.KLE)
    (aw, ah), (cw, ch) = ref["size"], ref["cell"]
    sup = int(os.environ.get("PK_UV_SUPER", 8)) if MAP == "uv" else 1   # finer than the display, for the pixel grid
    img = np.zeros((ah * sup, aw * sup, 3), np.float32)
    labels = sorted(ref["keys"])
    for n, label in enumerate(labels):
        x, y = ref["keys"][label]
        x, y, w_, h_ = x * sup, y * sup, cw * sup, ch * sup
        if MAP == "uv":
            img[y:y + h_, x:x + w_, 0] = ((np.arange(w_) + 0.5) / w_)[None, :]
            img[y:y + h_, x:x + w_, 1] = ((np.arange(h_) + 0.5) / h_)[:, None]
        else:
            img[y:y + h_, x:x + w_, 0] = (n + 0.5) / 128
        img[y:y + h_, x:x + w_, 2] = 1.0
    tmp = tempfile.mkdtemp()
    atlas = f"eden_{MAP}"
    json.dump({**ref, "labels": labels}, open(os.path.join(tmp, atlas + ".json"), "w"))
    for ext, data in ((".png", (img * 255).astype(np.uint8)), (".exr", img)):
        o_ = oiio.ImageOutput.create(atlas + ext)
        o_.open(os.path.join(tmp, atlas + ext), oiio.ImageSpec(aw * sup, ah * sup, 3, oiio.UINT8 if ext == ".png" else oiio.FLOAT))
        o_.write_image(data)
        o_.close()
    _im = bpy.data.images.load(os.path.join(tmp, atlas + ".exr"))
    _im.name = atlas
    _tex, screens.TEX = screens.TEX, tmp
    print("map", MAP, [screens.keys(*half(s_), s_, strength=1.0, atlas_name=atlas) for s_ in SIDES])
    screens.TEX = _tex
    for s_ in SIDES:
        screens.status(half(s_)[0], s_, suffix=os.environ.get("PK_STATUS", ""))
else:
    for s_ in SIDES:
        print("lit", screens.keys(*half(s_), s_, strength=float(os.environ.get("PK_STRENGTH", 6.0)), atlas_name=atlas),
              screens.status(half(s_)[0], s_, strength=float(os.environ.get("PK_STATUS_STRENGTH", 4.0)),
                             suffix=os.environ.get("PK_STATUS", "")))
TUNE = os.environ.get("PK_MARK_TUNE")             # a directory: chip marks and edge lines at many positions,
MARKS = {}                                         # each in its own light group, for a page that moves them
CHIP_POS = [6.6 + 0.3 * i for i in range(9)]       # chip top edge, mm from the panel's top (0.8 mm deep)
LINE_POS = [0.05 + 0.1 * i for i in range(10)]     # line top, mm below the active area (0.2 mm deep)
TUNE_K = float(os.environ.get("PK_MARK_K", 0.01))                                    # the marks' light in the image is TUNE_K x one unit
if TUNE:
    os.environ["PK_CHIP_GLOSS"], os.environ["PK_CHIP_GLOW"] = "0,0.4", str(TUNE_K)
    for i, a in enumerate(CHIP_POS):
        before = set(bpy.data.objects)
        os.environ["PK_CHIP_AT"] = f"{a},{a + 0.8}"
        screens.driver_chips(root, board, SIDE)
        for o in set(bpy.data.objects) - before:
            MARKS[o.name] = f"chip{i}"
    for i, a in enumerate(LINE_POS):
        before = set(bpy.data.objects)
        os.environ["PK_EDGE_AT"] = f"{a},{a + 0.2}"
        screens.matrix_edge(root, board, SIDE, float(os.environ.get("PK_STRENGTH", 6.0)), atlas_name=atlas)
        for o in set(bpy.data.objects) - before:
            MARKS[o.name] = f"line{i}"
            for n_ in o.active_material.node_tree.nodes:
                if n_.type == "EMISSION":
                    n_.inputs["Strength"].default_value *= TUNE_K
elif screens.marks_on() and not MAP:           # (a map pass draws them black anyway)                    # the OLED driver chips on the displays' glass ledges,
    for s_ in SIDES:                           # and the lit glass edge under each lit display
        print("chips", screens.driver_chips(*half(s_), s_))
        print("matrix edges", screens.matrix_edge(*half(s_), s_, float(os.environ.get("PK_STRENGTH", 6.0)), atlas_name=atlas))
if os.environ.get("PK_DENT"):                     # "depth_mm[,rim_mm]": a real dented top
    _d = [float(v) for v in os.environ["PK_DENT"].split(",")]
    for s_ in SIDES:
        profile.dent(*half(s_), *_d)
if os.environ.get("PK_DISH"):
    for s_ in SIDES:
        profile.dish(*half(s_), float(os.environ["PK_DISH"]))
if PROFILE:
    for s_ in SIDES:
        profile.apply(*half(s_), PROFILE)
materials.scene_settings(sc)
tgt = bpy.data.objects.get("target")
RGB = os.environ.get("PK_RGB")
RGB_STUDIO = os.environ.get("PK_RGB_STUDIO") == "1"   # the keys' RGB light in the studio set
if RGB and not RGB_STUDIO:                             # (daylight, opaque case), not the night one
    rgb.night(sc)
    rgb.clear_case()
else:
    lighting.studio(sc, tgt, float(os.environ.get("PK_LIGHT", 1.0)))
    if os.environ.get("PK_LIGHT_RGB"):             # "r,g,b": tint the studio lights (a warm room light)
        _lc = tuple(float(v) for v in os.environ["PK_LIGHT_RGB"].split(","))
        for _l in [o for o in sc.objects if o.type == "LIGHT"]:
            _l.data.color = _lc
    if os.environ.get("PK_CLEAR_CASE"):             # the clear printed case of the docs' language photos
        rgb.clear_case()
studio.splay(float(os.environ.get("PK_SPLAY", -2)),          # PK_SPLAY=0: columns square to the frame
             right=float(os.environ.get("PK_SPLAY_RIGHT", -9)))  # the same for the right half
if OTHER:
    other = bpy.data.objects[f"split72_{OTHER}.wrl"]
    for o in [other] + list(other.children_recursive):
        o.hide_render = True
bridge_cable.remove()
if os.environ.get("PK_CABLES") and not OTHER:      # PK_CABLES=1 (both halves): the cables as in the
    _hv = [half("left"), half("right")]            # product photo (photo_view.py): the bridge loop in
    _bq = [float(v) for v in os.environ.get("PK_CABLE_LOOP", "0.036,0.012,0.022").split(",")]   # depth,spread,clear
    _cb = bridge_cable.add(sc, _hv, depth=_bq[0], lean=0.004, toward=-1.0, spread=_bq[1], clear=_bq[2])
    print("bridge cable: closest to a case %.1f mm, %d of %d rings inside one" %
          ((lambda b: (b[0] * 1000, b[1], b[2]))(bridge_cable.clearance(_cb))))
    _hq = [float(v) for v in os.environ.get("PK_HOST_CABLE", "-0.24,38,0.03").split(",")]   # drift,turn,drop
    bridge_cable.add_host(sc, *_hv[0], end_y=0.62, drift=_hq[0], turn=_hq[1], drop=_hq[2])  # the host one back left
bpy.context.view_layer.update()
ws = []                                            # the frame: the displays of the half (or both halves)
for s_ in SIDES:
    dec = next(o for o in half(s_)[0].children_recursive if o.name.endswith("display decals"))
    ws += [dec.matrix_world @ v.co for v in dec.data.vertices]
lo = mathutils.Vector([min(w[i] for w in ws) for i in range(3)])
hi = mathutils.Vector([max(w[i] for w in ws) for i in range(3)])
print("decals bbox", lo, hi)
tgt.location = (lo.x + fx * (hi.x - lo.x), lo.y + fy * (hi.y - lo.y), hi.z)
def key_place(label):
    """(half root, x, y, rotation) of a key, root-local mm, as screens.keys places it."""
    import numpy as np
    import keymatch
    s_ = "left" if int(label.split(",")[0]) < 5 else "right"
    r_, b_ = half(s_)
    kb = textured_parts.board_keys(b_)
    (tx, ty), _dz = textured_parts.fit(r_, kb)
    kle = [k for k in keymatch.kle_keys(screens.KLE) if (int(k[0].split(",")[0]) < 5) == (s_ == "left")]
    labels, _ = keymatch.match(np.array([[x, -y] for x, y, _ in kb]), kle)
    x, y, rot = kb[labels.index(label)]
    return r_, x + tx, y + ty, rot


def press_key(label, depth_mm):
    """Push a key's moving stack (cap, stem, display, decal) down by depth_mm (eden_view.py's
    press, for a close-up): every vertex inside the cap's footprint no lower than the stack."""
    import numpy as np
    import keymatch
    root_, x, y, r = key_place(label)
    kw_, kh_ = keymatch.kle_sizes(screens.KLE).get(label, (1.0, 1.0))   # 1.25u/1.5u caps move whole
    inv = root_.matrix_world.inverted()
    sel, zmin = [], None
    for o in [o for o in root_.children_recursive if o.type == "MESH" and not o.hide_render]:
        m = np.array(inv @ o.matrix_world)
        co = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        loc = co @ m[:3, :3].T + m[:3, 3]
        d = loc[:, :2] - (x, y)
        a_ = math.radians(-r)
        u = d[:, 0] * math.cos(a_) - d[:, 1] * math.sin(a_)
        v = d[:, 0] * math.sin(a_) + d[:, 1] * math.cos(a_)
        inside = (abs(u) < 19.05 * kw_ / 2 - 0.4) & (abs(v) < 19.05 * kh_ / 2 - 0.4)
        if not inside.any():
            continue
        if o.active_material and o.active_material.get("pk_role") in (
                "keycap glass", "stem", "display face", "display decal"):
            z0 = loc[inside, 2].min()
            zmin = z0 if zmin is None else min(zmin, z0)
        sel.append((o, m, loc, inside))
    assert zmin is not None, f"no keycap glass under {label}"
    for o, m, loc, inside in sel:
        mv = inside & (loc[:, 2] >= zmin - 0.05)
        if not mv.any():
            continue
        if o.data.users > 1:
            o.data = o.data.copy()
        loc2 = loc.copy()
        loc2[mv, 2] -= depth_mm
        mi = np.linalg.inv(m)
        o.data.vertices.foreach_set("co", (loc2 @ mi[:3, :3].T + mi[:3, 3]).ravel())
        o.data.update()
    print("press", label, depth_mm, "mm,", len(sel), "meshes")


if os.environ.get("PK_PRESS"):                     # "row,col:mm[;...]": keys held down
    for _p in os.environ["PK_PRESS"].split(";"):
        _l, _mm = _p.split(":")
        try:
            press_key(_l, float(_mm))
        except ValueError:                         # a label with no key cap (3,7: the encoder spot)
            print("press", _l, "skipped: no key there")
AIM = os.environ.get("PK_AIM_KEY")                 # "row,col": aim at that key's display instead (a close-up);
if AIM:                                            # fx, fy then shift the aim by that many key pitches (19 mm)
    import numpy as np
    import keymatch
    _s = "left" if int(AIM.split(",")[0]) < 5 else "right"
    _r, _b = half(_s)
    _kb = textured_parts.board_keys(_b)
    (_tx, _ty), _dz = textured_parts.fit(_r, _kb)
    _kle = [k for k in keymatch.kle_keys(screens.KLE) if (int(k[0].split(",")[0]) < 5) == (_s == "left")]
    _labels, _ = keymatch.match(np.array([[x, -y] for x, y, _ in _kb]), _kle)
    _x, _y, _rot = _kb[_labels.index(AIM)]
    _c = textured_parts._rot(np.array([0.0, (textured_parts.DISP_Y0 + textured_parts.DISP_Y1) / 2]), _rot)
    _w = _r.matrix_world @ mathutils.Vector((_c[0] + _x + _tx, _c[1] + _y + _ty, 0))
    tgt.location = (_w.x + (fx - 0.5) * 0.019, _w.y + (fy - 0.5) * 0.019, hi.z)
    print("aim", AIM, _s, tuple(round(v, 4) for v in tgt.location))
cam = sc.camera
cam.data.lens = lens
cam.data.clip_start = 0.005          # the default 0.1 m cuts the front keys at this distance
e, y = math.radians(elev), math.radians(yaw)
cam.location = tgt.location + mathutils.Vector((dist * math.cos(e) * math.sin(y), -dist * math.cos(e) * math.cos(y), dist * math.sin(e)))
if os.environ.get("PK_ROLL"):                       # degrees: turn the camera about its view axis, counter-
    bpy.context.view_layer.update()                # clockwise for positive values (the picture turns the
    _mw = cam.matrix_world.copy()                  # other way); the aim constraint is baked first
    for _c in list(cam.constraints):
        cam.constraints.remove(_c)
    cam.matrix_world = _mw @ mathutils.Matrix.Rotation(math.radians(float(os.environ["PK_ROLL"])), 4, "Z")
def reflector(name, spec, roles):
    """A soft white panel where flat horizontal tops (cap tops, chip tops) mirror it to the
    camera (the camera mirrored in the board plane, 1.6x as far), seen only in reflections
    and only by the parts whose material role is in `roles` (light linking): it adds a
    highlight on them and lights nothing else. spec: "W[,size m]"."""
    _sv = [float(v) for v in spec.split(",")]
    _d = cam.location - tgt.location
    _p = tgt.location + mathutils.Vector((-_d.x, -_d.y, _d.z)) * 1.6
    _ld = bpy.data.lights.new(name, "AREA")
    _ld.shape, _ld.size, _ld.size_y = "RECTANGLE", _sv[1] if len(_sv) > 1 else 0.5, _sv[1] if len(_sv) > 1 else 0.5
    _ld.energy = _sv[0]
    _lo = bpy.data.objects.new(name, _ld)
    sc.collection.objects.link(_lo)
    _lo.location = _p
    _lo.rotation_euler = (tgt.location - _p).to_track_quat("-Z", "Y").to_euler()
    _lo.visible_diffuse = False
    _lo.visible_camera = False
    _coll = bpy.data.collections.new(name + " receivers")
    for _o in [o for s_ in SIDES for o in half(s_)[0].children_recursive]:
        if _o.type == "MESH" and any(sl.material and sl.material.get("pk_role") in roles for sl in _o.material_slots):
            _coll.objects.link(_o)
    _lo.light_linking.receiver_collection = _coll
    print(name, "receivers", len(_coll.objects))


if os.environ.get("PK_SHEEN"):                     # the milky sheen of a room light on clear caps (and the
    reflector("cap sheen", os.environ["PK_SHEEN"], ("keycap glass", "driver chip"))   # chips' flat tops)
if os.environ.get("PK_CHIP_LIGHT"):                # the chips alone: a highlight on them in a dark scene
    reflector("chip light", os.environ["PK_CHIP_LIGHT"], ("driver chip",))
cam.data.dof.use_dof = aperture > 0
if aperture > 0:
    cam.data.dof.focus_object = tgt
    foc = os.environ.get("PK_FOCUS")              # "fx,fy": focus on that display point, not the target
    if foc:
        ffx, ffy = (float(v) for v in foc.split(","))
        fo = bpy.data.objects.new("focus", None)
        sc.collection.objects.link(fo)
        fo.location = (lo.x + ffx * (hi.x - lo.x), lo.y + ffy * (hi.y - lo.y), hi.z)
        cam.data.dof.focus_object = fo
    cam.data.dof.aperture_fstop = aperture
if RGB:
    hues = [float(h) for h in RGB.split(",")]
    # both halves: the hue range split between them, so the rainbow runs across the board
    if len(SIDES) > 1 and len(hues) == 2:
        _hm = (hues[0] + hues[1]) / 2
        side_hues = {"left": [hues[0], _hm], "right": [_hm, hues[1]]}
    else:
        side_hues = {s_: hues for s_ in SIDES}
    spans = []
    for s_ in SIDES:
        print("leds", s_, rgb.leds(*half(s_), side_hues[s_], energy=float(os.environ.get("PK_LED", 0.02))))
        spans.append(rgb.led_span(*half(s_)))
    x0, x1 = min(v[0] for v in spans), max(v[1] for v in spans)
    if float(os.environ.get("PK_GLOW", 300)) > 0:
        rgb.glow("keycap glass", x0, x1, hues, float(os.environ.get("PK_GLOW", 300)))
    fall = os.environ.get("PK_FALLOFF")           # "mm,strength": each cap brighter by its own LED
    if fall:
        r_mm, fs = (float(v) for v in fall.split(","))
        for s_ in SIDES:
            rgb.glow_from_leds(*half(s_), "keycap glass", side_hues[s_], r_mm / 1000, fs,
                               z=float(os.environ.get("PK_LED_Z", 8.0)))
    # debugging: PK_HIDE_ROLES="plate aluminium,diffuser resin". ⚠️ Drop the empty
    # names: "".split(",") is [""], which hid every untagged object (the plate's
    # silkscreen, most of the PCB parts) whenever the variable was unset.
    hide = [r for r in os.environ.get("PK_HIDE_ROLES", "").split(",") if r]
    for o in [o for s_ in SIDES for o in half(s_)[0].children_recursive]:
        if o.active_material and o.active_material.get("pk_role") in hide:
            o.hide_render = True
    if os.environ.get("PK_EMIT"):                 # physically lit: emissive LED squares
        for s_ in SIDES:
            print("emitters", s_, rgb.emitters(*half(s_), side_hues[s_], float(os.environ["PK_EMIT"]),
                                               z=float(os.environ.get("PK_EMIT_Z", 4.4))))
        rgb.clear_diffuser(float(os.environ.get("PK_DIFFUSER_ROUGH", 0.15)))
    flex = os.environ.get("PK_FLEX")              # "dim,roughness": a clear display flex, copper traces shining
    if flex:
        fd, fr = (float(v) for v in flex.split(","))
        rgb.clear_flex(fd, fr)
    if os.environ.get("PK_POWER_LED"):            # W: the red, green and yellow indicator LEDs of both halves
        for side in ("left", "right"):
            sb = os.path.join(textured_parts.REPO, "poly_kybd", f"poly_kybd_split72_{side}.kicad_pcb")
            print("indicators", side, rgb.indicator_leds(bpy.data.objects[f"split72_{side}.wrl"], sb,
                                                         float(os.environ["PK_POWER_LED"])))
            if os.environ.get("PK_CASE_LEDS"):        # strength of the indicators' light in the clear case
                rgb.case_indicator_glow(bpy.data.objects[f"split72_{side}.wrl"], sb, float(os.environ["PK_CASE_LEDS"]))
    case = os.environ.get("PK_CASE_GLOW")          # "h0,h1,strength": light caught in the clear case
    if case:
        c0, c1, cs = (float(v) for v in case.split(","))
        rgb.glow("case PLA", x0, x1, (c0, c1), cs)
if not RGB or RGB_STUDIO:                          # the studio set: floor, windows, props
    cove = os.environ.get("PK_COVE_RGB")           # "r,g,b": a coloured floor (the language photos' purple mat)
    studio.cove(sc, colour=tuple(float(v) for v in cove.split(",")) if cove else (0.9, 0.9, 0.9))
    if os.environ.get("PK_NO_GLOSS_LIGHTS"):       # the studio lights light the scene but are not mirrored:
        for _l in sc.objects:                      # no bright patches on the clear cap tops and the glass
            if _l.type == "LIGHT":
                _l.visible_glossy = False
    if os.environ.get("PK_NO_SEEN_THROUGH"):       # the studio lights are not seen through the clear caps:
        for _l in sc.objects:                      # refracted, they light the caps nearest the camera grey
            if _l.type == "LIGHT" and _l.name != "cove light":
                _l.visible_transmission = False
    wl = os.environ.get("PK_DAY_WORLD")            # "v": a light grey room around the set, so the metal plate
    if wl:                                         # (a mirror) shows white even with PK_NO_GLOSS_LIGHTS
        _w = sc.world.node_tree.nodes["Background"]
        _w.inputs[0].default_value = (float(wl), float(wl), float(wl), 1)
    # PK_WINDOW="azimuth,elevation,energy[,softness_deg,distance[,u,v]]": a sun through a window frame
    # nobody sees; its bars cast soft shadows. Several windows: separate them with ";", and give
    # PK_WINDOW_PANES ("nx,ny,pane_m,bar_m[,wall_m[,inner_h_m[,inner_v_m]]]") the same number of ";" parts (or one for all).
    wins = [w for w in os.environ.get("PK_WINDOW", "").split(";") if w.strip()]
    panes_ = os.environ.get("PK_WINDOW_PANES", "3,2,0.14,0.018").split(";")
    def floor_at(u_, v_):
        """The floor point seen at image point (u_, v_) (0..1, from the bottom left)."""
        fl = bpy.data.objects["cove"]
        fz = min((fl.matrix_world @ mathutils.Vector(c)).z for c in fl.bound_box)   # the cove curves up behind: its floor is its lowest point
        bpy.context.view_layer.update()
        fr = [sc.camera.matrix_world @ c for c in sc.camera.data.view_frame(scene=sc)]   # tr, br, bl, tl
        pt = fr[2].lerp(fr[1], u_).lerp(fr[3].lerp(fr[0], u_), v_)
        eye = sc.camera.matrix_world.translation
        ray = pt - eye
        return eye + ray * ((fz - eye.z) / ray.z)
    fsuns = []                                     # (direction to sun, its floor-only blocker collection)
    for k_, win in enumerate(wins):
        _v = [float(v) for v in win.split(",")]
        az, el, en = math.radians(_v[0]), math.radians(_v[1]), _v[2]
        soft = _v[3] if len(_v) > 3 else 3.0
        dist = _v[4] if len(_v) > 4 else 0.45
        d_ = mathutils.Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
        sun = bpy.data.lights.new(f"window sun {k_}", "SUN")
        sun.energy, sun.angle = en, math.radians(soft)
        sun.color = tuple(float(v) for v in os.environ.get("PK_WINDOW_RGB", "1.0,0.97,0.92").split(","))
        so = bpy.data.objects.new(f"window sun {k_}", sun)
        so.rotation_euler = (-d_).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(so)
        so.visible_glossy = False                  # no sun disc mirrored in the cap tops
        frame = bpy.data.objects.new(f"window frame {k_}", None)
        # optional 6th/7th values u,v: the frame's shadow is centred on that image point
        frame.location = (floor_at(_v[5], _v[6]) if len(_v) > 6 else tgt.location) + d_ * dist
        if os.environ.get("PK_WINDOW_WALL", "1") == "1":
            # upright in a wall facing the sun's azimuth: a low sun throws the panes as long,
            # skewed parallelograms, not a square grid laid over the board
            n_ = mathutils.Vector((d_.x, d_.y, 0)).normalized()
            x_ = mathutils.Vector((0, 0, 1)).cross(n_).normalized()
            frame.matrix_world = mathutils.Matrix((
                (x_.x, 0, n_.x, frame.location.x),
                (x_.y, 0, n_.y, frame.location.y),
                (x_.z, 1, n_.z, frame.location.z),
                (0, 0, 0, 1)))
        else:
            frame.rotation_euler = d_.to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(frame)
        _ps = panes_[min(k_, len(panes_) - 1)].strip()
        bars = []
        if _ps != "0":                             # "0": no frame, a plain light (for furniture props)
            _p = [float(v) for v in _ps.split(",")]
            nx, ny, pane, bar = int(_p[0]), int(_p[1]), _p[2], _p[3]
            W_, H_ = nx * pane, ny * pane
            mid_h = _p[5] if len(_p) > 5 else bar      # 6th value: the inner horizontal bar's width,
            mid_v = _p[6] if len(_p) > 6 else bar      # 7th: the inner vertical bars' width
            bars = [(-W_ / 2 + i * pane, 0, bar if i in (0, nx) else mid_v, H_ + bar) for i in range(nx + 1)]
            bars += [(0, -H_ / 2 + j * pane, W_ + bar, bar if j in (0, ny) else mid_h) for j in range(ny + 1)]
            if len(_p) > 4 and _p[4] > 0:          # 5th value: a wall that wide around the opening, so
                ww = _p[4]                         # the sun only comes in through the window
                bars += [(0, H_ / 2 + ww / 2, W_ + 2 * ww, ww), (0, -H_ / 2 - ww / 2, W_ + 2 * ww, ww),
                         (W_ / 2 + ww / 2, 0, ww, H_), (-W_ / 2 - ww / 2, 0, ww, H_)]
        blk = None
        if os.environ.get("PK_WINDOW_BOARD_SHADOW", "1") == "0":
            # two suns from one window: this one lights everything but the floor, with normal
            # shadows (the keys still shade the plate); a twin lights only the floor and only
            # the bars block it, so the board throws no hard sun silhouette on the floor
            floor = bpy.data.objects["cove"]
            rx = bpy.data.collections.new(f"window {k_} not floor")
            rx.objects.link(floor)
            rx.collection_objects[0].light_linking.link_state = "EXCLUDE"
            so.light_linking.receiver_collection = rx
            sun2 = sun.copy()                      # PK_WINDOW_FLOOR_GAIN: the floor's sun brighter than
            sun2.energy *= float(os.environ.get("PK_WINDOW_FLOOR_GAIN", 1.0))   # the board's, for darker floor shadows
            so2 = bpy.data.objects.new(f"window sun {k_} floor", sun2)
            so2.rotation_euler = so.rotation_euler
            sc.collection.objects.link(so2)
            so2.visible_glossy = False
            rf = bpy.data.collections.new(f"window {k_} floor")
            rf.objects.link(floor)
            so2.light_linking.receiver_collection = rf
            blk = bpy.data.collections.new(f"window {k_} blockers")
            so2.light_linking.blocker_collection = blk
            fsuns.append((d_, blk))
        for i, (bx, by, bw, bh) in enumerate(bars):
            me = bpy.data.meshes.new(f"window {k_} bar {i}")
            hw, hh = bw / 2, bh / 2
            me.from_pydata([(bx - hw, by - hh, 0), (bx + hw, by - hh, 0), (bx + hw, by + hh, 0), (bx - hw, by + hh, 0)],
                           [], [(0, 1, 2, 3)])
            ob = bpy.data.objects.new(f"window {k_} bar {i}", me)
            ob.parent = frame
            sc.collection.objects.link(ob)
            if blk:
                blk.objects.link(ob)
            if not os.environ.get("PK_WINDOW_SHOW"):   # PK_WINDOW_SHOW=1: see the frame, to place it
                ob.visible_camera = ob.visible_glossy = ob.visible_transmission = False
                ob.visible_diffuse = False         # it only blocks the sun: no bounce, no shape in a mirror
    # PK_PROPS="window,u,v,height,size,turn_deg,shape;...": an open shape ("ring", "tri" or
    # "square" frame, `size` m across, or a solid "block" panel) held `height` m above the floor on the line to that
    # window's sun, so its shadow lands at image point (u,v) (0..1, from the bottom left).
    # Close to the floor the shadow is small and sharper than the window bars'. Needs
    # PK_WINDOW_BOARD_SHADOW=0: props block only the floor sun, so they never shade the board.
    for j_, pr in enumerate(p for p in os.environ.get("PK_PROPS", "").split(";") if p.strip()):
        _f = pr.split(",")
        _q = [float(v) for v in _f[:6]]
        shape = _f[6].strip() if len(_f) > 6 else "ring"
        kw, size, turn = int(_q[0]), _q[4], math.radians(_q[5] if len(_q) > 5 else 0)
        d_, blk = fsuns[kw]
        base = floor_at(_q[1], _q[2])
        pos = base + d_ / d_.z * _q[3]
        # a flat frame in a plane facing the sun: outer and inner outline joined by quads
        if shape == "block":                       # a solid size x 2*size panel: the side of a cabinet
            ct, st = math.cos(turn), math.sin(turn)
            verts = [((x * ct - y * st) * size / 2, (x * st + y * ct) * size, 0)
                     for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            faces = [(0, 1, 2, 3)]
        else:
            n_side = {"ring": 48, "tri": 3, "square": 4}[shape]
            r_out = size / 2
            r_in = r_out * (0.72 if shape == "ring" else 0.6)
            verts = []
            for i in range(n_side):
                a = turn + 2 * math.pi * i / n_side
                verts.append((r_out * math.cos(a), r_out * math.sin(a), 0))
                verts.append((r_in * math.cos(a), r_in * math.sin(a), 0))
            faces = [(2 * i, 2 * ((i + 1) % n_side), 2 * ((i + 1) % n_side) + 1, 2 * i + 1) for i in range(n_side)]
        me = bpy.data.meshes.new(f"prop {j_}")
        me.from_pydata(verts, [], faces)
        ob = bpy.data.objects.new(f"prop {j_}", me)
        ob.location = pos
        ob.rotation_euler = d_.to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(ob)
        blk.objects.link(ob)
        if not os.environ.get("PK_WINDOW_SHOW"):
            ob.visible_camera = ob.visible_glossy = ob.visible_transmission = ob.visible_diffuse = False
    # PK_FIRE="dx,dy,dz,watts,radius[;...]": a fireplace off the set, a warm sphere light at the
    # target + (dx,dy,dz) m (PK_FIRE_RGB, default deep orange). Unlike a window sun it falls off
    # across the board, so the near half glows and the far one stays dark. Not seen by the
    # camera; seen in the cap tops. PK_PASSES puts each fire light in its own light group
    # ("fire<k>"), so the video can flicker it without a render per frame.
    for k_, fz in enumerate(f for f in os.environ.get("PK_FIRE", "").split(";") if f.strip()):
        _q = [float(v) for v in fz.split(",")]
        fl_ = bpy.data.lights.new(f"fire {k_}", "POINT")
        fl_.energy, fl_.shadow_soft_size = _q[3], _q[4]
        fl_.color = tuple(float(v) for v in os.environ.get("PK_FIRE_RGB", "1.0,0.42,0.12").split(","))
        fo_ = bpy.data.objects.new(f"fire {k_}", fl_)
        fo_.location = tgt.location + mathutils.Vector(_q[:3])
        sc.collection.objects.link(fo_)
        fo_.visible_camera = False
        if hasattr(fo_, "lightgroup"):
            fo_.lightgroup = f"fire{k_}"
    # PK_TWIG="u,v,turn_deg[,length_m[,seed]]": a fir twig lying on the desk (promo2/twig.py),
    # its stem starting at image point (u,v) (0..1, from the bottom left), pointing turn_deg
    # in the floor plane (0 = to the right)
    for tw_ in (t for t in os.environ.get("PK_TWIG", "").split(";") if t.strip()):
        _q = [float(v) for v in tw_.split(",")]
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "promo2"))
        import twig as _twig
        _b = floor_at(_q[0], _q[1])
        _twig.build(bpy, (_b.x, _b.y), math.radians(_q[2]), _b.z,
                    length=_q[3] if len(_q) > 3 else 0.30, seed=int(_q[4]) if len(_q) > 4 else 7)
    if os.environ.get("PK_COVE_ENERGY"):           # scale the floor's own light, so the suns' shadows on
        bpy.data.objects["cove light"].data.energy *= float(os.environ["PK_COVE_ENERGY"])   # it do not clip to white
    cl = os.environ.get("PK_COVE_LIGHT")           # "dx,dy,dz,size[,energy]": the floor's own light moved to
    if cl:                                         # the target + (dx,dy,dz) m and aimed at it, smaller, so the
        _c = [float(v) for v in cl.split(",")]     # board casts a light shadow on the floor behind it
        lo = bpy.data.objects["cove light"]
        lo.location = tgt.location + mathutils.Vector(_c[:3])
        lo.rotation_euler = (tgt.location - lo.location).to_track_quat("-Z", "Y").to_euler()
        lo.data.size = lo.data.size_y = _c[3]
        if len(_c) > 4:
            lo.data.energy = _c[4]
    grain = os.environ.get("PK_COVE_GRAIN")        # "cells_per_m,depth[,x_density]": a leather-like grain on
    if grain:                                      # the floor (the faux-leather desk mat of the photos);
        _g = [float(v) for v in grain.split(",")]  # x_density > 1 packs the cells closer along x only
        g_scale, g_depth = _g[0], _g[1]
        g_x = _g[2] if len(_g) > 2 else 1.0
        cm = bpy.data.objects["cove"].active_material
        nt = cm.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        stretch = nt.nodes.new("ShaderNodeMapping")
        stretch.inputs["Scale"].default_value = (g_x, 1.0, 1.0)
        nt.links.new(tc.outputs["Object"], stretch.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")             # the pebbled cells, edges pressed in
        vor.feature = "DISTANCE_TO_EDGE"
        vor.inputs["Scale"].default_value = g_scale
        noi = nt.nodes.new("ShaderNodeTexNoise")               # cells of uneven size and depth
        noi.inputs["Scale"].default_value = g_scale * 0.35
        noi.inputs["Detail"].default_value = 4.0
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY_ADD"
        mix.inputs[1].default_value = 0.35
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = g_depth
        bump.inputs["Distance"].default_value = 0.0004
        nt.links.new(stretch.outputs["Vector"], vor.inputs["Vector"])
        nt.links.new(stretch.outputs["Vector"], noi.inputs["Vector"])
        nt.links.new(noi.outputs["Fac"], mix.inputs[0])
        nt.links.new(vor.outputs["Distance"], mix.inputs[2])
        nt.links.new(mix.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.5           # leather has a soft sheen
    clouds = os.environ.get("PK_COVE_CLOUDS")      # "patches_per_m,darkness": uneven soft shadows on the
    if clouds:                                     # floor, as clouds or a window frame would cast
        c_scale, c_dark = (float(v) for v in clouds.split(","))
        cm = bpy.data.objects["cove"].active_material
        nt = cm.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        cn = nt.nodes.new("ShaderNodeTexNoise")
        cn.inputs["Scale"].default_value = c_scale
        cn.inputs["Detail"].default_value = 2.0
        cn.inputs["Roughness"].default_value = 0.45
        ramp = nt.nodes.new("ShaderNodeValToRGB")              # mid-grey noise -> mostly lit, a few dark patches
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.38, 0.62
        ramp.color_ramp.elements[0].color = (1 - c_dark, 1 - c_dark, 1 - c_dark, 1)
        ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs[6].default_value = bsdf.inputs["Base Color"].default_value[:]
        nt.links.new(tc.outputs["Object"], cn.inputs["Vector"])
        nt.links.new(cn.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], mul.inputs[7])
        nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    mat_grid = os.environ.get("PK_MAT_GRID")       # "r,g,b": a cutting mat of that colour under the board,
    if mat_grid:                                   # pale lines every 10 mm, wider ones every 50 mm
        _mg = [float(v) for v in mat_grid.split(",")]
        base = tuple(_mg[:3])                      # three more values: the lines' colour
        line_rgb = tuple(_mg[3:6]) if len(_mg) >= 6 else (0.62, 0.68, 0.45)
        bpy.ops.mesh.primitive_plane_add(size=0.8, location=(tgt.location.x, tgt.location.y, 0.0004))
        mat_o = bpy.context.active_object
        mat_o.name = "cutting mat"
        m = bpy.data.materials.new("cutting mat")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.75
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        line = None
        for step, half in ((0.010, 0.00025), (0.050, 0.0005)):
            for axis in ("X", "Y"):
                md = nt.nodes.new("ShaderNodeMath"); md.operation = "PINGPONG"; md.inputs[1].default_value = step / 2
                nt.links.new(sep.outputs[axis], md.inputs[0])
                lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = half
                nt.links.new(md.outputs[0], lt.inputs[0])
                if line is None:
                    line = lt
                else:
                    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
                    nt.links.new(line.outputs[0], mx.inputs[0]); nt.links.new(lt.outputs[0], mx.inputs[1])
                    line = mx
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*base, 1); mix.inputs[7].default_value = (*line_rgb, 1)
        nt.links.new(line.outputs[0], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        mat_o.data.materials.append(m)
    # PK_FLAG="w,h": a larger black card in the caps' mirror direction (less studio light on the caps)
    _flag = studio.flag(sc, **({"size": tuple(float(v) for v in os.environ["PK_FLAG"].split(","))} if os.environ.get("PK_FLAG") else {}))
    # studio.flag() mirrors the camera about the scene's origin; a close-up of one half
    # looks at a point far from it, so the card is moved into the cap tops' mirror
    # direction as seen from the target, and turned to face it
    _v = cam.location - tgt.location
    _d = mathutils.Vector((-_v.x, -_v.y, _v.z)).normalized()
    _flag.location = tgt.location + _d * 1.13
    _flag.rotation_euler = (tgt.location - _flag.location).to_track_quat("-Y", "Z").to_euler()
    studio.white_look(sc)
sc.cycles.filter_width = 1.0
sc.cycles.samples = samples
# PK_ASPECT=<height/width> frames another aspect than 16:9 (766/1129 for the emoji-layer photo)
sc.render.resolution_x, sc.render.resolution_y = width, int(round(width * float(os.environ.get("PK_ASPECT", 9 / 16))))
sc.render.resolution_percentage = 100
sc.render.filepath = out
border = os.environ.get("PK_BORDER")
if border:
    x0, y0, x1, y1 = (float(v) for v in border.split(","))
    sc.render.use_border, sc.render.use_crop_to_border = True, True
    sc.render.border_min_x, sc.render.border_max_x = x0, x1
    sc.render.border_min_y, sc.render.border_max_y = 1 - y1, 1 - y0
bloom = os.environ.get("PK_BLOOM")               # "threshold,mix": a soft glow around the lit legends
if bloom:
    bv = [float(v) for v in bloom.split(",")]
    th, mix = bv[0], bv[1]
    gsize = int(bv[2]) if len(bv) > 2 else 8      # a third value: the glow's size (6..9, 9 the widest haze)
    sc.use_nodes = True
    nt = sc.node_tree
    rl = nt.nodes.get("Render Layers") or nt.nodes.new("CompositorNodeRLayers")
    comp = nt.nodes.get("Composite") or nt.nodes.new("CompositorNodeComposite")
    g = nt.nodes.new("CompositorNodeGlare")
    g.glare_type, g.quality, g.threshold, g.mix, g.size = "FOG_GLOW", "HIGH", th, mix, gsize
    nt.links.new(rl.outputs["Image"], g.inputs["Image"])
    nt.links.new(g.outputs["Image"], comp.inputs["Image"])
passes = os.environ.get("PK_PASSES")              # a directory: the light split into light groups for
if passes:                                         # a tuning page (studio lights and world, the floor's cove
    vl = sc.view_layers[0]                         # light, the cap sheen, the lit legends), each denoised,
    groups = ("studio", "floor", "sheen", "legends")   # as half-float EXRs, beside the combined image
    groups += tuple(o.lightgroup for o in sc.objects if o.name.startswith("fire ") and o.type == "LIGHT")
    # the key LEDs (PK_EMIT squares) and the caps' glow in "leds", so a video can colour and
    # flicker the backlight per key without a render per frame (PK_EMIT_WHITE renders it white)
    _leds = [o for o in sc.objects if o.name.startswith("led emitter")
             or (o.type == "MESH" and o.active_material and o.active_material.get("pk_role") == "keycap glass"
                 and os.environ.get("PK_EMIT"))]
    if _leds:
        groups += ("leds",)
    for g_ in groups:
        if g_ not in vl.lightgroups:
            vl.lightgroups.add(name=g_)
    for o in sc.objects:
        if o.type == "LIGHT" and not o.name.startswith("fire "):   # a fire light keeps its own group
            o.lightgroup = "sheen" if o.name == "cap sheen" else ("floor" if o.name == "cove light" else "studio")
        elif o.type == "MESH" and ("lit legends" in o.name or "status" in o.name.lower()
                                   or "driver chips" in o.name):   # the chips' glow with the screens
            o.lightgroup = "legends"
        elif o in _leds:
            o.lightgroup = "leds"
    if sc.world:
        sc.world.lightgroup = "studio"
    vl.cycles.denoising_store_passes = True
    if "mat" not in vl.aovs:                       # a mask of the cutting mat (PK_MAT_GRID), filtered like
        vl.aovs.add().name = "mat"                 # the image, so a page can recolour the mat alone
        vl.aovs["mat"].type = "VALUE"
    if "capedge" not in vl.aovs:                   # where a cap's glass meets the eye at a grazing angle (its
        vl.aovs.add().name = "capedge"             # bevelled edges and corners), for a page to add the light a
        vl.aovs["capedge"].type = "VALUE"          # lit display scatters into its cap
    for _m in bpy.data.materials:
        if _m.get("pk_role") == "keycap glass" and _m.use_nodes:
            _lw = _m.node_tree.nodes.new("ShaderNodeLayerWeight")
            _lw.inputs["Blend"].default_value = 0.35
            _ce = _m.node_tree.nodes.new("ShaderNodeOutputAOV")
            _ce.name = "capedge"
            _m.node_tree.links.new(_lw.outputs["Facing"], _ce.inputs["Value"])
    _mm = bpy.data.materials.get("cutting mat")
    if _mm:
        _aov = _mm.node_tree.nodes.new("ShaderNodeOutputAOV")
        _aov.name = "mat"                         # (in 4.1 the AOV name is the node's `name`)
        _aov.inputs["Value"].default_value = 1.0
    sc.use_nodes = True
    nt = sc.node_tree
    rl = nt.nodes.get("Render Layers") or nt.nodes.new("CompositorNodeRLayers")
    fo = nt.nodes.new("CompositorNodeOutputFile")
    fo.base_path = passes
    fo.format.file_format, fo.format.color_depth = "OPEN_EXR", "16"
    fo.file_slots.clear()
    for name in ("Image", "mat", "capedge") + tuple("Combined_" + g_ for g_ in groups):
        fo.file_slots.new(name)
        src = rl.outputs[name]
        # the light group passes are not denoised by Cycles; the legends' pass stays raw, since
        # the denoiser smooths the displays' pixel grid (PK_RASTER) away
        if name.startswith("Combined_") and name != "Combined_legends":
            dn = nt.nodes.new("CompositorNodeDenoise")
            nt.links.new(src, dn.inputs["Image"])
            nt.links.new(rl.outputs["Denoising Normal"], dn.inputs["Normal"])
            nt.links.new(rl.outputs["Denoising Albedo"], dn.inputs["Albedo"])
            src = dn.outputs["Image"]
        nt.links.new(src, fo.inputs[name])
if TUNE:                                           # every other emitter and the world in "scene"; the image
    vl = sc.view_layers[0]                         # carries the marks at TUNE_K, which a page can ignore
    groups = ["scene"] + sorted(set(MARKS.values()))
    for g_ in groups:
        if g_ not in vl.lightgroups:
            vl.lightgroups.add(name=g_)
    for o in sc.objects:
        o.lightgroup = MARKS.get(o.name, "scene")
    if sc.world:
        sc.world.lightgroup = "scene"
    vl.cycles.denoising_store_passes = True
    sc.use_nodes = True
    nt = sc.node_tree
    rl = nt.nodes.get("Render Layers") or nt.nodes.new("CompositorNodeRLayers")
    fo = nt.nodes.new("CompositorNodeOutputFile")
    fo.base_path = TUNE
    fo.format.file_format, fo.format.color_depth = "OPEN_EXR", "32"
    fo.file_slots.clear()
    for name in ["Image"] + ["Combined_" + g_ for g_ in groups[1:]]:
        fo.file_slots.new(name)
        src = rl.outputs[name]
        if name != "Image":
            dn = nt.nodes.new("CompositorNodeDenoise")
            nt.links.new(src, dn.inputs["Image"])
            nt.links.new(rl.outputs["Denoising Normal"], dn.inputs["Normal"])
            nt.links.new(rl.outputs["Denoising Albedo"], dn.inputs["Albedo"])
            src = dn.outputs["Image"]
        nt.links.new(src, fo.inputs[name])
if MAP:
    # every material emits black except the key displays (the code atlas as is) and the clear
    # caps (pure refraction, one deterministic path); no lights, no compositor, raw values
    for o_ in [o_ for o_ in sc.objects if o_.type == "LIGHT"]:
        bpy.data.objects.remove(o_)
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt_ = m.node_tree
        o_ = next((n for n in nt_.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if o_ is None:
            continue
        for s_ in ("Surface", "Volume"):
            for link in list(o_.inputs[s_].links):
                nt_.links.remove(link)
        if m.get("pk_role") == "keycap glass":
            rf = nt_.nodes.new("ShaderNodeBsdfRefraction")
            rf.inputs["Roughness"].default_value = 0.0
            rf.inputs["IOR"].default_value = 1.49
            rf.inputs["Color"].default_value = (1, 1, 1, 1)
            nt_.links.new(rf.outputs[0], o_.inputs["Surface"])
        elif m.name.startswith("lit status "):
            # the 128x64 status panel, as eden_view.py maps it: uv = the quad's own uv with
            # the top row at G = 0; id = cell 126 (left) or 127 (right), past every key cell
            em = nt_.nodes.new("ShaderNodeEmission")
            em.inputs["Strength"].default_value = 1.0
            if MAP == "uv":
                sep = nt_.nodes.new("ShaderNodeSeparateXYZ")
                nt_.links.new(nt_.nodes.new("ShaderNodeTexCoord").outputs["UV"], sep.inputs[0])
                inv = nt_.nodes.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                nt_.links.new(sep.outputs["Y"], inv.inputs[1])
                col = nt_.nodes.new("ShaderNodeCombineColor")
                nt_.links.new(sep.outputs["X"], col.inputs[0])
                nt_.links.new(inv.outputs[0], col.inputs[1])
                col.inputs[2].default_value = 1.0
                nt_.links.new(col.outputs[0], em.inputs["Color"])
            else:
                n_ = 126 + m.name.endswith("right")
                em.inputs["Color"].default_value = ((n_ + 0.5) / 128, 0, 1, 1)
            nt_.links.new(em.outputs[0], o_.inputs["Surface"])
        elif m.name == f"lit legends {atlas}":
            tx = next(n for n in nt_.nodes if n.type == "TEX_IMAGE")
            tx.image = bpy.data.images[atlas]
            tx.image.colorspace_settings.name = "Non-Color"
            tx.interpolation = "Closest"
            em = nt_.nodes.new("ShaderNodeEmission")
            em.inputs["Strength"].default_value = 1.0
            nt_.links.new(tx.outputs["Color"], em.inputs["Color"])
            nt_.links.new(em.outputs[0], o_.inputs["Surface"])
        else:
            em = nt_.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (0, 0, 0, 1)
            nt_.links.new(em.outputs[0], o_.inputs["Surface"])
    if sc.world:
        sc.world.use_nodes = False
        sc.world.color = (0, 0, 0)
    sc.use_nodes = False
    sc.cycles.caustics_refractive = True
    sc.cycles.use_denoising = False
    sc.cycles.filter_width = 0.01
    sc.cycles.samples = 1
    sc.cycles.use_adaptive_sampling = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_x *= 2                    # twice the image's resolution: the compositor averages down
    sc.render.resolution_y *= 2
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.render.image_settings.color_mode = "RGB"
bpy.ops.render.render(write_still=True)
