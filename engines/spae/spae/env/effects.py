"""
Environmental effects (story-independent ports of STRATA-MEDIA-002):
  sky()        time-of-day gradient (night -> dawn -> morning -> day), sun, skyline, lit windows, bokeh, clouds, rain
  glass()      raindrops sliding on a window + sheen
  lighting()   night tint / lamp pool / daylight warmth + sunbeams, applied with SrcATop inside the room layer
  dust()       floating dust motes in sunlight
All are deterministic for a given seed and window rectangle.
"""
import math
import numpy as np
from ..gfx.paint import paint, mix, lin, radial, path, oval, R, SRC_ATOP
from ..anim.keyframes import clamp

_CACHE = {}


def _scenery(rect, seed):
    key = (tuple(rect), seed)
    if key in _CACHE:
        return _CACHE[key]
    x0, y0, x1, y1 = rect
    rng = np.random.default_rng(seed)
    b = []
    x = x0
    while x < x1 + 10:
        w = int(rng.integers(50, 110)); h = int(rng.integers(110, 330))
        wins = [(int(rng.integers(6, max(7, w - 14))), int(rng.integers(14, h - 12)), float(rng.random())) for _ in range(int(h / 22))]
        b.append((x, w, h, wins)); x += w + int(rng.integers(-6, 10))
    bokeh = [(float(rng.uniform(x0 + 10, x1 - 10)), float(rng.uniform(y0 + 210, y1 - 10)), float(rng.uniform(6, 22)),
              ["#FFC46B", "#FF8F6B", "#9FD0FF", "#FFE6A8"][int(rng.integers(0, 4))], float(rng.uniform(0, 6.28))) for _ in range(40)]
    rain_out = [(float(rng.uniform(x0, x1)), float(rng.uniform(0, 1)), float(rng.uniform(0.8, 1.4))) for _ in range(120)]
    drops = [(float(rng.uniform(x0 + 5, x1 - 5)), float(rng.uniform(0, 1)), float(rng.uniform(3, 7)), float(rng.uniform(0.03, 0.12)),
              float(rng.uniform(0, 6.28))) for _ in range(55)]
    dust = [(float(rng.uniform(0, 1)), float(rng.uniform(0, 1)), float(rng.uniform(1.5, 3.5)), float(rng.uniform(0, 6.28))) for _ in range(60)]
    _CACHE[key] = dict(buildings=b, bokeh=bokeh, rain_out=rain_out, drops=drops, dust=dust)
    return _CACHE[key]


SKY_STOPS = [0.0, 0.35, 0.6, 1.0]
SKY_COLS = (("#0F1730", "#2B3763"), ("#45507E", "#F1A47D"), ("#90B6DA", "#F6D9AC"), ("#7DB2E2", "#D6EAF6"))


def sky(c, rect, t, tod, rain, seed=5, skyline=True, sun_x=None):
    WX0, WY0, WX1, WY1 = rect
    sc = _scenery(rect, seed)
    i = max(0, min(2, sum(1 for s in SKY_STOPS[1:] if tod > s)))
    u = clamp((tod - SKY_STOPS[i]) / (SKY_STOPS[i + 1] - SKY_STOPS[i]))
    top = mix(SKY_COLS[i][0], SKY_COLS[i + 1][0], u); bot = mix(SKY_COLS[i][1], SKY_COLS[i + 1][1], u)
    top = mix(top, "#59606E", 0.45 * rain); bot = mix(bot, "#7A7F8C", 0.35 * rain * tod)
    c.drawRect(R(WX0, WY0, WX1, WY1), paint("#000000", shader=lin((0, WY0), (0, WY1), top, bot)))
    night = clamp(1 - tod * 2.2)
    if tod > 0.3:
        sx = sun_x if sun_x is not None else WX0 + (WX1 - WX0) * 2 / 3
        sy = WY1 - 50 - 330 * clamp((tod - 0.3) / 0.7)
        c.drawCircle(sx, sy, 46, paint("#FFF1C9", 0.9 * (1 - rain)))
        c.drawCircle(sx, sy, 140, paint("#FFE2A0", 0.35 * (1 - rain), blur=50))
    if skyline:
        bcol = mix("#141B33", "#A9BCCF", clamp(tod * 1.3))
        for (bx, bw, bh, wins) in sc["buildings"]:
            top_y = WY1 - bh
            c.drawRect(R(bx, top_y, bx + bw, WY1), paint(bcol))
            if night > 0.02:
                for (wx, wy, r) in wins:
                    if r > 0.45:
                        c.drawRect(R(bx + wx, top_y + wy, bx + wx + 7, top_y + wy + 9), paint("#FFD27A", night * (0.5 + 0.5 * r)))
    if night > 0.02:
        for (bx, by, br, col, ph) in sc["bokeh"]:
            c.drawCircle(bx, by, br, paint(col, night * (0.22 + 0.1 * math.sin(t * 1.5 + ph)), blur=br * 0.5))
    if rain > 0.02:
        for k in range(5):
            oval(c, WX0 + 80 + k * 150 + 20 * math.sin(t * 0.1 + k), WY0 + 40, 140, 60, paint("#6D7280", 0.55 * rain * (0.4 + 0.6 * tod), blur=25))
        for (rx_, ph, sp) in sc["rain_out"]:
            y = WY0 + ((ph + t * sp * 0.9) % 1.0) * (WY1 - WY0)
            c.drawLine(rx_, y, rx_ - 4, y + 22, paint("#C9D6EE", 0.35 * rain, stroke=1.5))


