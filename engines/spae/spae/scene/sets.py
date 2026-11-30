"""
Set-piece library. Each element type is a function draw(c, el, ch, t) where `el` is the element dict from a
SCENE spec and `ch` the scene's evaluated channels (tod, rain, lamp, door, ... any custom channel).
Baseline pieces (window/curtain/shelf/lamp/counter/hallway/door/picture/sconce/mat) are ports of
STRATA-MEDIA-002; board/table/floor are new in v0.1 for education sets.
"""
import math
from ..gfx.backend import skia
from ..gfx.paint import paint, mix, lin, path, oval, R, rrect
from ..env import effects as fx
from ..anim.keyframes import clamp

ELEMENTS = {}
BIG_L, BIG_T, BIG_R, BIG_B = -700, -400, 2620, 1480


def element(name):
    def deco(fn):
        ELEMENTS[name] = fn; return fn
    return deco


def ch_value(el, ch, key, default):
    """Element parameter that may be bound to a scene channel: {"channel": "door"} or a literal."""
    v = el.get(key, default)
    if isinstance(v, dict) and "channel" in v:
        return ch.get(v["channel"], v.get("default", default))
    return v


# ----------------------------------------------------------------------------- walls & windows
def window_rects(scene):
    return [tuple(e["rect"]) for e in scene.get("elements", []) if e["type"] == "window"]


@element("wall")
def wall(c, el, ch, t, scene=None):
    p = skia.Path(); p.addRect(R(BIG_L, BIG_T, BIG_R, el.get("bottom_y", BIG_B)))
    for r in window_rects(scene or {}):
        p.addRect(R(*r))
    p.setFillType(skia.PathFillType.kEvenOdd)
    top, bot = el.get("colors", ["#EFE0C9", "#E3CFB3"])
    c.drawPath(p, paint("#000000", shader=lin((0, 0), (0, 1080), top, bot)))


def draw_window_view(c, el, ch, t):
    """Sky + glass: drawn BEFORE the room layer (seen through the wall hole)."""
    r = tuple(el["rect"])
    fx.sky(c, r, t, ch.get("tod", 0.8), ch.get("rain", 0.0), seed=el.get("seed", 5), skyline=el.get("skyline", True))
    fx.glass(c, r, t, ch.get("rain", 0.0), seed=el.get("seed", 5))


@element("window")
def window(c, el, ch, t, scene=None):
    x0, y0, x1, y1 = el["rect"]
    fr = paint(el.get("frame", "#F5EDE1"))
    rects = [R(x0 - 22, y0 - 22, x1 + 22, y0), R(x0 - 22, y1, x1 + 22, y1 + 14), R(x0 - 22, y0, x0, y1), R(x1, y0, x1 + 22, y1)]
    if el.get("mullions", True):
        ty = el.get("transom_y", (y0 + y1) / 2 - 7)
        rects += [R((x0 + x1) / 2 - 9, y0, (x0 + x1) / 2 + 9, y1), R(x0, ty, x1, ty + 14)]
    for r_ in rects:
        c.drawRect(r_, fr)
    cur = el.get("curtain")
    if cur:
        col = cur.get("color", "#D6B38D")
        sw = 6 * math.sin(t * 0.7)
        cp = skia.Path(); cp.moveTo(x1 + 10, y0 - 40); cp.lineTo(x1 + 130, y0 - 40)
        cp.quadTo(x1 + 140 + sw, 450, x1 + 150 + sw, 740); cp.lineTo(x1 + 30 + sw, 740); cp.quadTo(x1 + 40, 420, x1 + 10, y0 - 40); cp.close()
        c.drawPath(cp, paint(col))
        for k in range(3):
            c.drawLine(x1 + 45 + k * 30, y0 - 30, x1 + 50 + k * 32 + sw, 730, paint(mix(col, "#000000", 0.12), stroke=4))
    if el.get("rod", True):
        c.drawRect(R(x0 - 60, y0 - 52, x1 + 170, y0 - 40), paint("#8C6A4E"))


