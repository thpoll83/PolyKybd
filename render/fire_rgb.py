"""The firmware's Fireplace RGB effect (qmk_firmware keyboards/polykybd/base/fire_plan.c),
step for step, so the promo can show the board's own fire without a recording.

usage as a module:
    f = Fire(seed); f.step(); f.heat_at(x, y, y_max); fire_color(heat, val)
usage as a script (a preview of split72's LEDs, top view):
    fire_rgb.py <out.gif> [seconds] [step_ms]

Keep it identical to fire_plan.c: check_fire_rgb() in the PolyKybd render notes compares
the two grids after many steps.
"""
import sys

COLS, ROWS = 16, 8
COOL_BASE, COOL_RAND = 56, 40
SRC_MIN, SRC_RAND = 140, 100
SPARK_ODDS, SPARK_ROW, SPARK_HEAT, SPARK_STEPS, SPARK_COOL = 64, ROWS - 3, 210, 3, 22
M32 = 0xFFFFFFFF


class Fire:
    def __init__(self, seed):
        self.heat = [[0] * COLS for _ in range(ROWS)]
        self.spark_col = self.spark_row = self.spark_heat = self.spark_tick = 0
        self.rng = seed & M32 or 0x2545F491

    def rand(self):
        x = self.rng
        x ^= (x << 13) & M32
        x ^= x >> 17
        x ^= (x << 5) & M32
        self.rng = x
        return x

    def step(self):
        h = self.heat
        for r in range(ROWS - 1):
            below = h[r + 1]
            for c in range(COLS):
                l = below[c - 1 if c > 0 else c]
                rr = below[c + 1 if c + 1 < COLS else c]
                v = (2 * below[c] + l + rr) // 4
                cool = COOL_BASE + self.rand() % COOL_RAND
                h[r][c] = v - cool if v > cool else 0
        src = h[ROWS - 1]
        for c in range(COLS):
            fresh = SRC_MIN + self.rand() % SRC_RAND
            src[c] = (src[c] + fresh) // 2
        if self.spark_heat:
            self.spark_tick += 1
            if self.spark_tick >= SPARK_STEPS:
                self.spark_tick = 0
                if self.spark_row == 0 or self.spark_heat <= SPARK_COOL:
                    self.spark_heat = 0
                else:
                    d = self.rand() % 4
                    if d == 0 and self.spark_col > 0:
                        self.spark_col -= 1
                    if d == 1 and self.spark_col + 1 < COLS:
                        self.spark_col += 1
                    self.spark_row -= 1
                    self.spark_heat -= SPARK_COOL
        elif self.rand() % SPARK_ODDS == 0:
            self.spark_col = (self.rand() >> 8) % COLS
            self.spark_row, self.spark_heat, self.spark_tick = SPARK_ROW, SPARK_HEAT, 0

    def heat_at(self, x, y, y_max):
        c = min(COLS - 1, x * COLS // 224)
        y_max = y_max or 1
        r = min(ROWS - 1, y * ROWS // (y_max + 1))
        h = self.heat[r][c]
        if self.spark_heat and (self.spark_row, self.spark_col) == (r, c) and self.spark_heat > h:
            h = self.spark_heat
        return h


def fire_color(heat, val):
    rr = heat * 3 if heat < 85 else 255
    gg = 0 if heat < 85 else (heat - 85) * 180 // 170
    return rr * val // 255, gg * val // 255, 0


def step_ms(speed):
    return 140 - speed * 100 // 255


# split72's LED points (keymaps/default/keymap.c g_led_config, LX(x, y) = x/2, y), LED order
def LX(x, y):
    return x // 2, y


_L = [(144, 9), (129, 9), (104, 5), (79, 1), (55, 5), (30, 9), (0, 9),
      (144, 33), (129, 33), (104, 19), (79, 25), (55, 29), (30, 33), (0, 33),
      (144, 58), (129, 58), (104, 54), (79, 50), (55, 54), (30, 58), (0, 58),
      (144, 83), (129, 83), (104, 79), (79, 75), (55, 79), (30, 83), (0, 83),
      (170, 99), (170, 127), (144, 118), (129, 113), (79, 99), (55, 103), (30, 107), (6, 107),
      (446, 9), (415, 9), (390, 5), (365, 1), (341, 5), (316, 9), (286, 9),
      (446, 33), (415, 33), (390, 19), (365, 25), (341, 29), (316, 33), (286, 33),
      (446, 58), (415, 58), (390, 54), (365, 50), (341, 54), (316, 58), (286, 58),
      (446, 83), (415, 83), (390, 79), (365, 75), (341, 79), (316, 83), (286, 83),
      (440, 107), (415, 107), (390, 103), (365, 99), (324, 113), (290, 118), (264, 127), (264, 99)]
SPLIT72_LEDS = [LX(x, y) for x, y in _L]
SPLIT72_YMAX = max(y for _, y in SPLIT72_LEDS)


def led_colors(fires, val=255, leds=SPLIT72_LEDS, y_max=SPLIT72_YMAX):
    """RGB of every LED; fires = (left half's Fire, right half's Fire), 36 LEDs each."""
    half = len(leds) // 2
    return [fire_color(fires[i >= half].heat_at(x, y, y_max), val) for i, (x, y) in enumerate(leds)]


if __name__ == "__main__":
    from PIL import Image, ImageDraw, ImageFilter
    out = sys.argv[1]
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 6
    ms = int(sys.argv[3]) if len(sys.argv) > 3 else step_ms(128)
    fires = (Fire(11), Fire(12 | 1 << 31))
    for f in fires:
        for _ in range(ROWS * 2):
            f.step()
    frames = []
    for _ in range(int(secs * 1000 / ms)):
        for f in fires:
            f.step()
        im = Image.new("RGB", (480, 170), (8, 6, 5))
        d = ImageDraw.Draw(im)
        for (x, y), col in zip(SPLIT72_LEDS, led_colors(fires)):
            px, py = 12 + x * 2, 12 + y
            d.rounded_rectangle((px - 11, py - 9, px + 11, py + 9), 3, fill=col, outline=(40, 34, 30))
        frames.append(im.filter(ImageFilter.GaussianBlur(0.6)))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=ms, loop=0)
    print(f"{len(frames)} frames, {ms} ms each -> {out}")
