"""
SVG asset engine: sanitised SVG -> display list -> skia drawing, with anchors, transform controls and
part-level ("puppet") transforms that never modify the source artwork.

Supported:
- Geometry: viewBox + preserveAspectRatio (meet/slice/none, all 9 alignments); nested groups.
- Transforms: matrix, translate, scale, rotate(a [cx cy]), skewX, skewY.
- Paths: full path grammar (M L H V C S Q T A Z, absolute and relative, compact numbers and arc flags).
- Basic shapes: rect (rx/ry), circle, ellipse, line, polyline, polygon.
- `use` (local #id, cycle-safe); `defs`.
- Paint: fill / stroke colours (hex 3/4/6/8, rgb(), rgba(), hsl(), a subset of CSS colour names (see NAMED; others warn and draw black),
  currentColor), fill-rule, stroke width / linecap / linejoin / miterlimit / dasharray / dashoffset.
- Opacity: opacity (group layers), fill-opacity, stroke-opacity; display / visibility.
- Gradients: linear and radial (objectBoundingBox / userSpaceOnUse, gradientTransform, spreadMethod, focal point,
  href stop inheritance, stop-opacity).
- Clipping: clip-path with clipPathUnits user / objectBoundingBox, clip-rule, transforms on the clip.
- Styling: presentation attributes, the `style` attribute and inheritance.

Unsupported (removed by the sanitiser and listed in the asset report): text, image, mask, filter, pattern, marker,
symbol, CSS <style> sheets, SMIL animation, nested-<svg> viewports (treated as groups without their own viewport).
"""
import hashlib
import math
import re
from ..gfx.backend import skia
from .sanitize import sanitize, _local

# ------------------------------------------------------------------ colours
NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff", "yellow": "#ffff00",
    "orange": "#ffa500", "purple": "#800080", "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0", "maroon": "#800000",
    "olive": "#808000", "lime": "#00ff00", "aqua": "#00ffff", "cyan": "#00ffff", "teal": "#008080", "navy": "#000080",
    "fuchsia": "#ff00ff", "magenta": "#ff00ff", "pink": "#ffc0cb", "brown": "#a52a2a", "gold": "#ffd700", "beige": "#f5f5dc",
    "tan": "#d2b48c", "coral": "#ff7f50", "salmon": "#fa8072", "khaki": "#f0e68c", "ivory": "#fffff0", "indigo": "#4b0082",
    "violet": "#ee82ee", "crimson": "#dc143c", "tomato": "#ff6347", "skyblue": "#87ceeb", "steelblue": "#4682b4",
    "darkgreen": "#006400", "forestgreen": "#228b22", "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3",
    "darkgray": "#a9a9a9", "darkgrey": "#a9a9a9", "dimgray": "#696969", "whitesmoke": "#f5f5f5", "chocolate": "#d2691e",
    "sienna": "#a0522d", "peru": "#cd853f", "wheat": "#f5deb3", "lavender": "#e6e6fa", "turquoise": "#40e0d0",
    "lightblue": "#add8e6", "lightgreen": "#90ee90", "darkblue": "#00008b", "darkred": "#8b0000", "orchid": "#da70d6",
    "plum": "#dda0dd", "seagreen": "#2e8b57", "slategray": "#708090", "royalblue": "#4169e1", "hotpink": "#ff69b4",
}


def parse_color(v, current="#000000"):
    """-> (r, g, b, a) floats 0..1, or None for 'none'. Unknown colours raise ValueError."""
    v = v.strip()
    lv = v.lower()
    if lv in ("none", "transparent"):
        return None
    if lv == "currentcolor":
        return parse_color(current)
    if lv in NAMED:
        v = NAMED[lv]
    if v.startswith("#"):
        h = v[1:]
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h)
        if len(h) not in (6, 8) or not re.fullmatch(r"[0-9a-fA-F]+", h):
            raise ValueError(f"bad colour {v!r}")
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
        return (r, g, b, int(h[6:8], 16) / 255 if len(h) == 8 else 1.0)
    m = re.fullmatch(r"(rgba?|hsla?)\(\s*([^)]*)\)", lv)
    if m:
        parts = [p for p in re.split(r"[\s,/]+", m[2]) if p]
        def num(p, scale):
            return float(p[:-1]) / 100 if p.endswith("%") else float(p) / scale
        a = num(parts[3], 1) if len(parts) > 3 else 1.0
        if m[1].startswith("rgb"):
            return (num(parts[0], 255), num(parts[1], 255), num(parts[2], 255), a)
        hh, s, l = float(parts[0].rstrip("deg")) % 360 / 360, num(parts[1], 100), num(parts[2], 100)
        import colorsys
        r, g, b = colorsys.hls_to_rgb(hh, l, s)
        return (r, g, b, a)
    raise ValueError(f"unsupported colour {v!r}")


