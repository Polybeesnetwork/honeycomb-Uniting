"""
Animated prop library. Every prop is a registered function:

    draw(c, x, y, ang, t, **params)

(x, y) is the prop's anchor: for hand-held props it is the GRIP (where the hand goes); for resting props
it is the documented anchor below. Parameters are plain JSON values so props can be keyframed from a timeline.
Baseline props (mug, teapot, plant, steam, liquid stream) are ports of STRATA-MEDIA-002; education props are new in v0.1.
"""
import math
from ..gfx.backend import skia
from ..gfx.paint import paint, mix, path, oval, R, rrect, hexc

REGISTRY = {}
ANCHORS = {}        # prop type -> dict of named local points (e.g. spout tip) for pour/attach maths


def prop(name, **anchors):
    def deco(fn):
        REGISTRY[name] = fn; ANCHORS[name] = anchors
        return fn
    return deco


def draw(c, ptype, x, y, ang, t, **params):
    if ptype not in REGISTRY:
        raise KeyError(f"unknown prop type '{ptype}' (have: {sorted(REGISTRY)})")
    ts = params.pop("time_scale", 1.0)          # e.g. slower sway for a background prop
    REGISTRY[ptype](c, x, y, ang, t * ts, **params)


# ----------------------------------------------------------------------------- effects used by props
def steam(c, cx, cy, a, t):
    for k in range(3):
        ph = (t * 0.55 + k / 3) % 1.0
        pts = []
        for j in range(9):
            u = j / 8
            pts.append((cx + (k - 1) * 12 + 9 * math.sin(u * 5 + t * 2.2 + k * 2) * u, cy - u * 95 - ph * 30))
        pa = skia.Path(); pa.moveTo(*pts[0])
        for q in pts[1:]:
            pa.lineTo(*q)
        c.drawPath(pa, paint("#FFFFFF", a * 0.32 * math.sin(math.pi * ph), stroke=7, blur=3))


def stream(c, p0, p1, t, col, width=7, a=0.9):
    """Liquid stream between two points (wobbling)."""
    pa = skia.Path(); pa.moveTo(*p0)
    mx = (p0[0] + p1[0]) / 2 + 4 * math.sin(t * 20)
    pa.quadTo(mx + 6, p0[1] + (p1[1] - p0[1]) * 0.25, p1[0] + 1.5 * math.sin(t * 31), p1[1])
    c.drawPath(pa, paint(col, a, stroke=width))
    c.drawPath(pa, paint("#FFFFFF", 0.25 * a, stroke=width * 0.35))


# ----------------------------------------------------------------------------- baseline props
@prop("mug", rim_right=(66, -34), centre=(37, 0))
def mug(c, x, y, ang, t, color="#C9775B", steam_amount=0.0, **_):
    c.save(); c.translate(x, y); c.rotate(ang)
    rrect(c, 8, -34, 66, 26, 10, paint(color))
    rrect(c, 8, -34, 66, -24, 6, paint(mix(color, "#FFFFFF", 0.25)))
    c.drawRect(R(48, -24, 58, 20), paint("#FFFFFF", 0.13))
    c.drawOval(R(-8, -20, 18, 14), paint(mix(color, "#000000", 0.12), stroke=8))
    c.restore()
    if steam_amount > 0.01:
        steam(c, x + 37, y - 40, steam_amount, t)


@prop("teapot", spout_tip=(140, -32))
def teapot(c, x, y, ang, t, color="#EDE3D1", band="#8FB0C4", **_):
    c.save(); c.translate(x, y); c.rotate(ang)
    c.drawPath(path((96, -8), (140, -36), (146, -28), (112, 18)), paint(mix(color, "#000000", 0.06)))
    c.drawOval(R(-4, -24, 26, 26), paint(mix(color, "#000000", 0.18), stroke=9))
    oval(c, 60, 0, 54, 42, paint(color))
    c.drawRect(R(10, -6, 112, 6), paint(band, 0.85))
    oval(c, 60, -40, 24, 7, paint(mix(color, "#000000", 0.08)))
    oval(c, 60, -50, 7, 7, paint(band))
    oval(c, 40, -16, 14, 8, paint("#FFFFFF", 0.35))
    c.restore()


