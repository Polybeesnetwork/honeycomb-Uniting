#!/usr/bin/env python3
"""
THE SECOND CUP — procedural 2D cartoon renderer (skia-python, CPU raster).

This is frame-by-frame vector animation, not animated stills:
  * a rigged character (2-bone IK arms, head pivot, breathing, blinks, brows, mouth, slump,
    hair sway, walking bob, legs in the hallway) driven by story.py keyframes
  * animated props: teapot pour, mugs with steam, liquid streams, a plant that wilts, recovers,
    grows and blooms, a door that swings open, a neighbour's hand
  * animated environment: rain on glass and outside, time-lapse day/night sky, city lights,
    sun beams, pendant lamp, light spill
  * captions (word-lit), persistent watermark "faiz agentic", safety end card
Frames -> raw RGB -> ffmpeg libx264 (BT.709) + mixed audio.

Requires stub libEGL/libGL (see tools/setup_env2.sh) because skia-python links them even for CPU use.
"""
import ctypes, os, sys, json, math, argparse, subprocess, time
for _lib in ("libEGL.so.1", "libGL.so.1"):
    _p = os.path.join(os.environ.get("STRATA_LIB", "/tmp/strata-tools/lib"), _lib)
    if os.path.exists(_p):
        ctypes.CDLL(_p, mode=ctypes.RTLD_GLOBAL)
import skia
import numpy as np
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(__file__))
import story as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P_ = lambda *a: os.path.join(ROOT, *a)
FONTS = os.path.abspath(os.path.join(ROOT, "..", "STRATA-MEDIA-001", "assets", "fonts"))
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
W, H, FPS = S.W, S.H, S.FPS


# ----------------------------------------------------------------------------- paint helpers
def hexc(h):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, u):
    a, b = hexc(a) if isinstance(a, str) else a, hexc(b) if isinstance(b, str) else b
    return tuple(int(round(x + (y - x) * u)) for x, y in zip(a, b))


def C(c, a=1.0):
    r, g, b = hexc(c) if isinstance(c, str) else c
    return skia.Color(r, g, b, int(max(0, min(1, a)) * 255))


