"""Ideas 1 and 4 again, tile by tile: each key shows a complete piece of the picture, so it
reads through the gaps between the screens."""
import math
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from cake_ideas import board, canvas, strip, font, PX, PY, SW, SH  # noqa: E402


def key_box(c, r):
    x0, y0 = c * PX + (PX - SW) // 2, r * PY + 20
    return x0, y0, x0 + SW - 1, y0 + SH - 1


# 1. the cake built from key tiles: a candle per key, frosting with drips, the body with
#    CAKE cut out of it, the plate with DONE!; the flames flicker
def big_cake(flick):
    c, d = canvas(6, 4)
    for k in range(6):
        x0, y0, x1, y1 = key_box(k, 0)                                   # candles
        cx = (x0 + x1) // 2 + (k % 2) * 6 - 3
        d.rectangle((cx - 4, y0 + 18, cx + 4, y1), fill=255)
        for s in range(0, 8, 4):
            d.line((cx - 4, y0 + 22 + s * 2, cx + 4, y0 + 18 + s * 2), fill=0, width=2)
        fy = y0 + 2 + (2 if (k + flick) % 2 else 0)
        d.polygon([(cx, fy), (cx - 6, fy + 10), (cx, fy + 15), (cx + 6, fy + 10)], fill=255)
        x0, y0, x1, y1 = key_box(k, 1)                                   # frosting
        d.rectangle((x0, y0 + 14, x1, y1), fill=255)
        for j in range(4):
            d.ellipse((x0 + 2 + j * 18, y0 + 8, x0 + 16 + j * 18, y0 + 22), fill=255)
            d.ellipse((x0 + 6 + j * 18, y1 - 10, x0 + 12 + j * 18, y1 + 6), fill=0)
        x0, y0, x1, y1 = key_box(k, 2)                                   # body, letters cut out
        d.rectangle((x0, y0, x1, y1), fill=255)
        d.line((x0, y0 + 6, x1, y0 + 6), fill=0, width=2)
        if 1 <= k <= 4:
            d.text(((x0 + x1) // 2, (y0 + y1) // 2 + 3), "CAKE"[k - 1], font=font(30), fill=0, anchor="mm")
        x0, y0, x1, y1 = key_box(k, 3)                                   # plate
        d.rectangle((x0, y0, x1, y0 + 5), fill=255)
        d.text(((x0 + x1) // 2, y0 + 24), " DONE!"[k], font=font(28), fill=255, anchor="mm")
    return board(c, 6, 4, "1  The cake built from 24 key tiles, the flames flickering")


strip([big_cake(0), big_cake(1)], "idea1_big_cake")


# 4. the oven: knobs on the top row, the oven window over the two middle rows with the cake
#    in the middle two keys and heat waves either side, DING! on the handle row
def oven(phase):
    c, d = canvas(6, 4)
    for k in range(6):
        x0, y0, x1, y1 = key_box(k, 0)
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), outline=255, width=4)
        t = math.radians(-90 + k * 50 + (20 if phase and k == 5 else 0))
        d.line((cx, cy, cx + 10 * math.cos(t), cy + 10 * math.sin(t)), fill=255, width=4)
        for r_ in (1, 2):
            x0, y0, x1, y1 = key_box(k, r_)
            if k == 0:
                d.rectangle((x0, y0, x0 + 5, y1), fill=255)
            if k == 5:
                d.rectangle((x1 - 5, y0, x1, y1), fill=255)
            if r_ == 1:
                d.rectangle((x0, y0, x1, y0 + 4), fill=255)
            else:
                d.rectangle((x0, y1 - 4, x1, y1), fill=255)
            if k in (2, 3):                                              # the cake
                if r_ == 1:
                    for x in range(x0 + 8, x1 - 4, 14):
                        d.rectangle((x, y0 + 14, x + 4, y0 + 26), fill=255)
                        d.polygon([(x + 2, y0 + 7 - phase), (x - 1, y0 + 12), (x + 5, y0 + 12)], fill=255)
                    d.rectangle((x0 + 2, y0 + 28, x1 - 2, y1), fill=255)
                else:
                    d.rectangle((x0 + 2, y0, x1 - 2, y1 - 10), fill=255)
                    d.line((x0 + 2, y0 + 14, x1 - 2, y0 + 14), fill=0, width=3)
            else:                                                        # heat waves
                for j in range(3):
                    x = x0 + 16 + j * 20
                    pts = [(x + 4 * math.sin((y + phase * 8) / 4), y) for y in range(y0 + 8, y1 - 6, 2)]
                    d.line(pts, fill=255, width=3)
        x0, y0, x1, y1 = key_box(k, 3)                                   # handle, DING!
        d.rectangle((x0, y0 + 2, x1, y0 + 7), fill=255)
        d.text(((x0 + x1) // 2, y0 + 25), " DING!"[k], font=font(26), fill=255, anchor="mm")
    return board(c, 6, 4, "4  The oven: knobs, the window with the cake inside, heat rising, DING!")


strip([oven(0), oven(1)], "idea4_oven")
print("done")