def _skc(rgba, alpha=1.0):
    r, g, b, a = rgba
    return skia.Color4f(r, g, b, max(0.0, min(1.0, a * alpha))).toColor()


# ------------------------------------------------------------------ numbers / lengths / transforms
_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def nums(s):
    return [float(x) for x in _NUM.findall(s or "")]


def length(v, ref=100.0, default=0.0):
    if v is None or str(v).strip() == "":
        return default
    v = str(v).strip()
    if v.endswith("%"):
        return float(v[:-1]) / 100 * ref
    m = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(px|pt|mm|cm|in)?", v)
    if not m:
        raise ValueError(f"unsupported length {v!r}")
    return float(m[1]) * {"px": 1, None: 1, "pt": 4 / 3, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96}[m[2]]


def M(a=1, b=0, c=0, d=1, e=0, f=0):
    m = skia.Matrix()
    m.setAll(a, c, e, b, d, f, 0, 0, 1)
    return m


def mul(a, b):
    return skia.Matrix.Concat(a, b)


def parse_transform(s):
    m = skia.Matrix()
    for name, args in re.findall(r"(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)", s or ""):
        a = nums(args)
        if name == "matrix" and len(a) == 6:
            t = M(*a)
        elif name == "translate":
            t = M(1, 0, 0, 1, a[0], a[1] if len(a) > 1 else 0)
        elif name == "scale":
            t = M(a[0], 0, 0, a[1] if len(a) > 1 else a[0], 0, 0)
        elif name == "rotate":
            r = math.radians(a[0]); co, si = math.cos(r), math.sin(r)
            t = M(co, si, -si, co, 0, 0)
            if len(a) == 3:
                t = mul(mul(M(1, 0, 0, 1, a[1], a[2]), t), M(1, 0, 0, 1, -a[1], -a[2]))
        elif name == "skewX":
            t = M(1, 0, math.tan(math.radians(a[0])), 1, 0, 0)
        elif name == "skewY":
            t = M(1, math.tan(math.radians(a[0])), 0, 1, 0, 0)
        else:
            continue
        m = mul(m, t)
    return m


def viewbox_matrix(vb, w, h, par="xMidYMid meet"):
    """Matrix mapping viewBox (x, y, vw, vh) into a w x h viewport (SVG preserveAspectRatio rules)."""
    x, y, vw, vh = vb
    parts = (par or "xMidYMid meet").split()
    align = parts[0]
    mode = parts[1] if len(parts) > 1 else "meet"
    sx, sy = w / vw, h / vh
    if align == "none":
        return M(sx, 0, 0, sy, -x * sx, -y * sy)
    s = min(sx, sy) if mode == "meet" else max(sx, sy)
    ax = {"xMin": 0.0, "xMid": 0.5, "xMax": 1.0}[align[:4]]
    ay = {"YMin": 0.0, "YMid": 0.5, "YMax": 1.0}[align[4:]]
    tx = -x * s + (w - vw * s) * ax
    ty = -y * s + (h - vh * s) * ay
    return M(s, 0, 0, s, tx, ty)


# ------------------------------------------------------------------ path data
_CMD = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]")


