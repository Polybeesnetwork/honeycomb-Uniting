"""
Educational visual library (SPAE v0.2). Every component is a registered prop type, so a lesson uses it from a
SCENE spec and animates it from TIMELINE tracks (`prop.<id>.<param>`) without any engine change.

Common conventions:
- (x, y) is the component's documented anchor (see each docstring). Coordinates are world pixels (1920x1080 stage).
- `reveal`-style params are floats. Their fractional part animates the next item (pop / draw-on), so a linear
  keyframe 0 -> N reveals N items one after another.
- Colours are hex strings; text uses Andika (SIL OFL, designed for beginning readers) unless `font` names another
  vendored TTF.
- Components never read the clock except for gentle idle effects (`pulse`), so stills are deterministic.

Components:
  number_line, dot_array, counting_group, multiplication_array, fraction_circle, fraction_bar, bar_model,
  shape, ruler, equation, plant_growth, sun, droplets, arrow, callout, highlight_ring
"""
import math
from ..gfx.backend import skia
from ..gfx.paint import paint, mix, R, rrect, oval
from ..props.library import prop, _pop_scale, REGISTRY
from ..text.overlay import font as _font

INK = "#17324B"
BLUE, ORANGE, EMERALD, PURPLE, YELLOW = "#1768AD", "#D97119", "#087D63", "#7051A3", "#F2C94C"


def F(size, name="Andika-Bold"):
    return _font(name, size)


def text_c(c, s, x, y, size, col=INK, a=1.0, name="Andika-Bold", anchor="center"):
    """Text with its visual centre (anchor='center') or left baseline-middle ('left') at (x, y)."""
    if a <= 0 or s == "":
        return 0.0
    f = F(size, name)
    w = f.measureText(s)
    m = f.getMetrics()
    base = y - (m.fAscent + m.fDescent) / 2
    xx = x - w / 2 if anchor == "center" else (x - w if anchor == "right" else x)
    c.drawString(s, xx, base, f, paint(col, a))
    return w


def frac_part(v, i):
    """Appearance (0..1) of item i when `v` items are revealed."""
    return max(0.0, min(1.0, v - i))


def draw_on(c, p, progress, pnt):
    """Stroke `p` up to `progress` (0..1) of its length (draw-on animation)."""
    if progress <= 0:
        return
    if progress >= 1:
        c.drawPath(p, pnt); return
    meas = skia.PathMeasure(p, False)
    dst = skia.Path()
    total, segs = 0.0, []
    while True:
        segs.append(meas.getLength()); total += segs[-1]
        if not meas.nextContour():
            break
    meas = skia.PathMeasure(p, False)
    remain = total * progress
    for L in segs:
        if remain <= 0:
            break
        meas.getSegment(0, min(L, remain), dst, True)
        remain -= L
        if not meas.nextContour():
            break
    c.drawPath(dst, pnt)


def arrow_head(c, tip, ang, size, col, a=1.0):
    p = skia.Path()
    p.moveTo(*tip)
    for s in (-1, 1):
        p.lineTo(tip[0] - size * math.cos(ang + s * 0.45), tip[1] - size * math.sin(ang + s * 0.45))
    p.close()
    c.drawPath(p, paint(col, a))


