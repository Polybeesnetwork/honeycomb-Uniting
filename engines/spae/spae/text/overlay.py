"""
Text layers: word-lit captions, persistent watermark, title, end card, world-space labels.
Fonts are bundled OFL fonts (assets/fonts, see LICENSE_REGISTER.md).
"""
import math, os
from ..gfx.backend import skia
from ..gfx.paint import paint, R, rrect
from ..anim.keyframes import clamp

FONT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "fonts")
_TF = {}


def typeface(name):
    if name not in _TF:
        p = os.path.join(FONT_DIR, name if name.endswith(".ttf") else name + ".ttf")
        tf = skia.Typeface.MakeFromFile(p)
        if tf is None:
            raise FileNotFoundError(p)
        _TF[name] = tf
    return _TF[name]


def font(name, size):
    return skia.Font(typeface(name), size)


def text(c, s, x, y, f, col, a=1.0, shadow=0.6):
    if shadow:
        c.drawString(s, x, y + 3, f, paint("#000000", shadow * a, blur=5))
    c.drawString(s, x, y, f, paint(col, a))


def wrap(words, f, maxw):
    """Greedy wrap, then balance line lengths (binary search on width)."""
    def lay(width):
        out, cur = [], []
        for w in words:
            if cur and f.measureText(" ".join(cur + [w])) > width:
                out.append(cur); cur = []
            cur.append(w)
        out.append(cur)
        return out
    n = len(lay(maxw)); lo, hi = 200, maxw
    while hi - lo > 4:
        mid = (lo + hi) / 2
        if len(lay(mid)) <= n:
            hi = mid
        else:
            lo = mid
    return [" ".join(l) for l in lay(hi)]