def parse_path(d):
    """SVG path data -> skia.Path (all commands, absolute + relative, arcs via skia's SVG-semantics arcTo)."""
    p = skia.Path()
    toks = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d or "")
    i, cmd = 0, None
    cx = cy = sx = sy = 0.0
    lc = None           # last control point (for S/T reflection)
    lcmd = ""

    def take(n):
        nonlocal i
        vals = [float(t) for t in toks[i:i + n]]
        if len(vals) < n or any(_CMD.fullmatch(t) for t in toks[i:i + n]):
            raise ValueError("truncated path data")
        i += n
        return vals

    def flag():
        # arc flags may be written without separators ("a1 1 0 01 10 10") -> split single digits
        nonlocal i
        t = toks[i]
        if t[0] in "01" and len(t) > 1:
            toks[i] = t[1:]
            return int(t[0])
        i += 1
        return int(float(t))

    while i < len(toks):
        if _CMD.fullmatch(toks[i]):
            cmd = toks[i]; i += 1
            if cmd in "Zz":
                p.close(); cx, cy = sx, sy; lc = None; lcmd = "Z"
                continue
        elif cmd is None:
            raise ValueError("path data must start with a command")
        rel = cmd.islower()
        C_ = cmd.upper()
        ox, oy = (cx, cy) if rel else (0.0, 0.0)
        if C_ == "M":
            x, y = take(2); cx, cy = ox + x, oy + y; sx, sy = cx, cy
            p.moveTo(cx, cy); cmd = "l" if rel else "L"; lc = None
        elif C_ == "L":
            x, y = take(2); cx, cy = ox + x, oy + y; p.lineTo(cx, cy); lc = None
        elif C_ == "H":
            (x,) = take(1); cx = ox + x; p.lineTo(cx, cy); lc = None
        elif C_ == "V":
            (y,) = take(1); cy = oy + y; p.lineTo(cx, cy); lc = None
        elif C_ == "C":
            x1, y1, x2, y2, x, y = take(6)
            p.cubicTo(ox + x1, oy + y1, ox + x2, oy + y2, ox + x, oy + y)
            lc = (ox + x2, oy + y2); cx, cy = ox + x, oy + y
        elif C_ == "S":
            x2, y2, x, y = take(4)
            x1, y1 = (2 * cx - lc[0], 2 * cy - lc[1]) if lc and lcmd in "CS" else (cx, cy)
            p.cubicTo(x1, y1, ox + x2, oy + y2, ox + x, oy + y)
            lc = (ox + x2, oy + y2); cx, cy = ox + x, oy + y
        elif C_ == "Q":
            x1, y1, x, y = take(4)
            p.quadTo(ox + x1, oy + y1, ox + x, oy + y)
            lc = (ox + x1, oy + y1); cx, cy = ox + x, oy + y
        elif C_ == "T":
            x, y = take(2)
            x1, y1 = (2 * cx - lc[0], 2 * cy - lc[1]) if lc and lcmd in "QT" else (cx, cy)
            p.quadTo(x1, y1, ox + x, oy + y)
            lc = (x1, y1); cx, cy = ox + x, oy + y
        elif C_ == "A":
            rx, ry, rotn = take(3)
            large, sweep = flag(), flag()
            x, y = take(2)
            ex, ey = ox + x, oy + y
            if rx == 0 or ry == 0:
                p.lineTo(ex, ey)
            else:
                p.arcTo(abs(rx), abs(ry), rotn,
                        skia.Path.ArcSize.kLarge_ArcSize if large else skia.Path.ArcSize.kSmall_ArcSize,
                        skia.PathDirection.kCW if sweep else skia.PathDirection.kCCW, ex, ey)
            cx, cy = ex, ey; lc = None
        lcmd = C_
    return p


# ------------------------------------------------------------------ style
INHERITED = {"fill": "black", "fill-opacity": "1", "fill-rule": "nonzero", "stroke": "none", "stroke-width": "1",
             "stroke-opacity": "1", "stroke-linecap": "butt", "stroke-linejoin": "miter", "stroke-miterlimit": "4",
             "stroke-dasharray": "none", "stroke-dashoffset": "0", "visibility": "visible", "color": "black",
             "clip-rule": "nonzero"}
NON_INHERITED = ("opacity", "clip-path", "display", "stop-color", "stop-opacity", "transform")


def element_style(el):
    st = {}
    for k in list(INHERITED) + list(NON_INHERITED):
        if k in el.attrib:
            st[k] = el.attrib[k].strip()
    for decl in (el.get("style") or "").split(";"):
        if ":" in decl:
            k, v = (s.strip() for s in decl.split(":", 1))
            st[k] = v
    return st