def paint(c, a=1.0, stroke=0, blur=0, cap=True, blend=None, shader=None):
    p = skia.Paint(AntiAlias=True, Color=C(c, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend is not None:
        p.setBlendMode(blend)
    if shader is not None:
        p.setShader(shader)
    return p


def lin(p0, p1, c0, c1, a0=1.0, a1=1.0):
    return skia.GradientShader.MakeLinear([p0, p1], [C(c0, a0), C(c1, a1)])


def radial(cx, cy, r, c, a0, a1=0.0):
    return skia.GradientShader.MakeRadial((cx, cy), r, [C(c, a0), C(c, a1)])


def R(l, t, r, b):
    return skia.Rect.MakeLTRB(l, t, r, b)


def path(*pts, close=True):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    return p


def oval(c, cx, cy, rx, ry, p):
    c.drawOval(R(cx - rx, cy - ry, cx + rx, cy + ry), p)


# ----------------------------------------------------------------------------- palette
PAL = dict(skin="#F2C7A5", skin_d="#E0AE8C", hair="#2A2220", hair_hi="#433533", card="#D9C29E",
           card_d="#BFA580", card_dd="#A88E6B", shirt="#F4ECDF", jeans="#5C6E8E", shoe="#3A3230",
           mug1="#C9775B", mug2="#7C9DB8", tea="#A86A33", wall="#ECDCC4", counter="#B88A62",
           cab="#8E9E89", cab_d="#7A8A75", frame="#F5EDE1", pot="#C7724F", leaf="#6E9E5A",
           leaf_dead="#A99A5B", lamp="#3F4B3E", curtain="#D6B38D")

# deterministic scenery randomness
_rng = np.random.default_rng(5)
BUILDINGS = []
x = 1000
while x < 1730:
    w = int(_rng.integers(50, 110)); h = int(_rng.integers(110, 330))
    wins = [(int(_rng.integers(6, max(7, w - 14))), int(_rng.integers(14, h - 12)), float(_rng.random())) for _ in range(int(h / 22))]
    BUILDINGS.append((x, w, h, wins)); x += w + int(_rng.integers(-6, 10))
BOKEH = [(float(_rng.uniform(1010, 1710)), float(_rng.uniform(380, 680)), float(_rng.uniform(6, 22)),
          ["#FFC46B", "#FF8F6B", "#9FD0FF", "#FFE6A8"][int(_rng.integers(0, 4))], float(_rng.uniform(0, 6.28))) for _ in range(40)]
RAIN_OUT = [(float(_rng.uniform(1000, 1720)), float(_rng.uniform(0, 1)), float(_rng.uniform(0.8, 1.4))) for _ in range(120)]
DROPS = [(float(_rng.uniform(1005, 1715)), float(_rng.uniform(0, 1)), float(_rng.uniform(3, 7)), float(_rng.uniform(0.03, 0.12)),
          float(_rng.uniform(0, 6.28))) for _ in range(55)]
DUST = [(float(_rng.uniform(0, 1)), float(_rng.uniform(0, 1)), float(_rng.uniform(1.5, 3.5)), float(_rng.uniform(0, 6.28))) for _ in range(60)]
WX0, WY0, WX1, WY1 = 1000, 170, 1720, 690     # kitchen window


# ----------------------------------------------------------------------------- props
def draw_mug(c, x, y, ang, col, steam=0.0, t=0.0):
    """Mug whose handle grip is at (x, y)."""
    c.save(); c.translate(x, y); c.rotate(ang)
    c.drawRRect(skia.RRect.MakeRectXY(R(8, -34, 66, 26), 10, 10), paint(col))
    c.drawRRect(skia.RRect.MakeRectXY(R(8, -34, 66, -24), 6, 6), paint(mix(col, "#FFFFFF", 0.25)))
    c.drawRect(R(48, -24, 58, 20), paint("#FFFFFF", 0.13))
    p = paint(mix(col, "#000000", 0.12), stroke=8)
    c.drawOval(R(-8, -20, 18, 14), p)
    c.restore()
    if steam > 0.01:
        cx, cy = x + 37, y - 40
        draw_steam(c, cx, cy, steam, t)


def draw_steam(c, cx, cy, a, t):
    for k in range(3):
        ph = (t * 0.55 + k / 3) % 1.0
        pts = []
        for j in range(9):
            u = j / 8
            yy = cy - u * 95 - ph * 30
            xx = cx + (k - 1) * 12 + 9 * math.sin(u * 5 + t * 2.2 + k * 2) * u
            pts.append((xx, yy))
        pa = skia.Path(); pa.moveTo(*pts[0])
        for q in pts[1:]:
            pa.lineTo(*q)
        al = a * 0.32 * math.sin(math.pi * ph)
        c.drawPath(pa, paint("#FFFFFF", al, stroke=7, blur=3))


def draw_teapot(c, x, y, ang):
    c.save(); c.translate(x, y); c.rotate(ang)
    body = "#EDE3D1"
    sp = path((96, -8), (140, -36), (146, -28), (112, 18))
    c.drawPath(sp, paint(mix(body, "#000000", 0.06)))
    c.drawOval(R(-4, -24, 26, 26), paint(mix(body, "#000000", 0.18), stroke=9))
    oval(c, 60, 0, 54, 42, paint(body))
    c.drawRect(R(10, -6, 112, 6), paint("#8FB0C4", 0.85))
    oval(c, 60, -40, 24, 7, paint(mix(body, "#000000", 0.08)))
    oval(c, 60, -50, 7, 7, paint("#8FB0C4"))
    oval(c, 40, -16, 14, 8, paint("#FFFFFF", 0.35))
    c.restore()


def stream(c, p0, p1, t, col, width=7, a=0.9):
    pa = skia.Path(); pa.moveTo(*p0)
    mx = (p0[0] + p1[0]) / 2 + 4 * math.sin(t * 20)
    pa.quadTo(mx + 6, p0[1] + (p1[1] - p0[1]) * 0.25, p1[0] + 1.5 * math.sin(t * 31), p1[1])
    c.drawPath(pa, paint(col, a, stroke=width))
    c.drawPath(pa, paint("#FFFFFF", 0.25 * a, stroke=width * 0.35))


def draw_plant(c, px, py, g, d, b, t):
    """Pot base centre (px, py). g growth, d droop, b bloom."""
    # stems: (base dx, angle deg from vertical, length factor, appear-at growth)
    stems = [(-14, -24, 0.9, 0.0), (6, 6, 1.1, 0.0), (18, 30, 0.85, 0.0), (-4, -48, 0.7, 0.62), (12, 52, 0.7, 0.78)]
    leafc = mix(PAL["leaf"], PAL["leaf_dead"], d)
    for i, (dx, angd, lf, appear) in enumerate(stems):
        gg = S.clamp((g - appear) / max(0.2, 1 - appear)) if appear > 0 else g
        if gg <= 0.01:
            continue
        L = 190 * lf * (0.35 + 0.65 * gg)
        sway = 2.5 * math.sin(t * 1.3 + i)
        a = math.radians(angd + sway)
        bx, by = px + dx, py - 88
        droop = d * (0.8 + 0.2 * math.sin(i))
        # tip direction bends down with droop
        ex = bx + math.sin(a) * L * (1 - 0.25 * droop) + math.copysign(60 * droop, math.sin(a) + 0.2)
        ey = by - math.cos(a) * L * (1 - 0.55 * droop) + 70 * droop
        cx1, cy1 = bx + math.sin(a) * L * 0.4, by - math.cos(a) * L * 0.55
        pa = skia.Path(); pa.moveTo(bx, by); pa.quadTo(cx1, cy1, ex, ey)
        c.drawPath(pa, paint(mix("#5E8A4C", "#8C8150", d), stroke=6))
        for j, f in enumerate((0.45, 0.7, 0.95)):
            u = f
            lx = (1 - u) ** 2 * bx + 2 * (1 - u) * u * cx1 + u * u * ex
            ly = (1 - u) ** 2 * by + 2 * (1 - u) * u * cy1 + u * u * ey
            side = 1 if (j + i) % 2 == 0 else -1
            la = math.degrees(a) + side * (55 + 50 * droop) + (40 * droop if side < 0 else 0)
            sz = (24 + 10 * gg) * (0.8 if j == 2 else 1.0)
            c.save(); c.translate(lx, ly); c.rotate(la)
            lp = skia.Path(); lp.moveTo(0, 0); lp.quadTo(sz * 0.55, -sz * 0.55, 0, -sz * 1.6); lp.quadTo(-sz * 0.55, -sz * 0.55, 0, 0)
            c.drawPath(lp, paint(leafc)); c.drawLine(0, 0, 0, -sz * 1.3, paint(mix(leafc, "#000000", 0.2), stroke=2))
            c.restore()
        if i == 1 and b > 0.01:      # flower on the central stem
            r = 26 * b
            for k in range(6):
                ang = k * 60 + t * 6
                fx, fy = ex + math.cos(math.radians(ang)) * r * 0.7, ey + math.sin(math.radians(ang)) * r * 0.7
                oval(c, fx, fy, r * 0.55, r * 0.55, paint("#F4A9A0"))
            oval(c, ex, ey, r * 0.38, r * 0.38, paint("#F6CF62"))
            c.drawCircle(ex, ey, r * 2.4, paint("#FFE9B0", 0.25 * b, blur=18))
    # pot
    pot = path((px - 55, py - 92), (px + 55, py - 92), (px + 42, py), (px - 42, py))
    c.drawPath(pot, paint(PAL["pot"]))
    c.drawRect(R(px - 60, py - 98, px + 60, py - 78), paint(mix(PAL["pot"], "#000000", 0.1)))
    c.drawPath(path((px + 18, py - 76), (px + 34, py - 76), (px + 26, py - 4), (px + 14, py - 4)), paint("#FFFFFF", 0.12))
    oval(c, px, py - 94, 54, 7, paint("#4A3426"))


# ----------------------------------------------------------------------------- character rig
def ik(sx, sy, tx, ty, l1, l2):
    dx, dy = tx - sx, ty - sy
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    a = math.atan2(dy, dx)
    cosb = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    b = math.acos(max(-1, min(1, cosb)))
    cands = [(sx + l1 * math.cos(a + s * b), sy + l1 * math.sin(a + s * b)) for s in (1, -1)]
    ex, ey = max(cands, key=lambda e: e[1])          # elbow hangs down
    hx, hy = sx + math.cos(a) * d, sy + math.sin(a) * d
    return (ex, ey), (hx, hy)


L1, L2 = 148, 142


def draw_arm(c, sx, sy, tx, ty, near, prop=None, ang=0.0, steam=0.0, t=0.0):
    (ex, ey), (hx, hy) = ik(sx, sy, tx, ty, L1, L2)
    col = PAL["card"] if near else PAL["card_d"]
    skin = PAL["skin"] if near else PAL["skin_d"]
    pa = skia.Path(); pa.moveTo(sx, sy); pa.lineTo(ex, ey); pa.lineTo(hx, hy)
    c.drawPath(pa, paint(col, stroke=40 if near else 36))
    c.drawPath(pa, paint(mix(col, "#000000", 0.08), stroke=8, blur=2) if near else paint(col, stroke=1))
    # cuff + hand
    ux, uy = (hx - ex), (hy - ey); n = math.hypot(ux, uy) or 1; ux, uy = ux / n, uy / n
    c.drawLine(hx - ux * 22, hy - uy * 22, hx - ux * 12, hy - uy * 12, paint(mix(col, "#FFFFFF", 0.18), stroke=36 if near else 32))
    if prop:                                   # held prop sits over the forearm, under the fingers
        draw_prop(c, prop, hx, hy, ang, steam, t)
    c.drawCircle(hx, hy, 17, paint(skin))
    c.drawCircle(hx + ux * 8 - uy * 8, hy + uy * 8 + ux * 8, 7, paint(skin))
    return hx, hy


def draw_prop(c, prop, x, y, ang, steam, t):
    if prop == "teapot":
        draw_teapot(c, x, y, ang)
    elif prop == "mug1":
        draw_mug(c, x, y, ang, PAL["mug1"], steam, t)
    elif prop == "mug2":
        draw_mug(c, x, y, ang, PAL["mug2"], steam, t)


def draw_head(c, f, t, hair_sway):
    """Local coordinates: head centre (0,0), facing right."""
    lx, ly = f["look"]
    # back hair
    hp = skia.Path(); hp.moveTo(28, -72)
    hp.cubicTo(-40, -98, -98, -60, -92, 0)
    hp.cubicTo(-90, 34, -84 + hair_sway, 58, -70 + hair_sway, 70)
    hp.quadTo(-40 + hair_sway * 0.6, 76, -18, 62)
    hp.quadTo(-26, 28, -8, 8); hp.lineTo(20, -30); hp.close()
    c.drawPath(hp, paint(PAL["hair"]))
    # face
    oval(c, 6, 4, 66, 72, paint(PAL["skin"]))
    c.drawCircle(36, 42, 30, paint(PAL["skin"]))
    c.drawCircle(68, 4, 10, paint(PAL["skin"]))                         # nose
    oval(c, 63, 9, 6, 4, paint(PAL["skin_d"], 0.6))
    oval(c, -14, 8, 13, 19, paint(PAL["skin_d"]))                       # ear
    oval(c, -12, 8, 6, 11, paint(mix(PAL["skin_d"], "#000000", 0.08)))
    c.drawCircle(30, 26, 14, paint("#F09A8C", 0.28 + 0.22 * max(0, f["smile"]), blur=3))
    # eye
    exx, eyy = 37 + 3 * lx, -3 + 3 * ly
    if f["happy"] > 0.5:
        pa = skia.Path(); pa.moveTo(exx - 8, eyy + 2); pa.quadTo(exx, eyy - 8, exx + 8, eyy + 2)
        c.drawPath(pa, paint("#2A211C", stroke=3.5))
    else:
        op = max(0.08, 1 - f["blink"])
        oval(c, exx, eyy, 6.5, 9.5 * op, paint("#2A211C"))
        if op > 0.5:
            c.drawCircle(exx + 2, eyy - 4, 2.2, paint("#FFFFFF"))
        # upper lid line when sad (heavier lids)
        if f["brow"] < -0.3:
            c.drawLine(exx - 8, eyy - 8, exx + 8, eyy - 10 + 4 * f["brow"], paint(PAL["skin_d"], stroke=3))
    # brow: sad -> front end rises; lifted -> whole brow up
    br = f["brow"]
    yb = -24 - 4 * max(0, br)
    pa = skia.Path(); pa.moveTo(24, yb + 1); pa.quadTo(36, yb - 4, 48, yb - 1 - 6 * max(0, -br))
    c.drawPath(pa, paint(PAL["hair"], stroke=4))
    # mouth
    sm = f["smile"]
    pa = skia.Path(); pa.moveTo(42, 37 - 1.5 * sm); pa.quadTo(50, 37 + 7 * sm, 58, 36 - 2 * sm)
    c.drawPath(pa, paint("#8A4A3A", stroke=3.2))
    # fringe / top hair
    fp = skia.Path(); fp.moveTo(-70, -36)
    fp.cubicTo(-56, -96, 40, -104, 70, -38)
    fp.quadTo(62, -32, 54, -28)
    fp.quadTo(44, -50, 18, -50)
    fp.quadTo(0, -36, -20, -30)
    fp.quadTo(-44, -20, -70, -36); fp.close()
    c.drawPath(fp, paint(PAL["hair"]))
    pa = skia.Path(); pa.moveTo(-30, -76); pa.quadTo(10, -92, 44, -70)
    c.drawPath(pa, paint(PAL["hair_hi"], 0.8, stroke=5))


def draw_character(c, root, f, t, near, far, legs=False, warm_side=0.0):
    """near/far: (target_xy, prop, angle, steam)"""
    rx, ry = root
    sl = f["slump"]
    br = 1 + 0.010 * math.sin(2 * math.pi * t / 4.2)
    sc = (rx + 8 + 14 * sl, ry - 300 * br + 12 * sl)
    if legs:
        for dx, col in ((-18, mix(PAL["jeans"], "#000000", 0.15)), (22, PAL["jeans"])):
            c.drawLine(rx + dx, ry, rx + dx + 6, ry + 185, paint(col, stroke=44))
            oval(c, rx + dx + 22, ry + 200, 34, 15, paint(PAL["shoe"]))
    # far arm (behind body)
    sfx, sfy = sc[0] - 14, sc[1] + 16
    draw_arm(c, sfx, sfy, far[0][0], far[0][1], False, far[1], far[2], far[3], t)
    # torso
    bt, bb = (sc[0] - 62, sc[1] + 10), (rx - 72, ry)
    ft, fb = (sc[0] + 48, sc[1] + 12), (rx + 62, ry)
    tp = skia.Path(); tp.moveTo(*bt)
    tp.quadTo(sc[0] - 8, sc[1] - 24, *ft)
    tp.cubicTo(ft[0] + 16, ft[1] + 70, fb[0] + 8, fb[1] - 90, fb[0], fb[1] + (0 if legs else 40))
    tp.lineTo(bb[0] - 4, bb[1] + (0 if legs else 40))
    tp.cubicTo(bb[0] - 10, bb[1] - 90, bt[0] - 16, bt[1] + 60, *bt); tp.close()
    c.drawPath(tp, paint(PAL["card"]))
    sp = path((ft[0] - 16, ft[1] + 4), (ft[0] + 2, ft[1] + 6), (fb[0] + 2, fb[1] + (0 if legs else 40)), (fb[0] - 22, fb[1] + (0 if legs else 40)))
    c.drawPath(sp, paint(PAL["shirt"]))
    c.drawLine(ft[0] - 16, ft[1] + 6, fb[0] - 22, fb[1], paint(PAL["card_dd"], stroke=3))
    if legs:
        c.drawRect(R(fb[0] - 52, fb[1] - 70, fb[0] - 26, fb[1] - 40), paint(PAL["card_d"]))   # pocket
    # neck + head
    N = (sc[0] + 6, sc[1] - 6)
    c.drawRRect(skia.RRect.MakeRectXY(R(N[0] - 16, N[1] - 44, N[0] + 16, N[1] + 10), 10, 10), paint(PAL["skin_d"]))
    pv = (N[0] + 2, N[1] - 22)
    c.save(); c.translate(*pv); c.rotate(f["tilt"]); c.translate(6, -78)
    draw_head(c, f, t, 3 * math.sin(t * 1.1) + 0.12 * f["tilt"])
    c.restore()
    # near arm (in front)
    snx, sny = sc[0] + 4, sc[1] + 18
    draw_arm(c, snx, sny, near[0][0], near[0][1], True, near[1], near[2], near[3], t)
    if warm_side > 0:
        c.drawCircle(sc[0] + 90, sc[1] - 40, 260, paint("#FFC98A", 0.22 * warm_side, blur=60, blend=skia.BlendMode.kSrcATop))
    return sc


# ----------------------------------------------------------------------------- kitchen
def sky(c, t, tod, rain):
    night_c = (("#0F1730", "#2B3763"), ("#45507E", "#F1A47D"), ("#90B6DA", "#F6D9AC"), ("#7DB2E2", "#D6EAF6"))
    stops = [0.0, 0.35, 0.6, 1.0]
    i = max(0, min(2, sum(1 for s in stops[1:] if tod > s)))
    u = S.clamp((tod - stops[i]) / (stops[i + 1] - stops[i]))
    top = mix(night_c[i][0], night_c[i + 1][0], u); bot = mix(night_c[i][1], night_c[i + 1][1], u)
    top = mix(top, "#59606E", 0.45 * rain); bot = mix(bot, "#7A7F8C", 0.35 * rain * (tod))
    c.drawRect(R(WX0, WY0, WX1, WY1), paint("#000000", shader=lin((0, WY0), (0, WY1), top, bot)))
    night = S.clamp(1 - tod * 2.2)
    if tod > 0.3:   # sun
        sy = 640 - 330 * S.clamp((tod - 0.3) / 0.7)
        c.drawCircle(1480, sy, 46, paint("#FFF1C9", 0.9 * (1 - rain)))
        c.drawCircle(1480, sy, 140, paint("#FFE2A0", 0.35 * (1 - rain), blur=50))
    bcol = mix("#141B33", "#A9BCCF", S.clamp(tod * 1.3))
    for (bx, bw, bh, wins) in BUILDINGS:
        top_y = WY1 - bh
        c.drawRect(R(bx, top_y, bx + bw, WY1), paint(bcol))
        if night > 0.02:
            for (wx, wy, r) in wins:
                if r > 0.45:
                    c.drawRect(R(bx + wx, top_y + wy, bx + wx + 7, top_y + wy + 9), paint("#FFD27A", night * (0.5 + 0.5 * r)))
    if night > 0.02:
        for (bx, by, br, col, ph) in BOKEH:
            c.drawCircle(bx, by, br, paint(col, night * (0.22 + 0.1 * math.sin(t * 1.5 + ph)), blur=br * 0.5))
    if rain > 0.02:     # clouds + falling rain outside
        for k in range(5):
            oval(c, WX0 + 80 + k * 150 + 20 * math.sin(t * 0.1 + k), WY0 + 40, 140, 60, paint("#6D7280", 0.55 * rain * (0.4 + 0.6 * tod), blur=25))
        for (rx_, ph, sp) in RAIN_OUT:
            y = WY0 + ((ph + t * sp * 0.9) % 1.0) * (WY1 - WY0)
            c.drawLine(rx_, y, rx_ - 4, y + 22, paint("#C9D6EE", 0.35 * rain, stroke=1.5))


def glass(c, t, rain, tod):
    if rain > 0.02:
        for (dx, ph, r, v, w) in DROPS:
            prog = (ph + v * (t + 0.5 * math.sin(t * 0.8 + w))) % 1.0
            y = WY0 + prog * (WY1 - WY0)
            c.drawLine(dx, y - r * 5, dx, y, paint("#DCE6F6", 0.18 * rain, stroke=r * 0.6))
            c.drawCircle(dx, y, r, paint("#E8F0FF", 0.45 * rain))
            c.drawCircle(dx - r * 0.3, y - r * 0.3, r * 0.35, paint("#FFFFFF", 0.6 * rain))
    # glass reflection sheen
    c.drawPath(path((WX0 + 60, WY0), (WX0 + 160, WY0), (WX0 + 20, WY1), (WX0 - 80 + 60, WY1)), paint("#FFFFFF", 0.05))


def kitchen_room(c, t, tod, lamp, rain):
    """Room layer (wall with window hole, furniture, props, character); lit via SrcATop overlays."""
    c.saveLayer(None, None)
    wall = skia.Path(); wall.addRect(R(-700, -400, W + 700, H + 400)); wall.addRect(R(WX0, WY0, WX1, WY1)); wall.setFillType(skia.PathFillType.kEvenOdd)
    c.drawPath(wall, paint("#000000", shader=lin((0, 0), (0, H), "#EFE0C9", "#E3CFB3")))
    # window frame & sill
    fr = paint(PAL["frame"])
    for r_ in (R(WX0 - 22, WY0 - 22, WX1 + 22, WY0), R(WX0 - 22, WY1, WX1 + 22, WY1 + 14), R(WX0 - 22, WY0, WX0, WY1),
               R(WX1, WY0, WX1 + 22, WY1), R((WX0 + WX1) / 2 - 9, WY0, (WX0 + WX1) / 2 + 9, WY1), R(WX0, 420, WX1, 434)):
        c.drawRect(r_, fr)
    # curtain (right) with gentle sway
    sw = 6 * math.sin(t * 0.7)
    cp = skia.Path(); cp.moveTo(WX1 + 10, WY0 - 40); cp.lineTo(WX1 + 130, WY0 - 40)
    cp.quadTo(WX1 + 140 + sw, 450, WX1 + 150 + sw, 740); cp.lineTo(WX1 + 30 + sw, 740); cp.quadTo(WX1 + 40, 420, WX1 + 10, WY0 - 40); cp.close()
    c.drawPath(cp, paint(PAL["curtain"]))
    for k in range(3):
        c.drawLine(WX1 + 45 + k * 30, WY0 - 30, WX1 + 50 + k * 32 + sw, 730, paint(mix(PAL["curtain"], "#000000", 0.12), stroke=4))
    c.drawRect(R(WX0 - 60, WY0 - 52, WX1 + 170, WY0 - 40), paint("#8C6A4E"))
    # shelf with books and a face-down photo frame (story detail)
    c.drawRect(R(110, 330, 470, 344), paint("#9B7454"))
    for i_, (bw, bh, col) in enumerate([(26, 92, "#7C9DB8"), (22, 80, "#C9775B"), (30, 100, "#8E9E89"), (20, 74, "#D9B26A")]):
        bx = 140 + sum(b[0] + 4 for b in [(26, 0), (22, 0), (30, 0), (20, 0)][:i_])
        c.drawRect(R(bx, 330 - bh, bx + bw, 330), paint(col))
    c.drawRect(R(300, 318, 400, 330), paint("#6E5440"))                   # frame lying face down
    c.drawRect(R(305, 314, 395, 318), paint("#B89A7A"))
    # pendant lamp
    lx = 700
    c.drawLine(lx, 0, lx, 150, paint("#3A3A3A", stroke=3))
    c.drawPath(path((lx - 26, 150), (lx + 26, 150), (lx + 70, 215), (lx - 70, 215)), paint(PAL["lamp"]))
    oval(c, lx, 216, 26, 9, paint("#FFE7B0" if lamp > 0.3 else "#CFC6B0"))
    # counter + cabinets
    c.drawRect(R(380, S.CT + 18, W + 700, H + 400), paint(PAL["cab"]))
    for k in range(7):
        x0 = 400 + k * 305
        c.drawRect(R(x0, S.CT + 44, x0 + 285, H - 20), paint(PAL["cab_d"], stroke=4, cap=False))
        c.drawRRect(skia.RRect.MakeRectXY(R(x0 + 130, S.CT + 70, x0 + 155, S.CT + 78), 4, 4), paint("#D7C9A6"))
    # props resting on the counter (drawn before the character so her hands overlap them)
    st1, st2 = S.k_steam(t)
    near_pos, near_prop, near_ang = S.k_near(t)
    if near_prop != "teapot":
        draw_teapot(c, *S.TP_REST, 0)
    if near_prop != "mug1":
        draw_mug(c, *S.C1_REST, 0, PAL["mug1"], st1, t)
    if near_prop != "mug2":
        draw_mug(c, *(S.C2_REST if t < 40.8 else S.C2_NEAR_POT), 0, PAL["mug2"], st2, t)
    g, d, b = S.k_plant(t)
    draw_plant(c, S.POT_X, S.CT, g, d, b, t)
    # character (lower body hidden behind counter front)
    f = S.k_face(t)
    steam_held = st1 if near_prop == "mug1" else (st2 if near_prop == "mug2" else 0)
    c.save(); c.clipRect(R(0, 0, W, S.CT + 18))
    draw_character(c, S.k_root(t), f, t, (near_pos, near_prop, near_ang, steam_held), (S.k_far(t), None, 0, 0))
    c.restore()
    # pour streams
    if near_prop == "teapot" and near_ang > 40:
        r_ = S.rot(S.TEAPOT_TIP, near_ang); tip = (near_pos[0] + r_[0], near_pos[1] + r_[1])
        target_x = 1060 if t < 6.5 else 1150
        stream(c, tip, (target_x, S.CT - 62), t, PAL["tea"])
    if near_prop == "mug2" and near_ang > 65:
        r_ = S.rot(S.MUG_RIM_R, near_ang); tip = (near_pos[0] + r_[0], near_pos[1] + r_[1])
        stream(c, tip, (S.POT_X - 4, S.CT - 92), t, PAL["tea"], width=6)
        for k in range(4):   # droplets sparkle on soil
            ph = (t * 2 + k / 4) % 1
            c.drawCircle(S.POT_X - 20 + 14 * k, S.CT - 96 - 18 * math.sin(math.pi * ph), 3, paint("#E8F4FF", 0.6 * (1 - ph)))
    # front edge of counter top
    c.drawRect(R(380, S.CT, W + 700, S.CT + 18), paint(PAL["counter"]))
    c.drawRect(R(380, S.CT, W + 700, S.CT + 4), paint("#D3A97F"))
    # ---- lighting (affects only the room layer)
    night = S.clamp(1 - tod * 2.0)
    if night > 0:
        c.drawRect(R(-700, -400, W + 700, H + 400), paint("#16203F", 0.50 * night, blend=skia.BlendMode.kSrcATop))
    if lamp > 0:
        c.drawRect(R(-700, -400, W + 700, H + 400), paint("#000000", blend=skia.BlendMode.kSrcATop, shader=radial(lx, 240, 760, "#FFC27A", 0.42 * lamp, 0.0)))
    day = S.clamp((tod - 0.35) / 0.65)
    if day > 0:
        c.drawRect(R(-700, -400, W + 700, H + 400), paint("#FFE2B0", 0.12 * day, blend=skia.BlendMode.kSrcATop))
        # sun beams from window falling left/down
        for k in range(3):
            bx = WX0 + 80 + k * 210
            beam = path((bx, WY0 + 20), (bx + 120, WY0 + 20), (bx - 380, H), (bx - 640, H))
            c.drawPath(beam, paint("#FFF0C8", 0.10 * day * (0.8 + 0.2 * math.sin(t * 0.5 + k)), blur=30, blend=skia.BlendMode.kSrcATop))
    c.restore()
    if lamp > 0:
        c.drawCircle(lx, 222, 60, paint("#FFE2A0", 0.35 * lamp, blur=25))
    if day > 0:
        for (ux, uy, r, ph) in DUST:
            x = 500 + ux * 1100 + 30 * math.sin(t * 0.3 + ph)
            y = 200 + ((uy + t * 0.01) % 1.0) * 700
            c.drawCircle(x, y, r, paint("#FFF4D6", 0.35 * day * (0.5 + 0.5 * math.sin(t * 2 + ph))))


def draw_kitchen(c, t):
    tod, rain, lamp = S.k_tod(t), S.k_rain(t), S.k_lamp(t)
    z, cx, cy = S.k_cam(t)
    c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-cx, -cy)
    sky(c, t, tod, rain)
    glass(c, t, rain, tod)
    kitchen_room(c, t, tod, lamp, rain)
    c.restore()
    if S.TL0 <= t < S.TL1:     # time-lapse cue: subtle flicker vignette
        a = 0.06 * abs(math.sin(math.pi * (t - S.TL0) / ((S.TL1 - S.TL0) / 7)))
        c.drawRect(R(0, 0, W, H), paint("#000000", a))


# ----------------------------------------------------------------------------- hallway
DX0, DY0, DX1, DY1 = 1250, 250, 1545, 960


def draw_hallway(c, t):
    z, cx, cy = S.h_cam(t)
    door = S.h_door(t)
    c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-cx, -cy)
    c.drawRect(R(-700, -400, W + 700, 640), paint("#000000", shader=lin((0, 0), (0, 640), "#EBD3B0", "#E2C69E")))
    c.drawRect(R(-700, 640, W + 700, 960), paint("#C49B74"))
    c.drawRect(R(-700, 630, W + 700, 646), paint("#A8805C"))
    for k in range(-3, 13):
        c.drawRect(R(40 + k * 180, 680, 190 + k * 180, 920), paint("#B48C66", stroke=4, cap=False))
    c.drawRect(R(-700, 960, W + 700, H + 400), paint("#8E6B4E"))
    for k in range(-6, 14):
        c.drawLine(960 + k * 150, 960, 960 + k * 260, H, paint("#7C5C42", stroke=3))
    # wall sconce + framed picture
    c.drawRRect(skia.RRect.MakeRectXY(R(560, 300, 600, 350), 8, 8), paint("#E8D9B8"))
    c.drawCircle(580, 320, 120, paint("#FFE2A6", 0.35, blur=50))
    c.drawRect(R(170, 250, 400, 420), paint("#F4EBDC")); c.drawRect(R(170, 250, 400, 420), paint("#8C6A4E", stroke=10, cap=False))
    c.drawCircle(250, 345, 40, paint("#E7A27C")); c.drawPath(path((290, 400), (360, 300), (390, 400)), paint("#8E9E89"))
    # door: frame, interior light, swinging panel
    c.drawRect(R(DX0 - 24, DY0 - 24, DX1 + 24, DY1), paint("#F2E6D3"))
    c.drawRect(R(DX0, DY0, DX1, DY1), paint("#000000", shader=lin((DX0, 0), (DX1, 0), "#FFE6B5", "#F5B978")))
    c.drawCircle(DX0 + 150, DY0 + 300, 260, paint("#FFF4D8", 0.6 * door, blur=60))
    pw = (DX1 - DX0) * (1 - 0.82 * door)              # panel swings inward (hinge on the right)
    skew = 30 * door
    panel = path((DX1 - pw, DY0 + skew), (DX1, DY0), (DX1, DY1), (DX1 - pw, DY1 - skew))
    pcol = mix("#6F8C75", "#5A735F", door)
    c.drawPath(panel, paint(pcol))
    if pw > 60:
        inset = path((DX1 - pw + 30, DY0 + skew + 40), (DX1 - 30, DY0 + 40), (DX1 - 30, DY0 + 320), (DX1 - pw + 30, DY0 + 320 + skew * 0.2))
        c.drawPath(inset, paint(mix(pcol, "#000000", 0.12), stroke=5))
        c.drawCircle(DX1 - pw + 34, 610, 11, paint("#D9B65E"))
    # light spill on floor + mat + small plant (echo of the kitchen plant)
    if door > 0:
        c.drawPath(path((DX0, DY1), (DX1 - pw, DY1), (DX1 - pw - 300, H), (DX0 - 520, H)), paint("#FFE2A8", 0.35 * door, blur=20))
    c.drawRRect(skia.RRect.MakeRectXY(R(DX0 - 60, DY1 - 6, DX1 + 40, DY1 + 26), 8, 8), paint("#B5523B"))
    draw_plant(c, 1680, 960, 0.75, 0.0, 1.0, t * 0.6)
    # character (full body)
    f = S.h_face(t)
    (npos, nprop), (fpos, fprop), (nb, nb_has) = S.h_hands(t)
    draw_character(c, S.h_root(t), f, t, (npos, nprop, 0, 1.0), (fpos, fprop, 0, 1.0), legs=True, warm_side=door)
    # neighbour: older woman half-visible in the lit doorway (grey bun, mustard cardigan), facing left
    if door > 0.05:
        c.save(); c.clipRect(R(DX0, DY0, DX1 - pw, DY1))
        sx = DX0 + 150 - 40 * door
        a = S.clamp(door * 1.4)
        c.drawRRect(skia.RRect.MakeRectXY(R(sx - 60, 470, sx + 70, DY1 + 40), 50, 50), paint("#C9A04A", a))
        c.drawRect(R(sx - 30, 700, sx + 50, DY1), paint("#6B5A4A", a))
        c.drawRRect(skia.RRect.MakeRectXY(R(sx - 12, 420, sx + 14, 480), 10, 10), paint("#D9A985", a))
        oval(c, sx, 375, 52, 58, paint("#E2B48F", a))
        oval(c, sx - 44, 378, 7, 5, paint("#C9967A", a))                       # nose (facing left)
        hb = skia.Path(); hb.moveTo(sx - 46, 350); hb.cubicTo(sx - 40, 300, sx + 50, 296, sx + 56, 360)
        hb.quadTo(sx + 58, 400, sx + 40, 420); hb.quadTo(sx + 20, 360, sx - 46, 350); hb.close()
        c.drawPath(hb, paint("#BDB7B0", a)); c.drawCircle(sx + 44, 322, 22, paint("#BDB7B0", a))
        sm = S.K(t, [(56.0, 0.0), (57.6, 1.0)])
        if S.pulse(t, 0, 999) and (int(t * 10) % 41) != 0:
            oval(c, sx - 26, 368, 5, 7, paint("#2A211C", a))
        else:
            c.drawLine(sx - 32, 368, sx - 20, 368, paint("#2A211C", a, stroke=3))
        pa = skia.Path(); pa.moveTo(sx - 36, 405 - 2 * sm); pa.quadTo(sx - 28, 405 + 6 * sm, sx - 18, 404)
        c.drawPath(pa, paint("#8A4A3A", a, stroke=3))
        c.drawCircle(sx - 18, 392, 11, paint("#F09A8C", 0.3 * a, blur=3))
        c.restore()
    if nb is not None:
        ex, ey = nb
        if nb_has:
            draw_mug(c, ex - 4, ey, 0, PAL["mug2"], 1.0, t)
        shx, shy = DX0 + 120 - 40 * door, 520
        c.drawLine(shx, shy, (shx + ex) / 2 + 10, ey + 30, paint("#C9A04A", stroke=34))
        c.drawLine((shx + ex) / 2 + 10, ey + 30, ex + 18, ey, paint("#C9A04A", stroke=32))
        c.drawCircle(ex + 6, ey, 17, paint("#E2B48F"))
        c.drawCircle(ex - 4, ey + 9, 7, paint("#E2B48F"))
    c.restore()