class Overlays:
    """Screen-space overlays configured by timeline['overlays'] + caption cues."""

    def __init__(self, cfg, W, H, cues=(), key_words=()):
        self.W, self.H = W, H
        self.cfg = cfg
        cs = cfg.get("captions", {})
        self.cap_font = font(cs.get("font", "Inter-Medium"), cs.get("size", 46))
        self.cap_accent = cs.get("accent", "#F3C783")
        self.cap_baseline = H - cs.get("bottom_margin", 0.085) * H - 8
        self.cues = list(cues)
        self.key = {k.lower() for k in key_words}
        wm = cfg.get("watermark")
        self.wm = None
        if wm:
            self.wm = dict(text=wm["text"], opacity=wm.get("opacity", 0.58), track=wm.get("tracking", 1.6),
                           font=font(wm.get("font", "Inter-Regular"), wm.get("size", round(0.0213 * H))),
                           margin=wm.get("margin", 0.03))
        self.title = cfg.get("title")
        if self.title:
            self.title_font = font(self.title.get("font", "CormorantGaramond-MediumItalic"), self.title.get("size", 92))
        self.cfg_captions = cfg.get("captions")
        self.end = cfg.get("end_card")
        if self.end:
            self.ec_font = font(self.end.get("font", "CormorantGaramond-SemiBold"), self.end.get("size", 60))
            self.ec_em = font(self.end.get("emphasis_font", "CormorantGaramond-MediumItalic"), self.end.get("size", 60) + 4)
        self.labels = cfg.get("labels", [])
        self._lab_fonts = {}

    # ---------------------------------------------------------------- captions
    def caption_box(self, cue):
        f = self.cap_font; sp = f.measureText(" ")
        tw = sum(f.measureText(w["text"]) for w in cue["words"]) + sp * (len(cue["words"]) - 1)
        x, y = (self.W - tw) / 2, self.cap_baseline
        return (x - 30, y - 50, x + tw + 30, y + 18), x, y

    def captions(self, c, t):
        seq = (self.cfg_captions or {}).get("sequential", False)
        for i, cue in enumerate(self.cues):
            a, b = cue["start"] - 0.12, cue["end"] + 0.12
            fade_in = fade_out = True
            if seq:                                # v0.2 opt-in: close cues hand over at the midpoint, never overlap
                if i > 0 and cue["start"] - self.cues[i - 1]["end"] < 0.3:
                    a, fade_in = (self.cues[i - 1]["end"] + cue["start"]) / 2, False
                if i + 1 < len(self.cues) and self.cues[i + 1]["start"] - cue["end"] < 0.3:
                    b, fade_out = (cue["end"] + self.cues[i + 1]["start"]) / 2, False
                if not (a <= t < b):
                    continue
            elif not (a <= t <= b):
                continue
            if True:
                op = clamp(min((t - a) / 0.12 if fade_in else 1.0, (b - t) / 0.12 if fade_out else 1.0))
                (l, tp, r, b), x, y = self.caption_box(cue)
                rrect(c, l, tp, r, b, 30, paint("#000000", 0.28 * op, blur=22))
                sp = self.cap_font.measureText(" ")
                for w in cue["words"]:
                    lit = w["start"] <= t
                    key = w["text"].lower().strip(".,!?;:") in self.key
                    text(c, w["text"], x, y, self.cap_font, self.cap_accent if (lit and key) else "#FFFFFF", op * (1.0 if lit else 0.65), shadow=0.7)
                    x += self.cap_font.measureText(w["text"]) + sp

    # ---------------------------------------------------------------- watermark
    def wm_layout(self):
        w = self.wm
        widths = [w["font"].measureText(ch) for ch in w["text"]]
        tw = sum(widths) + w["track"] * (len(w["text"]) - 1)
        return self.W - w["margin"] * self.W - tw, self.H - w["margin"] * self.H - 4, widths, tw

    def watermark(self, c):
        if not self.wm:
            return
        x, y, widths, _ = self.wm_layout()
        for ch, wd in zip(self.wm["text"], widths):
            c.drawString(ch, x, y + 1, self.wm["font"], paint("#000000", 0.5, blur=2.5))
            c.drawString(ch, x, y, self.wm["font"], paint("#FFFFFF", self.wm["opacity"]))
            x += wd + self.wm["track"]

    # ---------------------------------------------------------------- title
    def title_layer(self, c, t, fade):
        T = self.title
        if not T:
            return
        a = clamp((t - T["start"]) / 0.7) * clamp((T["end"] - t) / 0.7) * fade
        if a <= 0:
            return
        x, y = T.get("at", [140, 200])
        text(c, T["text"], x, y, self.title_font, T.get("color", "#FAF1E2"), a, shadow=T.get("shadow", 0.6))
        c.drawLine(x + 6, y + 30, x + 160, y + 30, paint(self.cap_accent, 0.8 * a, stroke=2))
        if T.get("subtitle"):
            text(c, T["subtitle"], x + 4, y + 80, font(T.get("subtitle_font", "Inter-Medium"), T.get("subtitle_size", 40)), T.get("subtitle_color", self.cap_accent), a, shadow=T.get("shadow", 0.6))

    # ---------------------------------------------------------------- end card text
    def end_lines(self):
        E = self.end
        txt = E["text"]
        em = E.get("emphasis_last_sentence", True) and ". " in txt
        main, last = (txt.rsplit(". ", 1)[0] + ".", txt.rsplit(". ", 1)[1]) if em else (txt, None)
        return wrap(main.split(), self.ec_font, E.get("max_width", 1240)), last

    def end_text_box(self):
        lines, last = self.end_lines()
        y0 = self.end.get("text_y", 560)
        right = max((self.W + self.ec_font.measureText(l)) / 2 for l in lines)
        if last:
            right = max(right, (self.W + self.ec_em.measureText(last)) / 2)
        return (self.W - right, y0 - 60, right, y0 + 84 * len(lines) + 30 + 20)

    def end_card_text(self, c, t):
        E = self.end
        if not E or t < E["start"]:
            return
        ta = clamp((t - E["start"]) / E.get("fade_in", 1.0))
        lines, last = self.end_lines()
        y = E.get("text_y", 560)
        for ln in lines:
            text(c, ln, (self.W - self.ec_font.measureText(ln)) / 2, y, self.ec_font, "#FAF6EE", ta, shadow=0.7); y += 84
        if last:
            c.drawLine(self.W / 2 - 60, y - 34, self.W / 2 + 60, y - 34, paint(self.cap_accent, 0.7 * ta, stroke=2))
            text(c, last, (self.W - self.ec_em.measureText(last)) / 2, y + 30, self.ec_em, self.cap_accent, ta, shadow=0.7)

    # ---------------------------------------------------------------- world labels (inside camera)
    def world_labels(self, c, t, resolve_time, scene_id=None):
        for L in self.labels:
            if L.get("scene") not in (None, scene_id):
                continue
            s, e = resolve_time(L["start"]), resolve_time(L.get("end", 1e9))
            if not (s <= t <= e + 0.4):
                continue
            key = (L.get("font", "Andika-Bold"), L.get("size", 96))
            if key not in self._lab_fonts:
                self._lab_fonts[key] = font(*key)
            f = self._lab_fonts[key]
            u = clamp((t - s) / 0.35)
            sc = 1 + 0.25 * math.sin(math.pi * u) if u < 1 else 1.0
            a = u * clamp((e + 0.4 - t) / 0.4)
            x, y = L["at"]
            w = f.measureText(L["text"])
            c.save(); c.translate(x, y); c.scale(sc, sc)
            if L.get("shadow", True):
                c.drawString(L["text"], -w / 2 + 3, 4, f, paint("#000000", 0.25 * a, blur=3))
            c.drawString(L["text"], -w / 2, 0, f, paint(L.get("color", "#17324B"), a))
            c.restore()
