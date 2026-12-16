"""Five ideas for the cake reminder across many key screens, drawn at the screens' own
72x40 1-bit resolution: one big canvas in key-pitch coordinates (a screen every 100 px
across and down), each key showing its 72x40 window of it (what draw_key's bitmap shape
would send per key). The mock-up shows the screens in the board's blue on dark caps."""
import math
from PIL import Image, ImageDraw, ImageFont

OUT = "/tmp/claude-0/s/228906983877/scratchpad/cake"
B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
PX, PY, SW, SH = 100, 100, 72, 40          # key pitch; screen size
BLUE, CAP, BG = (90, 175, 245), (24, 22, 30), (8, 8, 10)
S = 3                                       # mock-up scale


def font(n):
    return ImageFont.truetype(B, n)


def board(canvas, cols, rows, title, split=None):
    """Cut the canvas into key windows and lay them out as caps on a dark board."""
    w, h = cols * PX * S + 40, rows * PY * S + 90
    if split:
        w += split * S
    im = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(im)
    d.text((20, 18), title, font=font(30), fill=(235, 235, 235))
    for r in range(rows):
        for c in range(cols):
            ox = 20 + c * PX * S + (split * S if split and c >= cols // 2 else 0)
            oy = 70 + r * PY * S
            d.rounded_rectangle((ox, oy, ox + 92 * S, oy + 92 * S), 10, fill=CAP, outline=(60, 50, 70), width=2)
            x0, y0 = c * PX + (PX - SW) // 2, r * PY + 20
            win = canvas.crop((x0, y0, x0 + SW, y0 + SH)).point(lambda v: 255 if v > 127 else 0)
            col = Image.new("RGB", (SW, SH), (0, 0, 0))
            col.paste(Image.new("RGB", (SW, SH), BLUE), mask=win)
            sx, sy = ox + (92 * S - SW * S) // 2, oy + 12 * S
            im.paste(col.resize((SW * S, SH * S), Image.NEAREST), (sx, sy))
    return im


def canvas(cols, rows):
    c = Image.new("L", (cols * PX, rows * PY), 0)
    return c, ImageDraw.Draw(c)


def strip(frames, name, gap=24):
    w = max(f.width for f in frames)
    out = Image.new("RGB", (w, sum(f.height for f in frames) + gap * (len(frames) - 1)), (40, 40, 44))
    y = 0
    for f in frames:
        out.paste(f, (0, y)); y += f.height + gap
    out.save(f"{OUT}/{name}.png")


# 1. one big cake across 6 x 4 keys: candles with flames on the top row, three layers with
#    icing drips, a plate; flames flicker (two frames)
def big_cake(flick):
    c, d = canvas(6, 4)
    for i, x in enumerate(range(110, 520, 80)):
        d.rectangle((x, 40, x + 12, 95), fill=255)                         # candle
        fy = 18 + (4 if (i + flick) % 2 else 0)
        d.polygon([(x + 6, fy), (x - 4, fy + 22), (x + 6, fy + 30), (x + 16, fy + 22)], fill=255)  # flame
    d.rounded_rectangle((60, 105, 540, 185), 12, outline=255, width=6)      # top layer
    for x in range(80, 530, 40):
        d.ellipse((x, 100, x + 26, 140), fill=255)                         # icing drips
    d.rounded_rectangle((40, 195, 560, 285), 12, fill=255)                  # middle layer (solid)
    for x in range(60, 545, 30):
        d.line((x, 215, x + 15, 265), fill=0, width=5)                      # stripes
    d.rounded_rectangle((25, 295, 575, 360), 10, outline=255, width=6)      # bottom layer
    d.text((300, 327), "DONE!", font=font(44), fill=255, anchor="mm")
    d.rectangle((0, 372, 600, 384), fill=255)                               # plate
    return board(c, 6, 4, "1  One big cake across 24 keys, the candles flickering")


if __name__ == "__main__": strip([big_cake(0), big_cake(1)], "idea1_big_cake")


# 2. candles that go out: one candle per key on the top row, the message on the rows below;
#    the flames go out left to right, leaving smoke curls, then DONE inverts
def candles(out_n, inv):
    c, d = canvas(6, 3)
    for k in range(6):
        x = k * PX + 50
        d.rectangle((x - 6, 40, x + 6, 58), fill=255)
        if k >= out_n:
            d.polygon([(x, 21), (x - 7, 33), (x, 39), (x + 7, 33)], fill=255)
        else:
            for j in range(3):                                              # smoke
                d.arc((x - 6 + (j % 2) * 6, 18 - j * 4, x + 6 + (j % 2) * 6, 30 - j * 4), 90, 270, fill=255, width=2)
    for k, ch in enumerate("CAKE  "):
        d.text((k * PX + 50, 140), ch, font=font(34), fill=255, anchor="mm")
    for k, ch in enumerate("DONE!!"[:5] + " "):
        x0 = k * PX + 14
        if inv and ch != " ":
            d.rectangle((x0, 220, x0 + SW - 1, 220 + SH - 1), fill=255)
        d.text((k * PX + 50, 240), ch, font=font(34), fill=0 if inv and ch != " " else 255, anchor="mm")
    return board(c, 6, 3, f"2  Candles go out one by one ({out_n}/6), then DONE lights up")


if __name__ == "__main__": strip([candles(0, False), candles(3, False), candles(6, True)], "idea2_candles")


# 3. a timer ring across 4 x 3 keys filling up to 15:00, the cake in the middle, then full
def timer(frac):
    c, d = canvas(4, 3)
    cx, cy, r = 200, 150, 125
    d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * frac, fill=255, width=22)
    for a in range(0, 360, 30):                                             # ticks
        t = math.radians(a - 90)
        d.line((cx + (r + 18) * math.cos(t), cy + (r + 18) * math.sin(t),
                cx + (r + 30) * math.cos(t), cy + (r + 30) * math.sin(t)), fill=255, width=4)
    d.text((cx, cy - 8), "15:00" if frac >= 1 else f"14:{int(frac * 60):02d}", font=font(46), fill=255, anchor="mm")
    d.text((cx, cy + 60), "CAKE DONE" if frac >= 1 else "baking", font=font(24), fill=255, anchor="mm")
    return board(c, 4, 3, f"3  A timer ring over 12 keys, {int(frac * 100)}%")