@element("shelf")
def shelf(c, el, ch, t, scene=None):
    x, y, w = el.get("x", 110), el.get("y", 330), el.get("w", 360)
    c.drawRect(R(x, y, x + w, y + 14), paint("#9B7454"))
    bx = x + 30
    for (bw, bh, col) in el.get("books", [(26, 92, "#7C9DB8"), (22, 80, "#C9775B"), (30, 100, "#8E9E89"), (20, 74, "#D9B26A")]):
        c.drawRect(R(bx, y - bh, bx + bw, y), paint(col)); bx += bw + 4
    if el.get("face_down_frame", False):
        c.drawRect(R(x + 190, y - 12, x + 290, y), paint("#6E5440"))
        c.drawRect(R(x + 195, y - 16, x + 285, y - 12), paint("#B89A7A"))


@element("lamp")
def lamp(c, el, ch, t, scene=None):
    lx, h = el.get("x", 700), el.get("drop", 150)
    on = ch.get(el.get("channel", "lamp"), 0.0)
    c.drawLine(lx, 0, lx, h, paint("#3A3A3A", stroke=3))
    c.drawPath(path((lx - 26, h), (lx + 26, h), (lx + 70, h + 65), (lx - 70, h + 65)), paint(el.get("color", "#3F4B3E")))
    oval(c, lx, h + 66, 26, 9, paint("#FFE7B0" if on > 0.3 else "#CFC6B0"))


@element("counter")
def counter(c, el, ch, t, scene=None):
    """Cabinets (back layer). Its front edge is drawn by 'counter_front' (front layer) to occlude actors."""
    x0, y = el.get("x0", 380), el["y"]
    c.drawRect(R(x0, y + 18, BIG_R, BIG_B), paint(el.get("cabinet", "#8E9E89")))
    for k in range(el.get("doors", 7)):
        dx = x0 + 20 + k * 305
        c.drawRect(R(dx, y + 44, dx + 285, 1060), paint(el.get("cabinet_line", "#7A8A75"), stroke=4, cap=False))
        rrect(c, dx + 130, y + 70, dx + 155, y + 78, 4, paint("#D7C9A6"))


@element("counter_front")
def counter_front(c, el, ch, t, scene=None):
    x0, y = el.get("x0", 380), el["y"]
    c.drawRect(R(x0, y, BIG_R, y + 18), paint(el.get("top", "#B88A62")))
    c.drawRect(R(x0, y, BIG_R, y + 4), paint(el.get("highlight", "#D3A97F")))


@element("hallway")
def hallway(c, el, ch, t, scene=None):
    wy, fy = el.get("wainscot_y", 640), el.get("floor_y", 960)
    c.drawRect(R(BIG_L, BIG_T, BIG_R, wy), paint("#000000", shader=lin((0, 0), (0, wy), *el.get("wall", ["#EBD3B0", "#E2C69E"]))))
    c.drawRect(R(BIG_L, wy, BIG_R, fy), paint(el.get("wainscot", "#C49B74")))
    c.drawRect(R(BIG_L, wy - 10, BIG_R, wy + 6), paint(el.get("rail", "#A8805C")))
    for k in range(-3, 13):
        c.drawRect(R(40 + k * 180, wy + 40, 190 + k * 180, fy - 40), paint(el.get("panel", "#B48C66"), stroke=4, cap=False))
    c.drawRect(R(BIG_L, fy, BIG_R, BIG_B), paint(el.get("floor", "#8E6B4E")))
    for k in range(-6, 14):
        c.drawLine(960 + k * 150, fy, 960 + k * 260, 1080, paint(el.get("floor_line", "#7C5C42"), stroke=3))


