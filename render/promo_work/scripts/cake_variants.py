import json, sys, numpy as np
sys.path.insert(0, "/home/user/PolyKybdHost")
from polyhost.services import key_drawing as kd
from PIL import Image, ImageDraw, ImageFont
S = "/tmp/claude-0/s/228906983877/scratchpad/story/sv48"
plan = json.load(open(S + "/plan.json")); labels = plan["labels"]
st = np.load(S + "/states.npz")
cake = np.unpackbits(st["cake"], axis=-1)[labels.index("1,1")].astype(bool)   # ~cake (lit)
cake_plain = ~cake

def letter(ch, invert=False, weight=2, extra=()):
    offs = [(-dx, dy) for dx in range(weight + 1) for dy in range(weight + 1)]
    base = [{"rect": [0, 0, 72, 40], "fill": True}] if invert else []
    return kd.render(base + list(extra) + [{"text": ch, "at": [36 + dx, 20 + dy], "size": 40, "align": "center",
                     "valign": "middle", **({"erase": True} if invert else {})} for dx, dy in offs])[0].astype(bool)

def check(invert=False):
    e = {"erase": True} if invert else {}
    base = [{"rect": [0, 0, 72, 40], "fill": True}] if invert else []
    return kd.render(base + [{"line": [22, 21, 32, 31], "width": 5, **e}, {"line": [32, 31, 52, 9], "width": 5, **e}])[0].astype(bool)

FRAME = [{"rect": [0, 0, 72, 40], "fill": False, "width": 2}]
INSET = [{"rect": [3, 3, 66, 34], "fill": False, "width": 1, "erase": True}]
def bulbs(i, row):
    sh = []
    xs = range(4, 72, 9)
    if row == 0: sh += [{"ellipse": [x, 1, 3, 3], "fill": True} for x in xs]
    if row == 1: sh += [{"ellipse": [x, 36, 3, 3], "fill": True} for x in xs]
    if i == 0: sh += [{"ellipse": [1, y, 3, 3], "fill": True} for y in range(4, 40, 9)]
    if i == 5: sh += [{"ellipse": [68, y, 3, 3], "fill": True} for y in range(4, 40, 9)]
    return sh

R1 = ["🎂", "C", "A", "K", "E", "🎂"]
V = {}
V["A  current style in capitals: lit keys, letters cut out"] = [
    [cake if c == "🎂" else letter(c, True) for c in R1],
    [letter(c, True) for c in "!DONE!"]]
V["B  sign board: dark keys, white capitals, a frame on each key"] = [
    [cake_plain | kd.render(FRAME)[0].astype(bool) if c == "🎂" else letter(c, False, 2, FRAME) for c in R1],
    [letter(c, False, 2, FRAME) for c in "!DONE!"]]
V["C  marquee: white capitals, a ring of bulbs around the block"] = [
    [cake_plain | kd.render(bulbs(i, 0))[0].astype(bool) if c == "🎂" else letter(c, False, 2, bulbs(i, 0)) for i, c in enumerate(R1)],
    [letter(c, False, 2, bulbs(i, 1)) for i, c in enumerate("!DONE!")]]
V["D  tiles: lit keys with an inset line, letters cut out"] = [
    [cake & ~kd.render(INSET)[0].astype(bool) if c == "🎂" else letter(c, True, 2, INSET) for c in R1],
    [letter(c, True, 2, INSET) for c in "!DONE!"]]
V["E  two-tone: CAKE lit, DONE dark between two check marks"] = [
    [cake if c == "🎂" else letter(c, True) for c in R1],
    [check() if c == "!" else letter(c, False) for c in "!DONE!"]]

SC, GAP = 4, 14
fnt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
kw, kh = 72 * SC, 40 * SC
bw, bh = 6 * kw + 5 * GAP, 2 * kh + GAP
img = Image.new("RGB", (bw + 80, len(V) * (bh + 90) + 20), (24, 24, 28))
d = ImageDraw.Draw(img)
for vi, (name, rows) in enumerate(V.items()):
    y0 = 20 + vi * (bh + 90)
    d.text((40, y0), name, font=fnt, fill=(240, 240, 240))
    for r, row in enumerate(rows):
        for c, a in enumerate(row):
            px = Image.fromarray(np.where(a, 255, 0).astype(np.uint8)).resize((kw, kh), Image.NEAREST)
            col = Image.merge("RGB", [px.point(lambda v: v * 0.55), px.point(lambda v: v * 0.85), px])
            x, y = 40 + c * (kw + GAP), y0 + 50 + r * (kh + GAP)
            d.rectangle((x - 4, y - 4, x + kw + 3, y + kh + 3), fill=(60, 60, 66))
            img.paste(col, (x, y))
img.save(sys.argv[1])