# ----------------------------------------------------------------------------- overlays
def tf(name):
    return skia.Typeface.MakeFromFile(os.path.join(FONTS, name))


F_CAP = skia.Font(tf("Inter-Medium.ttf"), 46)
F_WM = skia.Font(tf("Inter-Regular.ttf"), 23)
F_TITLE = skia.Font(tf("CormorantGaramond-MediumItalic.ttf"), 92)
F_EC = skia.Font(tf("CormorantGaramond-SemiBold.ttf"), 60)
F_EC_EM = skia.Font(tf("CormorantGaramond-MediumItalic.ttf"), 64)
ACCENT = "#F3C783"
CUES = json.load(open(P_("02_plan", "cues.json"))) if os.path.exists(P_("02_plan", "cues.json")) else []


def text(c, s, x, y, font, col, a=1.0, shadow=0.6):
    if shadow:
        c.drawString(s, x, y + 3, font, paint("#000000", shadow * a, blur=5))
    c.drawString(s, x, y, font, paint(col, a))


def captions(c, t):
    for cue in CUES:
        if cue["start"] - 0.12 <= t <= cue["end"] + 0.12:
            op = S.clamp(min((t - (cue["start"] - 0.12)) / 0.12, ((cue["end"] + 0.12) - t) / 0.12))
            words = cue["words"]
            sp = F_CAP.measureText(" ")
            tw = sum(F_CAP.measureText(w["text"]) for w in words) + sp * (len(words) - 1)
            x, y = (W - tw) / 2, H - 0.085 * H - 8
            # soft backing glow for legibility on bright scenes
            c.drawRRect(skia.RRect.MakeRectXY(R(x - 30, y - 50, x + tw + 30, y + 18), 30, 30), paint("#000000", 0.28 * op, blur=22))
            for w in words:
                lit = w["start"] <= t
                key = w["text"].lower().strip(".,") in S.KEY_WORDS
                col = ACCENT if (lit and key) else "#FFFFFF"
                text(c, w["text"], x, y, F_CAP, col, op * (1.0 if lit else 0.65), shadow=0.7)
                x += F_CAP.measureText(w["text"]) + sp