@element("picture")
def picture(c, el, ch, t, scene=None):
    l, tp, r, b = el.get("rect", [170, 250, 400, 420])
    c.drawRect(R(l, tp, r, b), paint("#F4EBDC")); c.drawRect(R(l, tp, r, b), paint("#8C6A4E", stroke=10, cap=False))
    c.drawCircle(l + 80, (tp + b) / 2 + 10, 40, paint("#E7A27C")); c.drawPath(path((l + 120, b - 20), (l + 190, tp + 50), (r - 10, b - 20)), paint("#8E9E89"))


@element("sconce")
def sconce(c, el, ch, t, scene=None):
    x, y = el.get("x", 580), el.get("y", 320)
    rrect(c, x - 20, y - 20, x + 20, y + 30, 8, paint("#E8D9B8"))
    c.drawCircle(x, y, 120, paint("#FFE2A6", 0.35, blur=50))


@element("door")
def door(c, el, ch, t, scene=None):
    DX0, DY0, DX1, DY1 = el.get("rect", [1250, 250, 1545, 960])
    op = clamp(ch_value(el, ch, "open", 0.0))
    c.drawRect(R(DX0 - 24, DY0 - 24, DX1 + 24, DY1), paint(el.get("frame", "#F2E6D3")))
    c.drawRect(R(DX0, DY0, DX1, DY1), paint("#000000", shader=lin((DX0, 0), (DX1, 0), "#FFE6B5", "#F5B978")))
    c.drawCircle(DX0 + 150, DY0 + 300, 260, paint("#FFF4D8", 0.6 * op, blur=60))
    pw = (DX1 - DX0) * (1 - 0.82 * op)
    skew = 30 * op
    pcol = mix(el.get("color", "#6F8C75"), el.get("open_color", "#5A735F"), op)
    c.drawPath(path((DX1 - pw, DY0 + skew), (DX1, DY0), (DX1, DY1), (DX1 - pw, DY1 - skew)), paint(pcol))
    if pw > 60:
        c.drawPath(path((DX1 - pw + 30, DY0 + skew + 40), (DX1 - 30, DY0 + 40), (DX1 - 30, DY0 + 320), (DX1 - pw + 30, DY0 + 320 + skew * 0.2)),
                   paint(mix(pcol, "#000000", 0.12), stroke=5))
        c.drawCircle(DX1 - pw + 34, 610, 11, paint("#D9B65E"))
    if op > 0:
        c.drawPath(path((DX0, DY1), (DX1 - pw, DY1), (DX1 - pw - 300, 1080), (DX0 - 520, 1080)), paint("#FFE2A8", 0.35 * op, blur=20))
    if el.get("mat", True):
        rrect(c, DX0 - 60, DY1 - 6, DX1 + 40, DY1 + 26, 8, paint("#B5523B"))


def door_opening(el, ch):
    DX0, DY0, DX1, DY1 = el.get("rect", [1250, 250, 1545, 960])
    pw = (DX1 - DX0) * (1 - 0.82 * clamp(ch_value(el, ch, "open", 0.0)))
    return (DX0, DY0, DX1 - pw, DY1)


# ----------------------------------------------------------------------------- education sets (new in v0.1)
@element("board")
def board(c, el, ch, t, scene=None):
    l, tp, r, b = el.get("rect", [180, 140, 1060, 640])
    kind = el.get("kind", "white")
    rrect(c, l - 18, tp - 18, r + 18, b + 18, 14, paint(el.get("frame", "#C9B08A")))
    rrect(c, l, tp, r, b, 6, paint("#FBFBF7" if kind == "white" else "#2F4A3E"))
    c.drawPath(path((l + 30, tp + 10), (l + 110, tp + 10), (l + 10, b - 10), (l - 10 + 30, b - 10)), paint("#FFFFFF", 0.10 if kind == "white" else 0.05))
    c.drawRect(R(l + 40, b + 18, r - 40, b + 30), paint(mix(el.get("frame", "#C9B08A"), "#000000", 0.2)))