if __name__ == "__main__": strip([timer(0.6), timer(1.0)], "idea3_timer")


# 4. the oven: knobs on the top row, a big oven window over two rows with the cake inside
#    and heat waves rising, the handle and TAKE IT OUT on the bottom row
def oven(phase):
    c, d = canvas(6, 4)
    for k in range(6):                                                      # knobs
        x = k * PX + 50
        d.ellipse((x - 14, 26, x + 14, 54), outline=255, width=4)
        t = math.radians(-90 + k * 50)
        d.line((x, 40, x + 11 * math.cos(t), 40 + 11 * math.sin(t)), fill=255, width=4)
    d.rounded_rectangle((15, 110, 585, 290), 18, outline=255, width=8)       # window frame
    d.rounded_rectangle((175, 200, 425, 270), 8, fill=255)                  # the cake
    d.rectangle((195, 180, 405, 200), fill=255)
    for x in range(210, 400, 30):
        d.rectangle((x, 160, x + 8, 180), fill=255)
    for k in range(4):                                                      # heat waves
        x = 90 + k * 130
        pts = [(x + 10 * math.sin((y + phase * 20) / 9), y) for y in range(130, 175, 3)]
        d.line(pts, fill=255, width=4)
    d.rounded_rectangle((60, 318, 540, 332), 6, fill=255)                   # handle
    d.text((300, 360), "TAKE IT OUT", font=font(30), fill=255, anchor="mm")
    return board(c, 6, 4, "4  The oven: knobs, the window with the cake, heat rising")


if __name__ == "__main__": strip([oven(0), oven(1)], "idea4_oven")


# 5. a ticker: one row of 12 keys on both halves, the message scrolling left like an LED
#    sign, with the firmware's cake glyph drawn as a small cake between the words
def ticker(shift):
    c, d = canvas(12, 1)
    msg = "  CAKE IS DONE!  TAKE IT OUT  "
    x = 40 - shift
    for ch in msg + msg:
        if ch == "!":
            d.text((x, 40), ch, font=font(34), fill=255, anchor="lm")
            x += 30
            # a little cake after each "!"
            d.rectangle((x + 4, 36, x + 40, 52), fill=255)
            d.rectangle((x + 10, 28, x + 34, 36), fill=255)
            d.line((x + 22, 18, x + 22, 28), fill=255, width=3)
            x += 60
            continue
        d.text((x, 40), ch, font=font(34), fill=255, anchor="lm")
        x += 40
    return board(c, 12, 1, "5  A ticker scrolling across 12 keys on both halves", split=60)


if __name__ == "__main__": strip([ticker(0), ticker(160), ticker(320)], "idea5_ticker")
print("done")