WM_TEXT, WM_OPACITY = "faiz agentic", 0.58


def wm_layout():
    track = 1.6
    widths = [F_WM.measureText(ch) for ch in WM_TEXT]
    tw = sum(widths) + track * (len(WM_TEXT) - 1)
    x0 = W - 0.03 * W - tw
    y0 = H - 0.03 * H - 4                  # baseline
    return x0, y0, widths, track, tw


def watermark(c):
    x, y, widths, track, _ = wm_layout()
    for ch, w in zip(WM_TEXT, widths):
        c.drawString(ch, x, y + 1, F_WM, paint("#000000", 0.5, blur=2.5))
        c.drawString(ch, x, y, F_WM, paint("#FFFFFF", WM_OPACITY))
        x += w + track


def wrap(words, font, maxw):
    lines, cur = [], []
    for w in words:
        if cur and font.measureText(" ".join(cur + [w])) > maxw:
            lines.append(cur); cur = []
        cur.append(w)
    lines.append(cur)
    n = len(lines); lo, hi = 300, maxw              # balance line lengths
    while hi - lo > 4:
        mid = (lo + hi) / 2
        test, cur = [], []
        for w in words:
            if cur and font.measureText(" ".join(cur + [w])) > mid:
                test.append(cur); cur = []
            cur.append(w)
        test.append(cur)
        if len(test) <= n:
            hi = mid
        else:
            lo = mid
    out, cur = [], []
    for w in words:
        if cur and font.measureText(" ".join(cur + [w])) > hi:
            out.append(" ".join(cur)); cur = []
        cur.append(w)
    out.append(" ".join(cur))
    return out