@prop("plant", soil=(0, -92))
def plant(c, x, y, ang, t, growth=0.45, droop=0.0, bloom=0.0, pot="#C7724F", leaf="#6E9E5A", leaf_dead="#A99A5B",
          flower="#F4A9A0", **_):
    """Anchor = pot base centre. growth 0..1, droop 0..1 (wilting), bloom 0..1."""
    px, py, g, d, b = x, y, growth, droop, bloom
    stems = [(-14, -24, 0.9, 0.0), (6, 6, 1.1, 0.0), (18, 30, 0.85, 0.0), (-4, -48, 0.7, 0.62), (12, 52, 0.7, 0.78)]
    leafc = mix(leaf, leaf_dead, d)
    for i, (dx, angd, lf, appear) in enumerate(stems):
        gg = max(0.0, min(1.0, (g - appear) / max(0.2, 1 - appear))) if appear > 0 else g
        if gg <= 0.01:
            continue
        L = 190 * lf * (0.35 + 0.65 * gg)
        a = math.radians(angd + 2.5 * math.sin(t * 1.3 + i))
        bx, by = px + dx, py - 88
        droop_i = d * (0.8 + 0.2 * math.sin(i))
        ex = bx + math.sin(a) * L * (1 - 0.25 * droop_i) + math.copysign(60 * droop_i, math.sin(a) + 0.2)
        ey = by - math.cos(a) * L * (1 - 0.55 * droop_i) + 70 * droop_i
        cx1, cy1 = bx + math.sin(a) * L * 0.4, by - math.cos(a) * L * 0.55
        pa = skia.Path(); pa.moveTo(bx, by); pa.quadTo(cx1, cy1, ex, ey)
        c.drawPath(pa, paint(mix("#5E8A4C", "#8C8150", d), stroke=6))
        for j, u in enumerate((0.45, 0.7, 0.95)):
            lx = (1 - u) ** 2 * bx + 2 * (1 - u) * u * cx1 + u * u * ex
            ly = (1 - u) ** 2 * by + 2 * (1 - u) * u * cy1 + u * u * ey
            side = 1 if (j + i) % 2 == 0 else -1
            la = math.degrees(a) + side * (55 + 50 * droop_i) + (40 * droop_i if side < 0 else 0)   # per-stem droop (baseline)
            sz = (24 + 10 * gg) * (0.8 if j == 2 else 1.0)
            c.save(); c.translate(lx, ly); c.rotate(la)
            lp = skia.Path(); lp.moveTo(0, 0); lp.quadTo(sz * 0.55, -sz * 0.55, 0, -sz * 1.6); lp.quadTo(-sz * 0.55, -sz * 0.55, 0, 0)
            c.drawPath(lp, paint(leafc)); c.drawLine(0, 0, 0, -sz * 1.3, paint(mix(leafc, "#000000", 0.2), stroke=2))
            c.restore()
        if i == 1 and b > 0.01:
            r = 26 * b
            for k in range(6):
                an = math.radians(k * 60 + t * 6)
                oval(c, ex + math.cos(an) * r * 0.7, ey + math.sin(an) * r * 0.7, r * 0.55, r * 0.55, paint(flower))
            oval(c, ex, ey, r * 0.38, r * 0.38, paint("#F6CF62"))
            c.drawCircle(ex, ey, r * 2.4, paint("#FFE9B0", 0.25 * b, blur=18))
    c.drawPath(path((px - 55, py - 92), (px + 55, py - 92), (px + 42, py), (px - 42, py)), paint(pot))
    c.drawRect(R(px - 60, py - 98, px + 60, py - 78), paint(mix(pot, "#000000", 0.1)))
    c.drawPath(path((px + 18, py - 76), (px + 34, py - 76), (px + 26, py - 4), (px + 14, py - 4)), paint("#FFFFFF", 0.12))
    oval(c, px, py - 94, 54, 7, paint("#4A3426"))


# ----------------------------------------------------------------------------- education props (new in v0.1)
def _pop_scale(pop):
    """0..1 appearance -> overshoot scale (out_back)."""
    if pop >= 1:
        return 1.0
    u = max(0.0, pop) - 1
    return max(0.0, u * u * (2.70158 * u + 1.70158) + 1)