# ------------------------------------------------------------------ 1. number line
@prop("number_line")
def number_line(c, x, y, ang, t, start=0, end=10, step=1, length=1400, reveal=1.0, color=INK, label_size=44,
                labels=True, highlight=(), highlight_color=ORANGE, marker=None, marker_color=ORANGE, marker_label=None,
                jumps=0.0, jump_from=0, jump_size=1, jump_color=PURPLE, label_reveal=None, thickness=6, **_):
    """Anchor: left end of the line. `reveal` 0..1 draws the line; `label_reveal` (count) pops tick labels in order
    (defaults to all when the line is drawn). `marker` (float value) slides a pointer; `jumps` (float count)
    draws hop arcs of `jump_size` starting at `jump_from`."""
    if reveal <= 0:
        return
    n = int(round((end - start) / step))
    px = length / max(n, 1)
    vx = lambda v: x + (v - start) / step * px
    c.save()
    if ang:
        c.rotate(ang, x, y)
    L = length * max(0.0, min(1.0, reveal))
    c.drawLine(x - 20, y, x - 20 + (L + 40) * min(1, reveal), y, paint(color, 1, stroke=thickness))
    if reveal >= 1:
        arrow_head(c, (x + length + 40, y), 0, 26, color)
        arrow_head(c, (x - 40, y), math.pi, 26, color)
    lr = (n + 1) if label_reveal is None else label_reveal
    for i in range(n + 1):
        v = start + i * step
        if vx(v) - x > L + 0.5:
            break
        hl = v in highlight
        c.drawLine(vx(v), y - 18, vx(v), y + 18, paint(highlight_color if hl else color, 1, stroke=thickness - 1))
        k = frac_part(lr, i)
        if labels and k > 0:
            s = _pop_scale(k)
            c.save(); c.translate(vx(v), y + 52); c.scale(s, s)
            if hl:
                c.drawCircle(0, 0, label_size * 0.72, paint(highlight_color, 0.9))
            vs = f"{v:g}"
            text_c(c, vs, 0, 0, label_size, "#FFFFFF" if hl else color)
            c.restore()
    # hops
    for j in range(int(math.ceil(jumps))):
        k = frac_part(jumps, j)
        a0 = vx(jump_from + j * jump_size); a1 = vx(jump_from + (j + 1) * jump_size)
        h = min(120, (a1 - a0) * 0.6)
        p = skia.Path(); p.moveTo(a0, y - 10); p.quadTo((a0 + a1) / 2, y - 10 - 2 * h, a1, y - 10)
        draw_on(c, p, k, paint(jump_color, 1, stroke=6))
        if k >= 1:
            arrow_head(c, (a1, y - 10), math.atan2(2 * h, (a1 - a0) / 2), 22, jump_color)
    if marker is not None:
        mx = vx(marker)
        p = skia.Path(); p.moveTo(mx, y - 24); p.lineTo(mx - 22, y - 66); p.lineTo(mx + 22, y - 66); p.close()
        c.drawPath(p, paint(marker_color))
        c.drawPath(p, paint(INK, 1, stroke=4))
        if marker_label:
            text_c(c, str(marker_label), mx, y - 100, label_size, marker_color)
    c.restore()


