"""A hand's mouse movement, for the second promo's desktop recordings.

Nobody moves the pointer on a straight line at an even speed. A reach is
  - a curved arc (here a quadratic Bezier bowing 8-18 % of the distance to one side),
  - fast in the middle and slow at both ends (the minimum-jerk profile
    10t^3 - 15t^4 + 6t^5 of aimed arm movements),
  - as long as Fitts' law says: about 0.3 s for a short hop, up to 1 s across the screen,
  - a little short or off to the side, then a small correction onto the target,
  - and followed by a short pause before the click.

samples(p0, p1, rng) gives the (seconds, x, y) points of one reach at 60 Hz.
"""
import math


def _min_jerk(t):
    return t * t * t * (10 - 15 * t + 6 * t * t)


def _reach(p0, p1, secs, bow, hz=60):
    (x0, y0), (x1, y1) = p0, p1
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy) or 1.0
    # the control point: the midpoint pushed sideways by `bow` of the distance
    cx, cy = x0 + dx / 2 - dy / d * bow * d, y0 + dy / 2 + dx / d * bow * d
    n = max(2, int(secs * hz))
    out = []
    for k in range(1, n + 1):
        s = _min_jerk(k / n)
        x = (1 - s) ** 2 * x0 + 2 * (1 - s) * s * cx + s * s * x1
        y = (1 - s) ** 2 * y0 + 2 * (1 - s) * s * cy + s * s * y1
        out.append((secs / n, x, y))
    return out


def samples(p0, p1, rng, side=1.0, speed=1.0):
    """[(dt, x, y)] of a reach from p0 to p1. rng: random.Random. side: +1 or -1, the way the
    arcs bow (a right hand mostly bows one way; pass the same side for a whole take).
    speed: >1 a practised, quicker hand (the durations divided by it)."""
    d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if d < 3:
        return [(0.05, *p1)]
    secs = min(1.0, max(0.3, 0.25 + 0.11 * math.log2(1 + d / 24))) * rng.uniform(0.9, 1.1) / speed
    bow = side * rng.uniform(0.08, 0.18) * (1 if rng.random() < 0.8 else -1)
    # the main movement ends 4-8 % short of the target and a few pixels to the side
    ux, uy = (p1[0] - p0[0]) / d, (p1[1] - p0[1]) / d
    short = min(40.0, d * rng.uniform(0.04, 0.08))
    side_px = rng.uniform(-4, 4)
    aim = (p1[0] - ux * short - uy * side_px, p1[1] - uy * short + ux * side_px)
    out = _reach(p0, aim, secs * 0.85, bow)
    out += _reach(aim, p1, max(0.12, secs * 0.25), 0.0)
    out.append((rng.uniform(0.08, 0.16) / speed, *p1))    # the hand settles before it clicks
    return out