def glass(c, rect, t, rain, seed=5):
    WX0, WY0, WX1, WY1 = rect
    if rain > 0.02:
        for (dx, ph, r, v, w) in _scenery(rect, seed)["drops"]:
            prog = (ph + v * (t + 0.5 * math.sin(t * 0.8 + w))) % 1.0
            y = WY0 + prog * (WY1 - WY0)
            c.drawLine(dx, y - r * 5, dx, y, paint("#DCE6F6", 0.18 * rain, stroke=r * 0.6))
            c.drawCircle(dx, y, r, paint("#E8F0FF", 0.45 * rain))
            c.drawCircle(dx - r * 0.3, y - r * 0.3, r * 0.35, paint("#FFFFFF", 0.6 * rain))
    c.drawPath(path((WX0 + 60, WY0), (WX0 + 160, WY0), (WX0 + 20, WY1), (WX0 - 20, WY1)), paint("#FFFFFF", 0.05))


BIG = R(-800, -500, 2720, 1580)


def lighting(c, t, tod, lamp, lamp_xy=None, windows=(), night_tint="#16203F", night_strength=0.5):
    """Apply inside an open saveLayer() so only already-drawn room pixels are affected (SrcATop)."""
    night = clamp(1 - tod * 2.0)
    if night > 0:
        c.drawRect(BIG, paint(night_tint, night_strength * night, blend=SRC_ATOP))
    if lamp > 0 and lamp_xy:
        c.drawRect(BIG, paint("#000000", blend=SRC_ATOP, shader=radial(lamp_xy[0], lamp_xy[1] + 24, 760, "#FFC27A", 0.42 * lamp, 0.0)))
    day = clamp((tod - 0.35) / 0.65)
    if day > 0:
        c.drawRect(BIG, paint("#FFE2B0", 0.12 * day, blend=SRC_ATOP))
        for (WX0, WY0, WX1, WY1) in windows:
            for k in range(3):
                bx = WX0 + 80 + k * (WX1 - WX0) * (210 / 720)
                beam = path((bx, WY0 + 20), (bx + 120, WY0 + 20), (bx - 380, 1080), (bx - 640, 1080))
                c.drawPath(beam, paint("#FFF0C8", 0.10 * day * (0.8 + 0.2 * math.sin(t * 0.5 + k)), blur=30, blend=SRC_ATOP))
    return day


def dust(c, t, day, region=(500, 200, 1600, 900), seed=5):
    if day <= 0:
        return
    x0, y0, x1, y1 = region
    for (ux, uy, r, ph) in _scenery((1000, 170, 1720, 690), seed)["dust"]:
        x = x0 + ux * (x1 - x0) + 30 * math.sin(t * 0.3 + ph)
        y = y0 + ((uy + t * 0.01) % 1.0) * (y1 - y0)
        c.drawCircle(x, y, r, paint("#FFF4D6", 0.35 * day * (0.5 + 0.5 * math.sin(t * 2 + ph))))