# ------------------------------------------------------------------ 2. dot array / ten frame
@prop("dot_array")
def dot_array(c, x, y, ang, t, rows=2, cols=5, spacing=90, radius=30, reveal=None, color=BLUE, empty_color=None,
              frame=False, frame_color=INK, group=0, group_color=ORANGE, order="row", highlight_rows=0.0,
              highlight_color=YELLOW, **_):
    """Anchor: top-left corner of the grid. `reveal` (count, default all) pops dots in reading order; `frame`
    draws ten-frame style cells; `group` recolours dots in groups of that size (e.g. 5); `highlight_rows` (float)
    sweeps a highlight band row by row (multiplication reading)."""
    total = rows * cols
    rv = total if reveal is None else reveal
    w, h = cols * spacing, rows * spacing
    for r in range(rows):
        k = max(0.0, min(1.0, highlight_rows - r))
        if k > 0:
            rrect(c, x - 8, y + r * spacing + 4, x - 8 + (w + 16) * k, y + (r + 1) * spacing - 4, 18, paint(highlight_color, 0.55))
    if frame:
        for r in range(rows):
            for q in range(cols):
                c.drawRect(R(x + q * spacing, y + r * spacing, x + (q + 1) * spacing, y + (r + 1) * spacing), paint(frame_color, 1, stroke=5, cap=False))
    for i in range(total):
        r, q = (i // cols, i % cols) if order == "row" else (i % rows, i // rows)
        cx, cy = x + (q + 0.5) * spacing, y + (r + 0.5) * spacing
        k = frac_part(rv, i)
        if k <= 0:
            if empty_color:
                c.drawCircle(cx, cy, radius, paint(empty_color, 1, stroke=4))
            continue
        col = group_color if group and (i // group) % 2 == 1 else color
        rr = radius * _pop_scale(k)
        c.drawCircle(cx, cy, rr, paint(col))
        c.drawCircle(cx - rr * 0.3, cy - rr * 0.3, rr * 0.28, paint("#FFFFFF", 0.35))


# ------------------------------------------------------------------ 3. counting objects
@prop("counting_group")
def counting_group(c, x, y, ang, t, item="apple", count=5.0, cols=5, spacing=170, row_spacing=170, scale=1.0,
                   numbered=0.0, number_color=INK, number_size=48, highlight=None, highlight_color=YELLOW,
                   item_params=None, bounce=None, number_offset=100, **_):
    """Anchor: centre of the first object. `count` (float) pops objects in; `numbered` (float) pops the counting
    numbers above them; `item` is any registered prop type (apple, star, block, svg …) with `item_params`
    (e.g. {"asset": "epal", "height": 120} for an SVG). `highlight` (index) rings one object; `bounce` (index,
    float) hops the object being counted."""
    ip = dict(item_params or {})
    n = int(math.ceil(count))
    for i in range(n):
        k = frac_part(count, i)
        r, q = divmod(i, cols)
        ox, oy = x + q * spacing, y + r * row_spacing
        if bounce is not None and int(bounce) == i:
            oy -= 40 * math.sin(math.pi * (bounce - int(bounce)))
        if highlight is not None and int(highlight) == i:
            c.drawCircle(ox, oy, 80 * scale, paint(highlight_color, 0.45))
        prm = dict(ip)
        prm["pop"] = k
        if item == "svg":
            prm.setdefault("scale", scale)
        else:
            prm["scale"] = prm.get("scale", 1.0) * scale
        REGISTRY[item](c, ox, oy, 0.0, t, **prm)
        kn = frac_part(numbered, i)
        if kn > 0:
            s = _pop_scale(kn)
            c.save(); c.translate(ox, oy - number_offset * scale); c.scale(s, s)
            text_c(c, str(i + 1), 0, 0, number_size, number_color)
            c.restore()


# ------------------------------------------------------------------ 4. multiplication array
@prop("multiplication_array")
def multiplication_array(c, x, y, ang, t, rows=3, cols=4, spacing=80, radius=26, reveal_rows=None, color=BLUE,
                         alt_color=EMERALD, show_labels=True, equation=1.0, label_size=44, ink=INK, **_):
    """Anchor: top-left of the array. Rows appear one by one with `reveal_rows` (float); row labels '1 × cols',
    '2 × cols' … count up beside them; `equation` (0..1) fades in 'rows × cols = product' underneath."""
    rr = rows if reveal_rows is None else reveal_rows
    for r in range(rows):
        k = frac_part(rr, r)
        if k <= 0:
            continue
        for q in range(cols):
            kk = max(0.0, min(1.0, k * cols - q))
            if kk > 0:
                c.drawCircle(x + (q + 0.5) * spacing, y + (r + 0.5) * spacing, radius * _pop_scale(kk), paint(color if r % 2 == 0 else alt_color))
        if show_labels and k >= 1:
            text_c(c, f"{(r + 1) * cols}", x + cols * spacing + 50, y + (r + 0.5) * spacing, label_size * 0.8, ink, anchor="left")
    if equation > 0:
        text_c(c, f"{rows} × {cols} = {rows * cols}", x + cols * spacing / 2, y + rows * spacing + 60, label_size, ink, a=equation)


# ------------------------------------------------------------------ 5. fractions
def _slice(cx, cy, r, a0, a1):
    p = skia.Path()
    p.moveTo(cx, cy)
    p.arcTo(R(cx - r, cy - r, cx + r, cy + r), a0, a1 - a0, False)
    p.close()
    return p


@prop("fraction_circle")
def fraction_circle(c, x, y, ang, t, denominator=4, shaded=0.0, radius=200, cut=1.0, color=ORANGE, empty="#FFF6E0",
                    ink=INK, explode=0.0, label=None, label_alpha=0.0, label_size=72, start_angle=-90, prev_denominator=None,
                    **_):
    """Anchor: centre. `denominator` equal parts; `cut` (0..1) draws the cut lines from the centre outwards;
    `shaded` (float) fills parts one by one (the fraction animates in); `explode` (px) separates the pieces;
    `label` ('auto' -> 'shaded/denominator') with `label_alpha`, drawn as a stacked fraction to the right."""
    d = max(1, int(denominator))
    sweep = 360.0 / d
    cutting = d > 1 and cut < 1
    for i in range(d):
        a0 = start_angle + i * sweep
        mid = math.radians(a0 + sweep / 2)
        ex = 0.0 if cutting else explode
        ox, oy = x + ex * math.cos(mid), y + ex * math.sin(mid)
        k = frac_part(shaded, i)
        if d == 1:
            c.drawCircle(ox, oy, radius, paint(mix(empty, color, k)))
            c.drawCircle(ox, oy, radius, paint(ink, 1, stroke=6))
            continue
        sl = _slice(ox, oy, radius, a0, a0 + sweep)
        c.drawPath(sl, paint(empty))
        if k > 0:
            c.drawPath(_slice(ox, oy, radius, a0, a0 + sweep * k), paint(color))
        if not cutting:
            c.drawPath(sl, paint(ink, 1, stroke=6))
    if cutting:                                   # outline + spokes drawn on from the centre
        c.drawCircle(x, y, radius, paint(ink, 1, stroke=6))
        for i in range(d):
            a = math.radians(start_angle + i * sweep)
            p = skia.Path(); p.moveTo(x, y); p.lineTo(x + radius * math.cos(a), y + radius * math.sin(a))
            draw_on(c, p, cut, paint(ink, 1, stroke=6))
    if label is not None and label_alpha > 0:
        s = f"{int(round(shaded))}/{d}" if label == "auto" else str(label)
        fraction_text(c, s, x + radius + 130, y, label_size, ink, label_alpha)


def fraction_text(c, s, x, y, size, col=INK, a=1.0):
    """Draw 'a/b' as a stacked fraction centred at (x, y); other strings as plain text."""
    if "/" in s and all(p.strip().isdigit() for p in s.split("/")):
        n, d = (p.strip() for p in s.split("/"))
        w = max(F(size).measureText(n), F(size).measureText(d)) + size * 0.3
        text_c(c, n, x, y - size * 0.62, size, col, a)
        c.drawLine(x - w / 2, y, x + w / 2, y, paint(col, a, stroke=max(3, size / 14)))
        text_c(c, d, x, y + size * 0.62, size, col, a)
        return w
    return text_c(c, s, x, y, size, col, a)


@prop("fraction_bar")
def fraction_bar(c, x, y, ang, t, denominator=4, shaded=0.0, width=800, height=110, cut=1.0, color=BLUE, empty="#FFFFFF",
                 ink=INK, label=None, label_alpha=0.0, label_size=60, **_):
    """Anchor: left-centre. A bar split into `denominator` equal parts; `shaded` (float) fills parts left to right;
    `cut` (0..1) draws the dividers; `label` drawn to the right ('auto' -> 'shaded/denominator')."""
    d = max(1, int(denominator))
    top, pw = y - height / 2, width / d
    c.drawRect(R(x, top, x + width, top + height), paint(empty))
    for i in range(d):
        k = frac_part(shaded, i)
        if k > 0:
            c.drawRect(R(x + i * pw, top, x + i * pw + pw * k, top + height), paint(color))
    for i in range(1, d):
        p = skia.Path(); p.moveTo(x + i * pw, top); p.lineTo(x + i * pw, top + height)
        draw_on(c, p, cut, paint(ink, 1, stroke=5))
    c.drawRect(R(x, top, x + width, top + height), paint(ink, 1, stroke=6, cap=False))
    if label is not None and label_alpha > 0:
        s = f"{int(shaded)}/{d}" if label == "auto" else str(label)
        fraction_text(c, s, x + width + 90, y, label_size, ink, label_alpha)


# ------------------------------------------------------------------ 6. bar model
@prop("bar_model")
def bar_model(c, x, y, ang, t, bars=(), unit=60, height=90, gap=40, reveal=1.0, ink=INK, label_size=40,
              brace=None, brace_alpha=0.0, **_):
    """Anchor: top-left. `bars`: [{"label": "Ali", "parts": [[value, colour, "text"], …]}, …] drawn as tape
    diagrams at `unit` px per unit; `reveal` (0..1 per bar, i.e. 0..len(bars)) grows bars in turn; `brace`
    {"bar": 0, "text": "12"} draws a total brace above a bar."""
    for b_i, b in enumerate(bars):
        k = frac_part(reveal, b_i)
        if k <= 0:
            continue
        top = y + b_i * (height + gap)
        if b.get("label"):
            text_c(c, b["label"], x - 24, top + height / 2, label_size, ink, anchor="right")
        total = sum(p[0] for p in b["parts"])
        grown = total * unit * k
        cx_ = x
        for val, col, txt in [(p[0], p[1], p[2] if len(p) > 2 else "") for p in b["parts"]]:
            w = val * unit
            vis = max(0.0, min(w, x + grown - cx_))
            if vis > 0:
                c.drawRect(R(cx_, top, cx_ + vis, top + height), paint(col))
                c.drawRect(R(cx_, top, cx_ + vis, top + height), paint(ink, 1, stroke=5, cap=False))
                if txt and vis >= w - 0.5:
                    text_c(c, txt, cx_ + w / 2, top + height / 2, label_size, "#FFFFFF" if col not in ("#FFFFFF", YELLOW) else ink)
            cx_ += w
    if brace and brace_alpha > 0:
        b = bars[brace.get("bar", 0)]
        total = sum(p[0] for p in b["parts"]) * unit
        top = y + brace.get("bar", 0) * (height + gap) - 18
        p = skia.Path(); p.moveTo(x, top); p.quadTo(x, top - 30, x + 30, top - 30); p.lineTo(x + total / 2 - 20, top - 30)
        p.quadTo(x + total / 2, top - 30, x + total / 2, top - 55); p.quadTo(x + total / 2, top - 30, x + total / 2 + 20, top - 30)
        p.lineTo(x + total - 30, top - 30); p.quadTo(x + total, top - 30, x + total, top)
        c.drawPath(p, paint(ink, brace_alpha, stroke=5))
        text_c(c, str(brace.get("text", "")), x + total / 2, top - 90, label_size, ink, brace_alpha)


# ------------------------------------------------------------------ 7. geometric shapes
def shape_path(kind, size, sides=5, aspect=1.6):
    p = skia.Path()
    s = size / 2
    if kind == "circle":
        p.addCircle(0, 0, s)
    elif kind == "square":
        p.addRect(R(-s, -s, s, s))
    elif kind == "rectangle":
        p.addRect(R(-s * aspect, -s, s * aspect, s))
    elif kind == "triangle":
        sides = 3; kind = "polygon"
    elif kind == "oval":
        p.addOval(R(-s * aspect, -s, s * aspect, s))
    elif kind == "star":
        for i in range(10):
            r = s if i % 2 == 0 else s * 0.45
            a = -math.pi / 2 + i * math.pi / 5
            (p.moveTo if i == 0 else p.lineTo)(r * math.cos(a), r * math.sin(a))
        p.close()
    if kind == "polygon":
        for i in range(sides):
            a = -math.pi / 2 + i * 2 * math.pi / sides
            (p.moveTo if i == 0 else p.lineTo)(s * math.cos(a), s * math.sin(a))
        p.close()
    return p


@prop("shape")
def shape(c, x, y, ang, t, kind="square", size=240, sides=5, aspect=1.6, fill=YELLOW, fill_alpha=1.0, stroke=INK,
          stroke_width=7, draw=1.0, pop=1.0, label=None, label_alpha=1.0, label_size=44, vertices=False, right_angles=False,
          side_labels=(), **_):
    """Anchor: centre. `kind`: circle, square, rectangle, triangle, polygon (`sides`), oval, star. `draw` (0..1)
    traces the outline (draw-on) before `fill_alpha` fills it; `vertices` dots the corners; `right_angles` marks
    square corners; `side_labels` labels each side (e.g. ["4 cm", "4 cm", …]); `label` text under the shape."""
    k = _pop_scale(pop)
    if k <= 0:
        return
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(k, k)
    p = shape_path(kind, size, sides, aspect)
    if fill_alpha > 0:
        c.drawPath(p, paint(fill, fill_alpha))
    draw_on(c, p, draw, paint(stroke, 1, stroke=stroke_width))
    pts = []
    if kind in ("square", "rectangle", "triangle", "polygon"):
        it = skia.Path.Iter(p, False)
        while True:
            verb, ptsv = it.next()
            if verb == skia.Path.kDone_Verb:
                break
            if verb in (skia.Path.kMove_Verb, skia.Path.kLine_Verb):
                pts.append((ptsv[-1].x(), ptsv[-1].y()))
    if vertices and draw >= 1:
        for (px_, py_) in pts:
            c.drawCircle(px_, py_, 10, paint(ORANGE)); c.drawCircle(px_, py_, 10, paint(INK, 1, stroke=3))
    if right_angles and draw >= 1 and kind in ("square", "rectangle"):
        m = 26
        for i, (px_, py_) in enumerate(pts[:4]):
            sx = 1 if px_ < 0 else -1; sy = 1 if py_ < 0 else -1
            q = skia.Path(); q.moveTo(px_ + sx * m, py_); q.lineTo(px_ + sx * m, py_ + sy * m); q.lineTo(px_, py_ + sy * m)
            c.drawPath(q, paint(INK, 1, stroke=3))
    for i, sl in enumerate(side_labels or ()):
        if i < len(pts) and draw >= 1:
            a, b = pts[i], pts[(i + 1) % len(pts)]
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            d = math.hypot(mx, my) or 1
            text_c(c, sl, mx + mx / d * 50, my + my / d * 50, label_size * 0.8, INK)
    if label and label_alpha > 0:
        text_c(c, label, 0, size / 2 + (110 if side_labels else 60), label_size, INK, label_alpha)
    c.restore()


# ------------------------------------------------------------------ 8. measurement
@prop("ruler")
def ruler(c, x, y, ang, t, length_cm=15, px_per_cm=40, orientation="vertical", reveal=1.0, measure=None,
          measure_color=ORANGE, unit="cm", label_size=30, readout=None, readout_alpha=1.0, body="#F7E3A1", ink=INK, **_):
    """Anchor: the zero mark (bottom end for vertical rulers, left end for horizontal). `measure` (cm, float)
    sweeps a highlight band and pointer from 0 to the value; `readout` (text, e.g. '10 cm') appears beside it."""
    L = length_cm * px_per_cm
    c.save(); c.translate(x, y)
    if orientation == "vertical":
        c.rotate(-90)                 # draw horizontally, rotated so +x points up
    c.save(); c.scale(max(0.0, min(1.0, reveal)), 1)
    rrect(c, -14, -2, L + 14, 70, 8, paint(body))
    rrect(c, -14, -2, L + 14, 70, 8, paint(ink, 1, stroke=4))
    for mm in range(0, length_cm * 10 + 1):
        xx = mm * px_per_cm / 10
        h = 34 if mm % 10 == 0 else (22 if mm % 5 == 0 else 12)
        c.drawLine(xx, 0, xx, h, paint(ink, 1, stroke=3 if mm % 10 == 0 else 1.6))
    c.restore()
    if reveal >= 1:
        for cm in range(0, length_cm + 1):
            c.save(); c.translate(cm * px_per_cm, 52)
            if orientation == "vertical":
                c.rotate(90)
            text_c(c, str(cm), 0, 0, label_size, ink, name="Andika-Regular")
            c.restore()
    if measure is not None and measure > 0:
        mx = measure * px_per_cm
        c.drawRect(R(0, -26, mx, -10), paint(measure_color, 0.85))
        p = skia.Path(); p.moveTo(mx, -6); p.lineTo(mx - 14, -40); p.lineTo(mx + 14, -40); p.close()
        c.drawPath(p, paint(measure_color)); c.drawPath(p, paint(ink, 1, stroke=3))
        if readout:
            if orientation == "vertical":           # local +y is world right: put the readout beside the ruler
                c.save(); c.translate(mx, 110); c.rotate(90)
                text_c(c, readout, 0, 0, label_size * 1.6, measure_color, readout_alpha, anchor="left")
            else:
                c.save(); c.translate(mx, -90)
                text_c(c, readout, 0, 0, label_size * 1.6, measure_color, readout_alpha)
            c.restore()
    c.restore()


# ------------------------------------------------------------------ 9. equations
@prop("equation")
def equation(c, x, y, ang, t, tokens=("1", "+", "1", "=", "2"), reveal=None, size=96, color=INK, highlight=None,
             highlight_color=ORANGE, gap=0.35, box=False, box_color="#FFFFFF", **_):
    """Anchor: centre. `tokens` are laid out left to right; 'a/b' tokens render as stacked fractions; `reveal`
    (count, default all) pops tokens in turn; `highlight` (index or list) colours tokens; `box` draws a card."""
    widths = []
    for tok in tokens:
        if "/" in tok and all(p.strip().isdigit() for p in tok.split("/")):
            n, d = tok.split("/")
            widths.append(max(F(size).measureText(n), F(size).measureText(d)) + size * 0.3)
        else:
            widths.append(F(size).measureText(tok))
    g = size * gap
    total = sum(widths) + g * (len(tokens) - 1)
    rv = len(tokens) if reveal is None else reveal
    hl = set(highlight if isinstance(highlight, (list, tuple)) else ([] if highlight is None else [int(highlight)]))
    if box and rv > 0:
        rrect(c, x - total / 2 - size * 0.5, y - size * 1.25, x + total / 2 + size * 0.5, y + size * 1.25, 30, paint(box_color, 0.95))
        rrect(c, x - total / 2 - size * 0.5, y - size * 1.25, x + total / 2 + size * 0.5, y + size * 1.25, 30, paint(color, 1, stroke=5))
    cx_ = x - total / 2
    for i, (tok, w) in enumerate(zip(tokens, widths)):
        k = frac_part(rv, i)
        if k > 0:
            s = _pop_scale(k)
            c.save(); c.translate(cx_ + w / 2, y); c.scale(s, s)
            fraction_text(c, tok, 0, 0, size, highlight_color if i in hl else color)
            c.restore()
        cx_ += w + g


# ------------------------------------------------------------------ 10. science diagrams
@prop("plant_growth")
def plant_growth(c, x, y, ang, t, growth=0.0, flower=0.0, height=420, soil_width=520, soil_depth=200, section=True,
                 seed_color="#8B5A2B", stem="#4E9A3A", leaf="#6CBF4B", root="#C9A26B", petal="#E85D9A", centre=YELLOW,
                 soil="#8A5A3B", soil_dark="#6E4529", sway=1.0, **_):
    """Anchor: soil surface centre. Life-cycle growth driven by one float:
    growth 0 = seed in soil; 0-0.25 roots grow; 0.2-0.45 shoot breaks the surface; 0.45-1 stem rises and leaf pairs
    open; `flower` (0..1) opens a flower at the tip. `section` draws a cut-away soil block so roots are visible."""
    if section:
        rrect(c, x - soil_width / 2, y, x + soil_width / 2, y + soil_depth, 18, paint(soil))
        for i in range(14):
            px_ = x - soil_width / 2 + 30 + (i * 137) % (soil_width - 60)
            py_ = y + 30 + (i * 71) % (soil_depth - 50)
            c.drawCircle(px_, py_, 5 + i % 3, paint(soil_dark, 0.8))
        c.drawRect(R(x - soil_width / 2, y - 6, x + soil_width / 2, y + 10), paint("#5C3B22"))
    sy = y + 70                                    # seed depth
    sw = math.sin(t * 1.3) * 3 * sway * min(1, growth * 2)
    # roots
    rg = max(0.0, min(1.0, growth / 0.25))
    if rg > 0:
        for k, (dx, dy) in enumerate(((0, 1), (-0.6, 0.8), (0.6, 0.8), (-0.3, 0.95), (0.35, 0.9))):
            ln = 110 * rg * (1 - 0.18 * k)
            p = skia.Path(); p.moveTo(x, sy + 8)
            p.quadTo(x + dx * ln * 0.3 + 10 * math.sin(k), sy + 8 + dy * ln * 0.5, x + dx * ln, sy + 8 + dy * ln)
            c.drawPath(p, paint(root, 1, stroke=6 - k * 0.6))
    # seed
    oval(c, x, sy, 26, 17, paint(seed_color))
    oval(c, x - 6, sy - 5, 8, 4, paint("#FFFFFF", 0.3))
    # shoot / stem
    sg = max(0.0, min(1.0, (growth - 0.2) / 0.8))
    if sg > 0:
        top = sy - (70 + height) * sg
        p = skia.Path(); p.moveTo(x, sy - 10); p.quadTo(x - 18, (sy + top) / 2, x + sw, top)
        c.drawPath(p, paint(stem, 1, stroke=10))
        stem_h = sy - top
        # leaf pairs along the stem (only above the soil)
        pairs = int(1 + 4 * max(0.0, (growth - 0.45) / 0.55))
        for i in range(pairs):
            u = (i + 1) / (pairs + 1)
            ly = sy - stem_h * u
            if ly > y - 10:
                continue
            open_k = max(0.0, min(1.0, (growth - 0.45 - i * 0.1) / 0.15)) if growth >= 0.45 else max(0.0, min(1.0, (growth - 0.3) / 0.15)) * 0.6
            ls = (34 + 26 * (1 - u)) * max(0.25, open_k) * min(1.0, sg * 2)
            for s in (-1, 1):
                c.save(); c.translate(x + sw * (1 - u) * 0.0 + (-18 * 4 * u * (1 - u)), ly); c.rotate(s * (70 - 30 * open_k))
                lp = skia.Path(); lp.moveTo(0, 0); lp.quadTo(s * ls * 0.5, -ls * 0.55, s * ls * 1.6, 0); lp.quadTo(s * ls * 0.5, ls * 0.45, 0, 0)
                c.drawPath(lp, paint(leaf)); c.drawPath(lp, paint("#2F6B26", 1, stroke=3))
                c.restore()
        if flower > 0:
            fk = _pop_scale(flower)
            c.save(); c.translate(x + sw, top); c.scale(fk, fk)
            for i in range(6):
                a = i * math.pi / 3 + t * 0.1
                oval(c, 30 * math.cos(a), 30 * math.sin(a), 24, 24, paint(petal))
            c.drawCircle(0, 0, 22, paint(centre)); c.drawCircle(0, 0, 22, paint("#B8862B", 1, stroke=3))
            c.restore()


@prop("sun")
def sun(c, x, y, ang, t, radius=80, pop=1.0, glow=1.0, rays=12, color=YELLOW, ink="#E0A100", **_):
    """Anchor: centre. Rotating rays; `glow` (0..1) brightness pulse."""
    k = _pop_scale(pop)
    if k <= 0:
        return
    c.save(); c.translate(x, y); c.scale(k, k)
    c.drawCircle(0, 0, radius * 1.8, paint(color, 0.25 * glow, blur=30))
    for i in range(rays):
        a = t * 0.4 + i * 2 * math.pi / rays
        c.drawLine(math.cos(a) * radius * 1.2, math.sin(a) * radius * 1.2, math.cos(a) * radius * 1.6, math.sin(a) * radius * 1.6, paint(ink, 1, stroke=9))
    c.drawCircle(0, 0, radius, paint(color)); c.drawCircle(0, 0, radius, paint(ink, 1, stroke=5))
    c.restore()


@prop("droplets")
def droplets(c, x, y, ang, t, width=200, height=200, amount=1.0, color="#5BB4E5", count=10, speed=1.2, **_):
    """Anchor: top-left of the falling region. `amount` (0..1) fades the rain/watering in; seeded, deterministic."""
    if amount <= 0:
        return
    for i in range(count):
        ph = (t * speed + i * 0.6180339) % 1.0
        px_ = x + ((i * 97) % 100) / 100 * width
        py_ = y + ph * height
        a = amount * min(1.0, (1 - ph) * 4)
        p = skia.Path(); p.moveTo(px_, py_ - 16); p.quadTo(px_ + 9, py_, px_, py_ + 6); p.quadTo(px_ - 9, py_, px_, py_ - 16)
        c.drawPath(p, paint(color, a))


@prop("arrow")
def arrow(c, x, y, ang, t, dx=200, dy=0, bend=0.0, draw=1.0, color=INK, width=8, label=None, label_size=40,
          label_color=None, label_alpha=1.0, label_offset=(0, -40), head=28, **_):
    """Anchor: tail. Arrow to (x+dx, y+dy); `bend` (px) curves it; `draw` (0..1) draws it on, the head appears at
    the end; optional `label` at the midpoint."""
    ex, ey = x + dx, y + dy
    mx, my = (x + ex) / 2, (y + ey) / 2
    L = math.hypot(dx, dy) or 1
    cxp, cyp = mx - dy / L * bend, my + dx / L * bend
    p = skia.Path(); p.moveTo(x, y); p.quadTo(cxp, cyp, ex, ey)
    draw_on(c, p, draw, paint(color, 1, stroke=width))
    if draw >= 0.98:
        arrow_head(c, (ex, ey), math.atan2(ey - cyp, ex - cxp), head, color)
    if label and draw >= 1 and label_alpha > 0:
        text_c(c, label, cxp * 0.5 + mx * 0.5 + label_offset[0], cyp * 0.5 + my * 0.5 + label_offset[1], label_size, label_color or color, label_alpha)


# ------------------------------------------------------------------ 11. labels and annotations
@prop("callout")
def callout(c, x, y, ang, t, text="label", dx=160, dy=-120, reveal=1.0, size=44, color=INK, fill="#FFFFFF",
            accent=BLUE, line=True, **_):
    """Anchor: the point being annotated. A leader line draws from the point to (x+dx, y+dy) (reveal 0..0.5),
    then the label card pops in (0.5..1)."""
    k1 = max(0.0, min(1.0, reveal * 2)); k2 = max(0.0, min(1.0, reveal * 2 - 1))
    if line and k1 > 0:
        c.drawCircle(x, y, 9, paint(accent))
        p = skia.Path(); p.moveTo(x, y); p.lineTo(x + dx, y + dy)
        draw_on(c, p, k1, paint(accent, 1, stroke=5))
    if k2 > 0:
        s = _pop_scale(k2)
        w = F(size).measureText(text) + size * 0.9
        h = size * 1.6
        c.save(); c.translate(x + dx, y + dy); c.scale(s, s)
        rrect(c, -w / 2, -h / 2, w / 2, h / 2, h / 2, paint(fill))
        rrect(c, -w / 2, -h / 2, w / 2, h / 2, h / 2, paint(accent, 1, stroke=5))
        text_c(c, text, 0, 0, size, color)
        c.restore()


@prop("highlight_ring")
def highlight_ring(c, x, y, ang, t, radius=90, amount=1.0, color=ORANGE, pulse=1.0, width=8, **_):
    """Anchor: centre. A pulsing attention ring; `amount` (0..1) fades it in/out."""
    if amount <= 0:
        return
    r = radius * (1 + 0.06 * pulse * math.sin(t * 6))
    c.drawCircle(x, y, r, paint(color, amount, stroke=width))
    c.drawCircle(x, y, r + 14, paint(color, 0.35 * amount, stroke=width / 2))


COMPONENTS = ["number_line", "dot_array", "counting_group", "multiplication_array", "fraction_circle", "fraction_bar",
              "bar_model", "shape", "ruler", "equation", "plant_growth", "sun", "droplets", "arrow", "callout",
              "highlight_ring"]