def draw_endcard(c, t):
    c.drawRect(R(0, 0, W, H), paint("#000000", shader=lin((0, 0), (0, H), "#2B2230", "#4B3530")))
    for k in range(14):
        bx = (k * 173 + 40 * math.sin(t * 0.2 + k)) % W; by = 150 + (k * 97) % 800
        c.drawCircle(bx, by, 30 + (k % 4) * 14, paint("#F3C783", 0.05 + 0.03 * math.sin(t + k), blur=20))
    # little illustration: the bloomed plant between the two mugs
    c.save(); c.translate(960, 300); c.scale(0.62, 0.62); c.translate(-960, -300)
    draw_mug(c, 760, 330, 0, PAL["mug1"], 0.8, t)
    draw_mug(c, 1090, 330, 0, PAL["mug2"], 0.8, t)
    draw_plant(c, 960, 360, 1.0, 0.0, 1.0, t)
    c.restore()
    ta = S.clamp((t - S.EC0) / S.EC_FADE_IN)
    main, last = S.END_TEXT.rsplit(". ", 1)[0] + ".", S.END_TEXT.rsplit(". ", 1)[1]
    assert main + " " + last == S.END_TEXT
    lines = wrap(main.split(), F_EC, 1240)
    y = 560
    for ln in lines:
        text(c, ln, (W - F_EC.measureText(ln)) / 2, y, F_EC, "#FAF6EE", ta, shadow=0.7); y += 84
    c.drawLine(W / 2 - 60, y - 34, W / 2 + 60, y - 34, paint(ACCENT, 0.7 * ta, stroke=2))
    text(c, last, (W - F_EC_EM.measureText(last)) / 2, y + 30, F_EC_EM, ACCENT, ta, shadow=0.7)
    return lines


