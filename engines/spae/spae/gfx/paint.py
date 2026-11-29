"""Paint / colour / geometry helpers shared by every drawing module (harvested from STRATA-MEDIA-002 cartoon.py)."""
from .backend import skia


def hexc(h):
    if not isinstance(h, str):
        return tuple(h)
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, u):
    a, b = hexc(a), hexc(b)
    return tuple(int(round(x + (y - x) * u)) for x, y in zip(a, b))


def C(c, a=1.0):
    r, g, b = hexc(c)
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


def rrect(c, l, t, r, b, rad, p):
    c.drawRRect(skia.RRect.MakeRectXY(R(l, t, r, b), rad, rad), p)


SRC_ATOP = skia.BlendMode.kSrcATop