@prop("apple")
def apple(c, x, y, ang, t, scale=1.0, pop=1.0, color="#D9443A", highlight=True, **_):
    """Anchor = bottom centre (sits on a surface). pop 0..1 animates appearance with overshoot."""
    s = scale * _pop_scale(pop)
    if s <= 0.01:
        return
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    oval(c, 0, 6, 46, 10, paint("#000000", 0.15, blur=6))
    body = skia.Path(); body.moveTo(0, -78)
    body.cubicTo(30, -98, 66, -72, 56, -34); body.cubicTo(50, -6, 24, 4, 0, -6)
    body.cubicTo(-24, 4, -50, -6, -56, -34); body.cubicTo(-66, -72, -30, -98, 0, -78); body.close()
    c.drawPath(body, paint(color))
    if highlight:
        oval(c, -26, -56, 9, 15, paint("#FFFFFF", 0.35))
    c.drawLine(0, -76, 6, -100, paint("#6B4A2E", stroke=6))
    lf = skia.Path(); lf.moveTo(8, -92); lf.quadTo(30, -112, 44, -96); lf.quadTo(26, -82, 8, -92); lf.close()
    c.drawPath(lf, paint("#6E9E5A"))
    c.restore()


@prop("star")
def star(c, x, y, ang, t, scale=1.0, pop=1.0, color="#F2C94C", **_):
    s = scale * _pop_scale(pop)
    if s <= 0.01:
        return
    pts = []
    for k in range(10):
        r = 46 if k % 2 == 0 else 20
        a = math.radians(-90 + k * 36)
        pts.append((r * math.cos(a), r * math.sin(a)))
    c.save(); c.translate(x, y); c.rotate(ang + 6 * math.sin(t * 2)); c.scale(s, s)
    c.drawPath(path(*pts), paint(color))
    c.drawPath(path(*pts), paint(mix(color, "#000000", 0.25), stroke=4))
    c.restore()


@prop("block")
def block(c, x, y, ang, t, scale=1.0, pop=1.0, color="#1768AD", size=70, **_):
    """Unit cube for counting/place value. Anchor = bottom centre."""
    s = scale * _pop_scale(pop)
    if s <= 0.01:
        return
    h = size
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    c.drawPath(path((-h / 2, -h), (-h / 2 + 16, -h - 14), (h / 2 + 16, -h - 14), (h / 2, -h)), paint(mix(color, "#FFFFFF", 0.3)))
    c.drawPath(path((h / 2, -h), (h / 2 + 16, -h - 14), (h / 2 + 16, -14), (h / 2, 0)), paint(mix(color, "#000000", 0.25)))
    c.drawRect(R(-h / 2, -h, h / 2, 0), paint(color))
    c.restore()


@prop("number_tile")
def number_tile(c, x, y, ang, t, text="1", scale=1.0, pop=1.0, color="#F2C94C", ink="#17324B", font=None, size=120, **_):
    """Rounded tile with a numeral/symbol. Anchor = centre. `font` is a skia.Font injected by the scene."""
    s = scale * _pop_scale(pop)
    if s <= 0.01:
        return
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    rrect(c, -size / 2 + 6, -size / 2 + 8, size / 2 + 6, size / 2 + 8, 22, paint("#000000", 0.18, blur=6))
    rrect(c, -size / 2, -size / 2, size / 2, size / 2, 22, paint(color))
    if font is not None:
        w = font.measureText(str(text))
        c.drawString(str(text), -w / 2, size * 0.27, font, paint(ink))
    c.restore()