# ----------------------------------------------------------------------------- frame assembly
_SURF = {}


def surf(key):
    if key not in _SURF:
        _SURF[key] = skia.Surface(W, H)
    return _SURF[key]


def snap(s):
    return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3].astype(np.float32)


_g = np.random.default_rng(3)
GRAIN = [(_g.standard_normal((H // 2, W // 2)).astype(np.float32)).repeat(2, 0).repeat(2, 1)[..., None] for _ in range(6)]
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIGN = (1 - 0.22 * np.clip(np.sqrt(((_xx - W / 2) / (W / 2)) ** 2 + ((_yy - H / 2) / (H / 2)) ** 2) - 0.55, 0, None) ** 1.5)[..., None]
del _yy, _xx


def scene_rgb(t):
    """Picture (no text) as float RGB, with cross-dissolves between sets."""
    def render(fn):
        s = surf(fn.__name__); c = s.getCanvas(); c.clear(skia.ColorBLACK); fn(c, t); return snap(s)
    a0, a1 = S.HALL_CUT - S.XF / 2, S.HALL_CUT + S.XF / 2
    e0, e1 = S.EC0 - 0.4, S.EC0 + 0.4
    if t < a0:
        img = render(draw_kitchen)
    elif t < a1:
        u = S.ease((t - a0) / S.XF); img = render(draw_kitchen) * (1 - u) + render(draw_hallway) * u
    elif t < e0:
        img = render(draw_hallway)
    elif t < e1:
        u = S.ease((t - e0) / 0.8); img = render(draw_hallway) * (1 - u) + render(draw_endcard) * u
    else:
        img = render(draw_endcard)
    return img


def render_frame(fi):
    t = fi / FPS
    img = scene_rgb(t) * VIGN
    img += GRAIN[fi % len(GRAIN)] * 4.0                       # ~1.6 % film/paper grain
    fade = min(1.0, t / 1.0, max(0.0, (S.T_END - t) / S.EC_FADE_OUT))
    img *= fade
    # text layers drawn crisp on top
    s = surf("overlay"); c = s.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    ta = S.title_alpha(t)
    if ta > 0:
        tt = "The Second Cup"
        text(c, tt, 140, 200, F_TITLE, "#FAF1E2", ta * fade, shadow=0.6)
        c.drawLine(146, 230, 300, 230, paint(ACCENT, 0.8 * ta * fade, stroke=2))
    captions(c, t)
    watermark(c)
    ov = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.float32)
    a = ov[..., 3:4] / 255.0
    # overlay is premultiplied: out = src + dst*(1-a)
    img = ov[..., :3] + img * (1 - a)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", default="")
    ap.add_argument("--out", default=P_("07_final", "final.mp4"))
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    if args.stills:
        from PIL import Image
        os.makedirs(P_("06_qa", "preview"), exist_ok=True)
        for ts in args.stills.split(","):
            fi = int(round(float(ts) * FPS))
            Image.frombytes("RGB", (W, H), render_frame(fi)).save(P_("06_qa", "preview", f"t{float(ts):05.1f}.png"))
        print("previews written"); return
    nfr = int(round(S.T_END * FPS))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    cmd = [FFMPEG, "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", P_("03_audio", "mix_final.wav"), "-map", "0:v", "-map", "1:a",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-tune", "animation", "-maxrate", "7M", "-bufsize", "14M",
           "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", "-profile:v", "high", "-level", "4.1", "-g", "60",
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-t", f"{nfr / FPS:.3f}", "-movflags", "+faststart",
           "-metadata", "title=The Second Cup", "-metadata", "comment=BEYOND GRIEF. Procedural 2D animation + synthetic narration. Watermark: faiz agentic",
           args.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time(); B = 24
    with Pool(args.workers) as pool:
        for s0 in range(0, nfr, B):
            for buf in pool.map(render_frame, range(s0, min(nfr, s0 + B)), chunksize=4):
                ff.stdin.write(buf)
            if (s0 // B) % 10 == 0:
                print(f"frame {s0}/{nfr} {time.time() - t0:.0f}s", flush=True)
    ff.stdin.close(); rc = ff.wait()
    print(f"done rc={rc} frames={nfr} {time.time() - t0:.0f}s -> {args.out}"); sys.exit(rc)


if __name__ == "__main__":
    main()