@element("table")
def table(c, el, ch, t, scene=None):
    x0, x1, y = el.get("x0", 1050), el.get("x1", 1800), el.get("y", 760)
    col = el.get("color", "#C79A6B")
    c.drawRect(R(x0 + 30, y + 20, x0 + 54, 1060), paint(mix(col, "#000000", 0.25)))
    c.drawRect(R(x1 - 54, y + 20, x1 - 30, 1060), paint(mix(col, "#000000", 0.25)))
    rrect(c, x0, y, x1, y + 26, 8, paint(col))
    c.drawRect(R(x0, y, x1, y + 5), paint(mix(col, "#FFFFFF", 0.25)))


@element("floor")
def floor(c, el, ch, t, scene=None):
    y = el.get("y", 960)
    c.drawRect(R(BIG_L, y, BIG_R, BIG_B), paint(el.get("color", "#B98F67")))
    for k in range(-6, 14):
        c.drawLine(960 + k * 150, y, 960 + k * 260, 1080, paint(mix(el.get("color", "#B98F67"), "#000000", 0.1), stroke=3))


# ----------------------------------------------------------------------------- outdoor education sets (v0.2)
@element("sky")
def sky_plain(c, el, ch, t, scene=None):
    """Flat-design daytime sky gradient (no weather simulation)."""
    top, bot = el.get("colors", ["#8CC9F0", "#DDF1FB"])
    c.drawRect(R(BIG_L, BIG_T, BIG_R, el.get("bottom_y", 900)), paint("#000000", shader=lin((0, 0), (0, el.get("bottom_y", 900)), top, bot)))


@element("cloud")
def cloud(c, el, ch, t, scene=None):
    """Soft cloud drifting horizontally at `speed` px/s, wrapping across the frame."""
    x0, y, s = el.get("x", 400), el.get("y", 180), el.get("scale", 1.0)
    span = BIG_R - BIG_L
    x = BIG_L + ((x0 - BIG_L + el.get("speed", 12) * t) % span)
    col = paint(el.get("color", "#FFFFFF"), el.get("alpha", 0.92))
    for dx, dy, r in ((-70, 10, 52), (-10, -18, 70), (60, 6, 56), (110, 20, 40), (-120, 26, 36)):
        c.drawCircle(x + dx * s, y + dy * s, r * s, col)
    c.drawRect(R(x - 150 * s, y + 20 * s, x + 150 * s, y + 62 * s), col)


@element("hills")
def hills(c, el, ch, t, scene=None):
    """Two rolling hill bands behind the ground."""
    y = el.get("y", 760)
    for k, (col, amp, ph, dy) in enumerate(((el.get("far", "#9ED39A"), 60, 0.3, -50), (el.get("near", "#7CC27A"), 40, 1.7, 0))):
        p = skia.Path(); p.moveTo(BIG_L, BIG_B)
        for xx in range(BIG_L, BIG_R + 1, 40):
            p.lineTo(xx, y + dy - amp * math.sin(xx / 380 + ph) - 0.5 * amp * math.sin(xx / 170 + 2 * ph))
        p.lineTo(BIG_R, BIG_B); p.close()
        c.drawPath(p, paint(col))


@element("ground")
def ground(c, el, ch, t, scene=None):
    """Grass strip with simple tufts."""
    y = el.get("y", 860)
    col = el.get("color", "#5DAE5B")
    c.drawRect(R(BIG_L, y, BIG_R, BIG_B), paint(col))
    c.drawRect(R(BIG_L, y, BIG_R, y + 8), paint(mix(col, "#FFFFFF", 0.2)))
    dark = paint(mix(col, "#000000", 0.18), stroke=4)
    for k in range(0, 40):
        x = -40 + k * 53 + 17 * math.sin(k * 2.3)
        yy = y + 40 + (k * 37) % 150
        c.drawLine(x, yy, x - 6, yy - 16, dark); c.drawLine(x + 6, yy, x + 8, yy - 18, dark)
