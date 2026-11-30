"""
SVG sanitiser: treat every SVG as untrusted input.

Policy (deny by default):
- Input size, element count and nesting depth are capped (MAX_BYTES, MAX_NODES, MAX_DEPTH).
- Any DOCTYPE or ENTITY declaration is REJECTED outright. This blocks XXE, external entities and billion-laughs
  expansion before the XML parser ever sees them.
- Only an allow-list of SVG elements survives. Active or unsafe content is removed and reported: script,
  foreignObject, iframe, SMIL animation, `<a>` links (their children are kept), style sheets, and unsupported
  features (text, image, mask, filter, pattern, marker, symbol, switch).
- Event-handler attributes (`on*`) are removed.
- `href` / `xlink:href` may only reference a local fragment (`#id`). External URLs, `data:` and `javascript:` are
  removed.
- `url(...)` in attributes or `style` may only reference `#id`. Other url() values, `expression(`, `@import` and
  `javascript:` are removed.
- Nothing is ever fetched. The engine has no resource loader at all.

The result is a clean ElementTree plus a report that lists everything removed. The report is recorded in render
manifests.
"""
import hashlib
import re
import xml.etree.ElementTree as ET

MAX_BYTES = 2_000_000
MAX_NODES = 20_000
MAX_DEPTH = 64
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

SUPPORTED = {"svg", "g", "defs", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "use",
             "linearGradient", "radialGradient", "stop", "clipPath", "title", "desc"}
SECURITY_DROP = {"script", "foreignObject", "iframe", "embed", "object", "handler", "listener",
                 "animate", "animateMotion", "animateTransform", "animateColor", "set", "discard", "style"}
UNSUPPORTED_DROP = {"text", "tspan", "textPath", "image", "mask", "filter", "pattern", "marker", "symbol", "switch",
                    "metadata", "font", "font-face", "glyph", "cursor", "view", "feGaussianBlur"}
UNWRAP = {"a"}            # keep children, drop the element itself (and its link)

_LOCAL_URL = re.compile(r"url\(\s*['\"]?#[A-Za-z_][\w.\-:]*['\"]?\s*\)")
_ANY_URL = re.compile(r"url\(", re.I)
_BAD_TOKENS = re.compile(r"(javascript:|expression\s*\(|@import|behavior\s*:|-moz-binding)", re.I)


class SVGSecurityError(ValueError):
    pass


def _local(tag):
    return tag.split("}", 1)[1] if tag.startswith("{") else tag


def _ns(tag):
    return tag[1:].split("}", 1)[0] if tag.startswith("{") else ""


def _clean_value(name, value, report, tag):
    """Return the cleaned value, or None to drop the attribute."""
    if _BAD_TOKENS.search(value):
        report["dropped_attrs"].append({"element": tag, "attr": name, "reason": "unsafe token"})
        return None
    if _ANY_URL.search(value):
        stripped = _LOCAL_URL.sub("", value)
        if _ANY_URL.search(stripped):
            report["dropped_attrs"].append({"element": tag, "attr": name, "reason": "non-local url()"})
            return None
    return value


def _clean_style(style, report, tag):
    keep = []
    for decl in style.split(";"):
        if ":" not in decl:
            continue
        k, v = (s.strip() for s in decl.split(":", 1))
        v2 = _clean_value(f"style:{k}", v, report, tag)
        if v2 is not None and re.fullmatch(r"[A-Za-z\-]+", k):
            keep.append(f"{k}:{v2}")
    return ";".join(keep)


def sanitize(data, source="<memory>"):
    """bytes -> (clean root Element, report dict). Raises SVGSecurityError on rejected input."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    report = {"source": source, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
              "removed": [], "dropped_attrs": [], "unsupported": [], "nodes": 0}
    if len(data) > MAX_BYTES:
        raise SVGSecurityError(f"{source}: {len(data)} bytes exceeds MAX_BYTES={MAX_BYTES}")
    head = data.lower()
    if b"<!doctype" in head or b"<!entity" in head:
        raise SVGSecurityError(f"{source}: DOCTYPE/ENTITY declarations are not allowed (XXE / entity-expansion guard)")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise SVGSecurityError(f"{source}: not well-formed XML ({e})")
    if _local(root.tag) != "svg":
        raise SVGSecurityError(f"{source}: root element is <{_local(root.tag)}>, expected <svg>")

    count = [0]

    def walk(el, depth):
        if depth > MAX_DEPTH:
            raise SVGSecurityError(f"{source}: nesting deeper than MAX_DEPTH={MAX_DEPTH}")
        new_children = []
        for ch in list(el):
            if not isinstance(ch.tag, str):          # comments / processing instructions
                continue
            count[0] += 1
            if count[0] > MAX_NODES:
                raise SVGSecurityError(f"{source}: more than MAX_NODES={MAX_NODES} elements")
            name, ns = _local(ch.tag), _ns(ch.tag)
            if ns not in ("", SVG_NS):
                report["removed"].append({"element": ch.tag, "reason": "foreign namespace"})
                continue
            if name in SECURITY_DROP:
                report["removed"].append({"element": name, "reason": "active/unsafe content"})
                continue
            if name in UNSUPPORTED_DROP or (name not in SUPPORTED and name not in UNWRAP):
                report["removed"].append({"element": name, "reason": "unsupported feature"})
                if name not in report["unsupported"]:
                    report["unsupported"].append(name)
                continue
            _clean_attrs(ch, name)
            walk(ch, depth + 1)
            if name in UNWRAP:                       # <a>: keep children, lose the link
                report["removed"].append({"element": "a", "reason": "hyperlink removed (children kept)"})
                new_children.extend(list(ch))
            else:
                new_children.append(ch)
        for ch in list(el):
            el.remove(ch)
        el.extend(new_children)

    def _clean_attrs(el, name):
        for k in list(el.attrib):
            local = _local(k)
            v = el.attrib[k]
            if local.lower().startswith("on"):
                report["dropped_attrs"].append({"element": name, "attr": local, "reason": "event handler"})
                del el.attrib[k]
            elif local == "href":
                if not re.fullmatch(r"#[A-Za-z_][\w.\-:]*", v.strip()):
                    report["dropped_attrs"].append({"element": name, "attr": "href", "reason": "external/non-fragment reference"})
                    del el.attrib[k]
                else:
                    del el.attrib[k]
                    el.set("href", v.strip())        # normalise xlink:href -> href
            elif local == "style":
                el.set(k, _clean_style(v, report, name))
            elif _ns(k) not in ("", XLINK_NS, "http://www.w3.org/XML/1998/namespace"):
                del el.attrib[k]                     # editor metadata namespaces (inkscape:, sodipodi:)
            else:
                v2 = _clean_value(local, v, report, name)
                if v2 is None:
                    del el.attrib[k]

    _clean_attrs(root, "svg")
    walk(root, 0)
    report["nodes"] = count[0]
    report["safe"] = True
    return root, report