# ------------------------------------------------------------------ asset
class SvgAsset:
    """A sanitised, parsed SVG ready to draw. Shapes are indexed in document order (`shapes[i]`)."""

    def __init__(self, data, name="asset", source="<memory>", rig=None):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.name, self.source = name, source
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.root, self.report = sanitize(data, source)
        self.report["warnings"] = []
        self.ids = {}
        for el in self.root.iter():
            if el.get("id"):
                self.ids[el.get("id")] = el
        r = self.root
        vb = nums(r.get("viewBox"))
        absl = lambda v: None if (v is None or v.strip().endswith("%") or not v.strip()) else length(v)
        w, h = absl(r.get("width")), absl(r.get("height"))
        if len(vb) == 4 and vb[2] > 0 and vb[3] > 0:
            self.view = tuple(vb)
        else:
            self.view = (0.0, 0.0, w or 300.0, h or 150.0)
        self.size = (w or self.view[2], h or self.view[3])
        self.par = r.get("preserveAspectRatio", "xMidYMid meet")
        self.shapes = []           # flat list of shape nodes in document order
        self.tree = self._build(r, INHERITED.copy(), skia.Matrix(), depth=0, use_stack=())
        self.rig = rig or {}
        self._part_of = {}
        for pname, part in self.rig.get("parts", {}).items():
            for idx in self.select(part):
                self._part_of.setdefault(idx, []).append(pname)
        self.anchors = self._auto_anchors()
        self.anchor_part = {}
        for k, v in self.rig.get("anchors", {}).items():
            if isinstance(v, dict):                  # {"at": [x, y], "part": "arm_r"} follows the part's motion
                self.anchors[k] = tuple(v["at"]); self.anchor_part[k] = v["part"]
            else:
                self.anchors[k] = tuple(v)

    @classmethod
    def load(cls, path, name=None, rig=None):
        with open(path, "rb") as f:
            data = f.read()
        return cls(data, name=name or path.rsplit("/", 1)[-1].rsplit(".", 1)[0], source=path, rig=rig)

    # ---------------------------------------------------------------- build display list
    def _warn(self, msg):
        if msg not in self.report["warnings"]:
            self.report["warnings"].append(msg)

    def _build(self, el, inh, acc, depth, use_stack):
        tag = _local(el.tag)
        st = element_style(el)
        if st.get("display") == "none" or tag in ("defs", "clipPath", "linearGradient", "radialGradient", "stop",
                                                    "title", "desc"):
            return None
        cur = dict(inh)
        cur.update({k: v for k, v in st.items() if k in INHERITED and v != "inherit"})
        local = parse_transform(el.get("transform"))
        node = {"tag": tag, "id": el.get("id"), "local": local, "acc": mul(acc, local), "style": cur,
                "opacity": float(st.get("opacity", "1") or 1), "clip": None, "children": []}
        cp = st.get("clip-path")
        if cp and cp.startswith("url("):
            cid = cp[cp.index("#") + 1:].rstrip(")'\" ")
            if cid in self.ids:
                node["clip"] = self.ids[cid]
            else:
                self._warn(f"clip-path #{cid} not found (ignored)")
        if tag in ("svg", "g") or (tag == "svg" and depth > 0):
            if tag == "svg" and depth > 0:
                self._warn("nested <svg> viewport treated as a group (no own viewBox/clip)")
            for ch in el:
                n = self._build(ch, cur, node["acc"], depth + 1, use_stack)
                if n:
                    node["children"].append(n)
            return node
        if tag == "use":
            ref = (el.get("href") or "")[1:]
            if not ref or ref not in self.ids or ref in use_stack or len(use_stack) > 16:
                self._warn(f"<use href=#{ref}> unresolved or cyclic (skipped)")
                return None
            tx, ty = length(el.get("x"), self.view[2]), length(el.get("y"), self.view[3])
            node["local"] = mul(local, M(1, 0, 0, 1, tx, ty))
            node["acc"] = mul(acc, node["local"])
            node["tag"] = "g"
            n = self._build(self.ids[ref], cur, node["acc"], depth + 1, use_stack + (ref,))
            if n:
                node["children"].append(n)
            return node
        path = self._shape_path(el, tag)
        if path is None:
            return None
        node["path"] = path
        node["index"] = len(self.shapes)
        self.shapes.append(node)
        return node

    def _shape_path(self, el, tag):
        vw, vh = self.view[2], self.view[3]
        diag = math.hypot(vw, vh) / math.sqrt(2)
        L = lambda k, ref, d=0.0: length(el.get(k), ref, d)
        p = skia.Path()
        if tag == "path":
            try:
                p = parse_path(el.get("d", ""))
            except ValueError as e:
                self._warn(f"path parse error ({e}); partial path kept")
        elif tag == "rect":
            x, y, w, h = L("x", vw), L("y", vh), L("width", vw), L("height", vh)
            if w <= 0 or h <= 0:
                return None
            rx, ry = el.get("rx"), el.get("ry")
            rx = L("rx", vw) if rx is not None else None
            ry = L("ry", vh) if ry is not None else None
            rx = rx if rx is not None else (ry or 0.0)
            ry = ry if ry is not None else rx
            rx, ry = min(rx, w / 2), min(ry, h / 2)
            if rx > 0 and ry > 0:
                p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), rx, ry))
            else:
                p.addRect(skia.Rect.MakeXYWH(x, y, w, h))
        elif tag == "circle":
            r = L("r", diag)
            if r <= 0:
                return None
            p.addCircle(L("cx", vw), L("cy", vh), r)
        elif tag == "ellipse":
            rx, ry = L("rx", vw), L("ry", vh)
            if rx <= 0 or ry <= 0:
                return None
            cx, cy = L("cx", vw), L("cy", vh)
            p.addOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry))
        elif tag == "line":
            p.moveTo(L("x1", vw), L("y1", vh)); p.lineTo(L("x2", vw), L("y2", vh))
        elif tag in ("polyline", "polygon"):
            a = nums(el.get("points"))
            if len(a) < 4:
                return None
            p.moveTo(a[0], a[1])
            for k in range(2, len(a) - 1, 2):
                p.lineTo(a[k], a[k + 1])
            if tag == "polygon":
                p.close()
        else:
            return None
        return p

    # ---------------------------------------------------------------- selection / anchors
    def select(self, spec):
        """Part selector -> shape indices. spec: {"indices": [...]} and/or {"ids": [...]} (ids may name groups)."""
        out = list(spec.get("indices", []))
        for gid in spec.get("ids", []):
            el = self.ids.get(gid)
            if el is None:
                raise KeyError(f"{self.name}: part id '{gid}' not in SVG")
            for n in self.shapes:
                if n["id"] == gid:
                    out.append(n["index"])
            out += [n["index"] for n in self._descendant_shapes(gid)]
        for i in out:
            if not 0 <= i < len(self.shapes):
                raise IndexError(f"{self.name}: shape index {i} out of range (0..{len(self.shapes) - 1})")
        return sorted(set(out))

    def _descendant_shapes(self, gid):
        res = []

        def walk(n, inside):
            inside = inside or n["id"] == gid
            if "path" in n and inside:
                res.append(n)
            for c in n["children"]:
                walk(c, inside)
        if self.tree:
            walk(self.tree, False)
        return res

    def _auto_anchors(self):
        x, y, w, h = self.view
        pts = {"center": (x + w / 2, y + h / 2)}
        for vy, ny in ((y, "top"), (y + h / 2, ""), (y + h, "bottom")):
            for vx, nx in ((x, "left"), (x + w / 2, ""), (x + w, "right")):
                key = "_".join(s for s in (ny, nx) if s) or "center"
                pts.setdefault(key, (vx, vy))
        pts["bottom_center"] = pts["bottom"]
        pts["top_center"] = pts["top"]
        return pts

    def placement(self, x, y, scale=1.0, rotation=0.0, anchor="center", flip_x=False, flip_y=False, height=None, width=None):
        """Matrix from asset (viewBox) coords to world coords with `anchor` placed at (x, y)."""
        if height:
            scale = height / self.view[3]
        elif width:
            scale = width / self.view[2]
        ax, ay = self.anchors[anchor] if isinstance(anchor, str) else anchor
        m = M(1, 0, 0, 1, x, y)
        m = mul(m, parse_transform(f"rotate({rotation})"))
        m = mul(m, M(scale * (-1 if flip_x else 1), 0, 0, scale * (-1 if flip_y else 1), 0, 0))
        return mul(m, M(1, 0, 0, 1, -ax, -ay))

    def anchor_world(self, name, motions=None, parts=None, t=0.0, **place):
        """World position of a named anchor; part-bound anchors include the part's current motion."""
        m = self.placement(**place)
        pn = self.anchor_part.get(name)
        if pn:
            pt = self.part_transforms(motions, parts, t)
            if pn in pt:
                m = mul(m, self._part_matrix(pn, pt[pn]))
        return tuple(m.mapXY(*self.anchors[name]))

    def part_transforms(self, motions, parts, t):
        from .puppet import evaluate_motions
        pt = dict(evaluate_motions(self, motions or {}, t))
        for k, v in (parts or {}).items():
            base = pt.setdefault(k, {})
            for kk, vv in v.items():
                if kk == "rotate":
                    base[kk] = base.get(kk, 0.0) + vv
                elif kk == "translate":
                    a = base.get(kk, (0.0, 0.0)); base[kk] = (a[0] + vv[0], a[1] + vv[1])
                elif kk == "scale":
                    a = base.get(kk, (1.0, 1.0)); sc = vv if isinstance(vv, (list, tuple)) else (vv, vv)
                    base[kk] = (a[0] * sc[0], a[1] * sc[1])
                else:
                    base[kk] = vv
        return pt

    # ---------------------------------------------------------------- paint
    def _gradient(self, el, bbox, alpha, chain=()):
        tag = _local(el.tag)
        # attribute + stop inheritance through href
        attrs, stops, cur = {}, None, el
        seen = set()
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            for k, v in cur.attrib.items():
                attrs.setdefault(_local(k), v)
            st = [s for s in cur if _local(s.tag) == "stop"]
            if stops is None and st:
                stops = st
            ref = (cur.get("href") or "")[1:]
            cur = self.ids.get(ref) if ref else None
        stops = stops or []
        if not stops:
            return None, None
        cols, pos = [], []
        last = 0.0
        for s in stops:
            sst = element_style(s)
            o = s.get("offset", "0").strip()
            o = float(o[:-1]) / 100 if o.endswith("%") else float(o)
            o = max(last, min(1.0, o)); last = o
            c = parse_color(sst.get("stop-color", "black")) or (0, 0, 0, 0)
            cols.append(_skc(c, float(sst.get("stop-opacity", "1")) * alpha)); pos.append(o)
        if len(cols) == 1:
            return None, cols[0]
        obb = attrs.get("gradientUnits", "objectBoundingBox") != "userSpaceOnUse"
        mode = {"pad": skia.TileMode.kClamp, "reflect": skia.TileMode.kMirror, "repeat": skia.TileMode.kRepeat}[attrs.get("spreadMethod", "pad")]
        lm = parse_transform(attrs.get("gradientTransform"))
        if obb:
            if bbox.width() <= 0 or bbox.height() <= 0:
                return None, None
            lm = mul(M(bbox.width(), 0, 0, bbox.height(), bbox.left(), bbox.top()), lm)
            ref_w = ref_h = 1.0
        else:
            ref_w, ref_h = self.view[2], self.view[3]

        def g(k, ref, default):
            v = str(attrs.get(k, default)).strip()
            if obb:
                return float(v[:-1]) / 100 if v.endswith("%") else float(v)
            return length(v, ref)

        if tag == "linearGradient":
            x1, y1 = g("x1", ref_w, "0%"), g("y1", ref_h, "0%")
            x2, y2 = g("x2", ref_w, "100%"), g("y2", ref_h, "0%")
            sh = skia.GradientShader.MakeLinear([skia.Point(x1, y1), skia.Point(x2, y2)], cols, pos, mode, 0, lm)
        else:
            cx, cy = g("cx", ref_w, "50%"), g("cy", ref_h, "50%")
            r = g("r", (ref_w + ref_h) / 2 if not obb else 1.0, "50%")
            fx = g("fx", ref_w, attrs.get("cx", "50%")) if "fx" in attrs else cx
            fy = g("fy", ref_h, attrs.get("cy", "50%")) if "fy" in attrs else cy
            if (fx, fy) == (cx, cy):
                sh = skia.GradientShader.MakeRadial(skia.Point(cx, cy), r, cols, pos, mode, 0, lm)
            else:
                sh = skia.GradientShader.MakeTwoPointConical(skia.Point(fx, fy), 0, skia.Point(cx, cy), r, cols, pos, mode, 0, lm)
        return sh, None

    def _paint_for(self, value, opacity, bbox, current):
        if value is None or value.strip() == "none":
            return None
        v = value.strip()
        p = skia.Paint(AntiAlias=True)
        if v.startswith("url("):
            gid = v[v.index("#") + 1:v.index(")")].strip("'\" ")
            fallback = v[v.index(")") + 1:].strip()
            el = self.ids.get(gid)
            if el is not None and _local(el.tag) in ("linearGradient", "radialGradient"):
                sh, solid = self._gradient(el, bbox, opacity)
                if sh is not None:
                    p.setShader(sh); return p
                if solid is not None:
                    p.setColor(solid); return p
                return None
            self._warn(f"paint server #{gid} missing/unsupported")
            if not fallback:
                return None
            v = fallback
        try:
            c = parse_color(v, current)
        except ValueError as e:
            self._warn(str(e) + " (drawn black)")
            c = (0, 0, 0, 1)
        if c is None:
            return None
        p.setColor(_skc(c, opacity))
        return p

    def _clip_path(self, cel, target_bbox):
        out = skia.Path()
        obb = cel.get("clipPathUnits") == "objectBoundingBox"
        base = parse_transform(cel.get("transform"))
        if obb:
            base = mul(M(target_bbox.width(), 0, 0, target_bbox.height(), target_bbox.left(), target_bbox.top()), base)
        for ch in cel.iter():
            t = _local(ch.tag)
            if t in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line"):
                p = self._shape_path(ch, t)
                if p is None:
                    continue
                st = element_style(ch)
                if (st.get("clip-rule") or cel.get("clip-rule")) == "evenodd":
                    p.setFillType(skia.PathFillType.kEvenOdd)
                p.transform(mul(base, parse_transform(ch.get("transform"))))
                out = p if out.isEmpty() else (skia.Op(out, p, skia.PathOp.kUnion_PathOp) or out)
        return out

    # ---------------------------------------------------------------- draw
    def draw(self, c, x=0.0, y=0.0, scale=1.0, rotation=0.0, anchor="center", flip_x=False, flip_y=False,
             opacity=1.0, height=None, width=None, parts=None, hide=(), t=0.0, motions=None, colors=None,
             mouth_shape=None):
        """Draw the asset with `anchor` at world (x, y).
        mouth_shape: viseme params (spae.rig.mouth.shape_at). If the rig has a "mouth" block and the shape is
                 speaking, the artwork's mouth element is replaced IN PLACE (same z-order) by a viseme mouth;
                 at rest the original artwork is drawn untouched.
        parts:   {part_name: {"rotate": deg, "translate": [dx, dy], "scale": s | [sx, sy], "opacity": a}} (asset units,
                 about the part's pivot from the rig)
        motions: {motion_name: intensity} -> procedural part transforms defined in the rig (see puppet.py)
        colors:  {"#old": "#new"} recolouring map (e.g. palette swaps) without touching the file
        """
        if self.tree is None or opacity <= 0:
            return
        pt = self.part_transforms(motions, parts, t)
        self._pm = {k: self._part_matrix(k, v) for k, v in pt.items()}
        self._palpha = {k: v.get("opacity", 1.0) for k, v in pt.items()}
        self._hidden = set()
        for h in hide:
            self._hidden.update(self.select(self.rig["parts"][h]) if h in self.rig.get("parts", {}) else [])
        self._recolor = {k.lower(): v for k, v in (colors or {}).items()}
        self._viseme = None
        mb = self.rig.get("mouth")
        if mb and mouth_shape is not None:
            from ..rig.mouth import is_speaking
            if is_speaking(mouth_shape):
                idx = self.select(self.rig["parts"][mb["part"]])
                self._hidden.update(idx[1:])
                self._viseme = (idx[0], mb, mouth_shape)
        root = self.placement(x, y, scale, rotation, anchor, flip_x, flip_y, height, width)
        c.save()
        if opacity < 1.0:
            c.saveLayerAlpha(None, int(round(opacity * 255)))
        self._root = root
        c.concat(root)
        self._draw_node(c, self.tree)
        if opacity < 1.0:
            c.restore()
        c.restore()

    def _part_matrix(self, name, tr):
        part = self.rig.get("parts", {}).get(name)
        if part is None:
            raise KeyError(f"{self.name}: unknown part '{name}' (rig has {sorted(self.rig.get('parts', {}))})")
        px, py = part.get("pivot", self.anchors["center"])
        sx, sy = tr.get("scale", (1.0, 1.0))
        dx, dy = tr.get("translate", (0.0, 0.0))
        m = M(1, 0, 0, 1, px + dx, py + dy)
        m = mul(m, parse_transform(f"rotate({tr.get('rotate', 0.0)})"))
        m = mul(m, M(sx, 0, 0, sy, 0, 0))
        return mul(m, M(1, 0, 0, 1, -px, -py))

    def _draw_node(self, c, n):
        st = n["style"]
        if st.get("visibility") in ("hidden", "collapse") and not n["children"]:
            return
        c.save()
        c.concat(n["local"])
        if n["clip"] is not None:
            bb = self._node_bounds(n)
            cp = self._clip_path(n["clip"], bb)
            c.clipPath(cp, skia.ClipOp.kIntersect, True)
        group_alpha = n["opacity"]
        if "path" in n:
            parts = self._part_of.get(n["index"], [])
            if self._viseme and n["index"] == self._viseme[0]:
                self._draw_viseme(c, parts)
                c.restore(); return
            if n["index"] in self._hidden:
                c.restore(); return
            for pn in parts:
                group_alpha *= self._palpha.get(pn, 1.0)
            if parts and any(pn in self._pm for pn in parts):
                pm = skia.Matrix()
                for pn in parts:                    # several parts compose in rig order (e.g. head then eye)
                    if pn in self._pm:
                        pm = mul(pm, self._pm[pn])
                # re-express: world = root * P * acc   (acc = the node's accumulated SVG transform)
                c.setMatrix(mul(mul(self._root, pm), n["acc"]))
            layer = group_alpha < 1.0 and st.get("fill", "none") != "none" and st.get("stroke", "none") != "none"
            if layer:
                c.saveLayerAlpha(None, int(round(group_alpha * 255))); a = 1.0
            else:
                a = group_alpha
            self._draw_shape(c, n, a)
            if layer:
                c.restore()
        else:
            if group_alpha < 1.0:
                c.saveLayerAlpha(None, int(round(group_alpha * 255)))
            for ch in n["children"]:
                self._draw_node(c, ch)
            if group_alpha < 1.0:
                c.restore()
        c.restore()

    def _draw_viseme(self, c, parts):
        from ..rig.mouth import draw_mouth
        _, mb, sh = self._viseme
        pm = skia.Matrix()
        for pn in parts:                            # follow the head/nod etc. but NOT the mouth's own talk scale
            if pn in self._pm and pn != mb["part"]:
                pm = mul(pm, self._pm[pn])
        c.setMatrix(mul(self._root, pm))
        cx, cy = mb["center"]
        draw_mouth(c, cx, cy, mb["width"], sh, line=mb.get("line", "#17324B"), inner=mb.get("inner", "#7A2E2E"),
                   tongue=mb.get("tongue", "#E07A7A"), stroke=mb.get("stroke"), smile=mb.get("smile", 0.3))

    def _node_bounds(self, n):
        if "path" in n:
            return n["path"].computeTightBounds()
        r = None
        for ch in n["children"]:
            b = self._node_bounds(ch)
            b = ch["local"].mapRect(b)
            r = b if r is None else skia.Rect.MakeLTRB(min(r.left(), b.left()), min(r.top(), b.top()), max(r.right(), b.right()), max(r.bottom(), b.bottom()))
        return r or skia.Rect.MakeEmpty()

    def _rc(self, v):
        return self._recolor.get(v.strip().lower(), v) if v and self._recolor else v

    def _draw_shape(self, c, n, alpha):
        st = n["style"]
        if st.get("visibility") in ("hidden", "collapse"):
            return
        path = n["path"]
        bbox = path.computeTightBounds()
        cur = st.get("color", "black")
        if n["tag"] != "line":                      # SVG: <line> is never filled; polylines are
            fp = self._paint_for(self._rc(st.get("fill", "black")), float(st.get("fill-opacity", 1)) * alpha, bbox, cur)
            if fp is not None:
                path.setFillType(skia.PathFillType.kEvenOdd if st.get("fill-rule") == "evenodd" else skia.PathFillType.kWinding)
                c.drawPath(path, fp)
        sp = self._paint_for(self._rc(st.get("stroke", "none")), float(st.get("stroke-opacity", 1)) * alpha, bbox, cur)
        if sp is not None:
            sw = length(st.get("stroke-width", "1"), math.hypot(*self.view[2:]) / math.sqrt(2))
            if sw <= 0:
                return
            sp.setStyle(skia.Paint.kStroke_Style)
            sp.setStrokeWidth(sw)
            sp.setStrokeCap({"butt": skia.Paint.kButt_Cap, "round": skia.Paint.kRound_Cap, "square": skia.Paint.kSquare_Cap}.get(st.get("stroke-linecap"), skia.Paint.kButt_Cap))
            sp.setStrokeJoin({"miter": skia.Paint.kMiter_Join, "round": skia.Paint.kRound_Join, "bevel": skia.Paint.kBevel_Join}.get(st.get("stroke-linejoin"), skia.Paint.kMiter_Join))
            sp.setStrokeMiter(float(st.get("stroke-miterlimit", 4)))
            da = st.get("stroke-dasharray", "none")
            if da and da != "none":
                iv = nums(da)
                if len(iv) % 2:
                    iv = iv * 2
                if iv and sum(iv) > 0:
                    off = nums(st.get("stroke-dashoffset", "0"))
                    sp.setPathEffect(skia.DashPathEffect.Make(iv, off[0] if off else 0.0))
            c.drawPath(path, sp)