@prop("beaker")
def beaker(c, x, y, ang, t, scale=1.0, level=0.5, liquid="#5BB4E5", bubbles=0.0, **_):
    """Science beaker. Anchor = bottom centre. level 0..1, bubbles 0..1 (animated)."""
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(scale, scale)
    w, h = 120, 170
    lv = max(0.0, min(1.0, level))
    c.drawRect(R(-w / 2 + 6, -h * lv * 0.9, w / 2 - 6, -6), paint(liquid, 0.85))
    oval(c, 0, -h * lv * 0.9, w / 2 - 6, 6, paint(mix(liquid, "#FFFFFF", 0.35)))
    for k in range(int(8 * bubbles)):
        ph = (t * 0.8 + k * 0.137) % 1.0
        by = -6 - ph * (h * lv * 0.9 - 12)
        c.drawCircle(-w / 2 + 18 + (k * 23) % (w - 36), by, 4 + (k % 3), paint("#FFFFFF", 0.6 * (1 - ph)))
    glass = path((-w / 2, -h), (-w / 2, -8), (-w / 2 + 8, 0), (w / 2 - 8, 0), (w / 2, -8), (w / 2, -h), close=False)
    c.drawPath(glass, paint("#DDEAF2", 0.9, stroke=6))
    c.drawLine(w / 2, -h, w / 2 + 14, -h - 10, paint("#DDEAF2", 0.9, stroke=6))
    for k in range(1, 4):
        c.drawLine(w / 2 - 22, -h * k / 4, w / 2 - 6, -h * k / 4, paint("#9FB4C2", stroke=3))
    c.restore()


# ---------------------------------------------------------------- SVG assets (v0.2)
@prop("svg")
def svg_asset(c, x, y, ang, t, asset=None, scale=1.0, height=None, width=None, anchor="center", flip_x=False,
              opacity=1.0, pop=1.0, motions=None, parts=None, hide=(), colors=None, talk=0.0, mouth_shape=None,
              gait=None, gait_phase=0.0, gait_amount=0.0, aim=None, aim_target=None, aim_amount=None, **params):
    """Registered SVG asset (see spae/svg). Motion intensities can be keyframed as flat params `motion_<name>`;
    `talk` (0..1) drives the rig's "talk" motion and is filled from narration when the prop has `talk_from`."""
    from ..svg import registry
    a = registry.get(asset)
    m = dict(motions or {})
    for k, v in params.items():
        if k.startswith("motion_") and v is not None:
            m[k[7:]] = v
    if mouth_shape is not None and "mouth" in a.rig:
        m.pop("talk", None)                     # visemes replace the scale-based talk motion
    elif talk and "talk" in a.rig.get("motions", {}):
        m["talk"] = talk
    s = _pop_scale(pop)
    if s <= 0:
        return
    parts = {k: dict(v) for k, v in (parts or {}).items()}
    if gait and gait_amount:                    # v0.2 locomotion: whole-body gait (auto-driven from the pos track)
        from ..rig.locomotion import mascot_gait
        sz = (height or (a.view[3] * scale)) / 300.0
        g = mascot_gait(gait, gait_phase, gait_amount, sz)
        y += g["dy"]
        ang = ang + g["rotate"] * (-1 if flip_x else 1)
        s = s * g["sy"]
    if aim and aim_target is not None:          # v0.2 single-bone IK: rotate a part so its anchor points at the target
        from ..rig.locomotion import aim_rotation
        amt = aim.get("amount", 1.0) if aim_amount is None else aim_amount
        if amt:
            place = dict(x=x, y=y, scale=scale * s if not height else 1.0, height=height * s if height else None,
                         width=width * s if width and not height else None, rotation=ang, anchor=anchor, flip_x=flip_x)
            root = a.placement(**place)
            inv = skia.Matrix(); root.invert(inv)
            tx, ty = inv.mapXY(*aim_target)
            pv = a.rig["parts"][aim["part"]].get("pivot", a.anchors["center"])
            tip = a.anchors[aim["anchor"]]
            rot = aim_rotation(pv, tip, (tx, ty), tuple(aim.get("limit", (-150, 150))))
            pp = parts.setdefault(aim["part"], {})
            pp["rotate"] = pp.get("rotate", 0.0) + rot * amt
            if aim.get("suppress_motion"):
                m.pop(aim["suppress_motion"], None)
    a.draw(c, x, y, scale=scale * s if not height else 1.0, height=height * s if height else None,
           width=width * s if width and not height else None, rotation=ang, anchor=anchor, flip_x=flip_x,
           opacity=opacity, parts=parts, hide=hide, t=t, motions=m, colors=colors, mouth_shape=mouth_shape)


# v0.2: register the educational visual library (number lines, fractions, rulers, …) as prop types
from ..edu import components as _edu  # noqa: E402,F401
