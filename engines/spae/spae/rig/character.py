"""
2D character rig (profile view), driven by a CHARACTER spec (schemas/CHARACTER_SCHEMA.json).

Rig: root (hip/feet anchor) -> shoulders (breathing + slump) -> neck -> head pivot (tilt)
     -> 2-bone IK arms (near arm in front of the body, far arm behind) with optional held props
     -> legs (optional; hidden when the character stands behind a counter).
Face: eye (blink, gaze, eye-smile), brow, mouth (smile/frown, open), blush, ear, nose.
Drawing code is a faithful port of STRATA-MEDIA-002 cartoon.py (bit-identical pixels asserted by tests/test_parity.py:
36 face/pose/time cases with the baseline spec); generalised with palettes, proportions, hair styles, outfits, facing, scale.
"""
import math
from ..gfx.backend import skia
from ..gfx.paint import paint, mix, path, oval, R, rrect
from ..anim.keyframes import blink_track, clamp
from ..rig.expressions import resolve

DEFAULT_PALETTE = dict(skin="#F2C7A5", skin_shadow="#E0AE8C", hair="#2A2220", hair_highlight="#433533",
                       top="#D9C29E", top_shadow="#BFA580", top_dark="#A88E6B", inner="#F4ECDF",
                       bottom="#5C6E8E", shoes="#3A3230", blush="#F09A8C", mouth="#8A4A3A", eye="#2A211C")
DEFAULT_PROPS = dict(scale=1.0, upper_arm=148.0, forearm=142.0, shoulder_height=300.0, leg_length=185.0)
DEFAULT_MOTION = dict(breath_period=4.2, breath_amp=0.010, hair_sway=3.0, blink_period=3.9, blink_phase=0.0)


def ik(sx, sy, tx, ty, l1, l2):
    """2-bone IK; elbow chosen to hang downward. Returns (elbow, hand)."""
    dx, dy = tx - sx, ty - sy
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    a = math.atan2(dy, dx)
    cosb = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    b = math.acos(max(-1, min(1, cosb)))
    cands = [(sx + l1 * math.cos(a + s * b), sy + l1 * math.sin(a + s * b)) for s in (1, -1)]
    ex, ey = max(cands, key=lambda e: e[1])
    hx, hy = sx + math.cos(a) * d, sy + math.sin(a) * d
    return (ex, ey), (hx, hy)


class Character:
    def __init__(self, spec):
        self.spec = spec
        self.id = spec["id"]
        self.pal = dict(DEFAULT_PALETTE, **spec.get("palette", {}))
        self.prop = dict(DEFAULT_PROPS, **spec.get("proportions", {}))
        self.motion = dict(DEFAULT_MOTION, **spec.get("motion", {}))
        self.hair = spec.get("hair", {}).get("style", "bob")
        self.outfit = spec.get("outfit", {}).get("top", "cardigan")
        self.pocket = spec.get("outfit", {}).get("pocket", True)
        self.acc = set(spec.get("accessories", []))
        self.facing = spec.get("facing", "right")
        self.expr = spec.get("expressions", {})          # character-specific preset overrides

    # ------------------------------------------------------------------ public
    def face(self, value, t, blink_extra=()):
        """Resolve a face track value (+ character preset overrides) and add procedural blinks."""
        if isinstance(value, str) and value in self.expr:
            value = dict(self.expr[value])
        f = resolve(value)
        if "blink" not in (value if isinstance(value, dict) else {}):
            f["blink"] = blink_track(t, period=self.motion["blink_period"], extra=blink_extra, phase=self.motion["blink_phase"])
        return f

    def draw(self, c, root, f, t, near, far, legs=False, warm_side=0.0, facing=None, draw_prop=None, only=None):
        """near/far: dict(target=(x,y), prop=None|(type, params), angle=deg). Targets in world coords.
        only="near_arm" draws just the near arm (used to let an arm reach outside an actor's clip region)."""
        facing = facing or self.facing
        s = self.prop["scale"]
        self._xf = (root, s, facing)
        self.last_hand = {}
        c.save()
        if facing == "left":                       # mirror around the root x
            c.translate(2 * root[0], 0); c.scale(-1, 1)
            near = dict(near, target=(2 * root[0] - near["target"][0], near["target"][1]))
            far = dict(far, target=(2 * root[0] - far["target"][0], far["target"][1]))
        if s != 1.0:                               # uniform scale about the root
            c.translate(root[0], root[1]); c.scale(s, s); c.translate(-root[0], -root[1])
            near = dict(near, target=self._unscale(near["target"], root, s))
            far = dict(far, target=self._unscale(far["target"], root, s))
        sc = self._draw_body(c, root, f, t, near, far, legs, warm_side, draw_prop, only)
        c.restore()
        return sc

    def _to_world(self, x, y):
        (rx, ry), s, facing = self._xf
        wx, wy = rx + (x - rx) * s, ry + (y - ry) * s
        return (2 * rx - wx if facing == "left" else wx, wy)

    @staticmethod
    def _unscale(p, root, s):
        return (root[0] + (p[0] - root[0]) / s, root[1] + (p[1] - root[1]) / s)

    # ------------------------------------------------------------------ body
    def _arm(self, c, sx, sy, tx, ty, near, prop, ang, t, draw_prop):
        P = self.pal
        (ex, ey), (hx, hy) = ik(sx, sy, tx, ty, self.prop["upper_arm"], self.prop["forearm"])
        col = P["top"] if near else P["top_shadow"]
        skin = P["skin"] if near else P["skin_shadow"]
        pa = skia.Path(); pa.moveTo(sx, sy); pa.lineTo(ex, ey); pa.lineTo(hx, hy)
        c.drawPath(pa, paint(col, stroke=40 if near else 36))
        c.drawPath(pa, paint(mix(col, "#000000", 0.08), stroke=8, blur=2) if near else paint(col, stroke=1))
        ux, uy = (hx - ex), (hy - ey); n = math.hypot(ux, uy) or 1; ux, uy = ux / n, uy / n
        c.drawLine(hx - ux * 22, hy - uy * 22, hx - ux * 12, hy - uy * 12, paint(mix(col, "#FFFFFF", 0.18), stroke=36 if near else 32))
        self.last_hand["near" if near else "far"] = self._to_world(hx, hy)
        if prop and draw_prop:
            draw_prop(c, prop, hx, hy, ang, t)
        c.drawCircle(hx, hy, 17, paint(skin))
        c.drawCircle(hx + ux * 8 - uy * 8, hy + uy * 8 + ux * 8, 7, paint(skin))
        return hx, hy

    def _draw_body(self, c, root, f, t, near, far, legs, warm_side, draw_prop, only=None):
        P, M = self.pal, self.motion
        rx, ry = root
        sl = f["slump"]
        br = 1 + M["breath_amp"] * math.sin(2 * math.pi * t / M["breath_period"])
        sh = self.prop["shoulder_height"]
        sc = (rx + 8 + 14 * sl, ry - sh * br + 12 * sl)
        if only == "near_arm":
            self._arm(c, sc[0] + 4, sc[1] + 18, near["target"][0], near["target"][1], True, near.get("prop"), near.get("angle", 0), t, draw_prop)
            return sc
        walk = f.get("walk")
        if legs and walk and walk[1] > 0.001:        # v0.2 walk cycle: 2-bone IK legs, distance-locked gait
            from .locomotion import leg_targets, leg_ik
            L = self.prop["leg_length"]
            stride = self.prop.get("stride", 150)
            (an, af) = leg_targets((rx + 2, ry - walk[2]), walk[0], walk[1], L, stride=stride, spread=40)
            for (dx, col), (tx, ty) in (((-18, mix(P["bottom"], "#000000", 0.15)), af), ((22, P["bottom"]), an)):
                hx, hy = rx + dx, ry
                (kx, ky), (ax, ay) = leg_ik(hx, hy, tx, ty, L * 0.52, L * 0.52)
                pa = skia.Path(); pa.moveTo(hx, hy); pa.lineTo(kx, ky); pa.lineTo(ax, ay)
                pn = paint(col, stroke=44); pn.setStrokeJoin(skia.Paint.kRound_Join)
                c.drawPath(pa, pn)
                lifted = clamp((ry + L - ay) / 30, 0, 1)
                c.save(); c.translate(ax + 22, ay + 15); c.rotate(-12 * lifted)
                oval(c, 0, 0, 34, 15, paint(P["shoes"])); c.restore()
        elif legs:
            L = self.prop["leg_length"]
            for dx, col in ((-18, mix(P["bottom"], "#000000", 0.15)), (22, P["bottom"])):
                c.drawLine(rx + dx, ry, rx + dx + 6, ry + L, paint(col, stroke=44))
                oval(c, rx + dx + 22, ry + L + 15, 34, 15, paint(P["shoes"]))
        self._arm(c, sc[0] - 14, sc[1] + 16, far["target"][0], far["target"][1], False, far.get("prop"), far.get("angle", 0), t, draw_prop)
        bt, bb = (sc[0] - 62, sc[1] + 10), (rx - 72, ry)
        ft, fb = (sc[0] + 48, sc[1] + 12), (rx + 62, ry)
        ext = 0 if legs else 40
        tp = skia.Path(); tp.moveTo(*bt)
        tp.quadTo(sc[0] - 8, sc[1] - 24, *ft)
        tp.cubicTo(ft[0] + 16, ft[1] + 70, fb[0] + 8, fb[1] - 90, fb[0], fb[1] + ext)
        tp.lineTo(bb[0] - 4, bb[1] + ext)
        tp.cubicTo(bb[0] - 10, bb[1] - 90, bt[0] - 16, bt[1] + 60, *bt); tp.close()
        c.drawPath(tp, paint(P["top"]))
        if self.outfit in ("cardigan", "blazer"):
            sp = path((ft[0] - 16, ft[1] + 4), (ft[0] + 2, ft[1] + 6), (fb[0] + 2, fb[1] + ext), (fb[0] - 22, fb[1] + ext))
            c.drawPath(sp, paint(P["inner"]))
            c.drawLine(ft[0] - 16, ft[1] + 6, fb[0] - 22, fb[1], paint(P["top_dark"], stroke=3))
            if self.outfit == "blazer":
                c.drawPath(path((ft[0] - 16, ft[1] + 6), (ft[0] - 2, ft[1] + 70), (ft[0] - 26, ft[1] + 40)), paint(P["top_dark"]))
        if legs and self.pocket:
            c.drawRect(R(fb[0] - 52, fb[1] - 70, fb[0] - 26, fb[1] - 40), paint(P["top_shadow"]))
        N = (sc[0] + 6, sc[1] - 6)
        rrect(c, N[0] - 16, N[1] - 44, N[0] + 16, N[1] + 10, 10, paint(P["skin_shadow"] if self.hair != "hijab" else P["hair"]))
        pv = (N[0] + 2, N[1] - 22)
        c.save(); c.translate(*pv); c.rotate(f["tilt"]); c.translate(6, -78)
        self._head(c, f, t, M["hair_sway"] * math.sin(t * 1.1) + 0.12 * f["tilt"])
        c.restore()
        self._arm(c, sc[0] + 4, sc[1] + 18, near["target"][0], near["target"][1], True, near.get("prop"), near.get("angle", 0), t, draw_prop)
        if warm_side > 0:
            c.drawCircle(sc[0] + 90, sc[1] - 40, 260, paint("#FFC98A", 0.22 * warm_side, blur=60, blend=skia.BlendMode.kSrcATop))
        return sc

    # ------------------------------------------------------------------ head
    def _head(self, c, f, t, hair_sway):
        P = self.pal
        lx, ly = f["look"]
        if self.hair == "bob":
            hp = skia.Path(); hp.moveTo(28, -72)
            hp.cubicTo(-40, -98, -98, -60, -92, 0)
            hp.cubicTo(-90, 34, -84 + hair_sway, 58, -70 + hair_sway, 70)
            hp.quadTo(-40 + hair_sway * 0.6, 76, -18, 62)
            hp.quadTo(-26, 28, -8, 8); hp.lineTo(20, -30); hp.close()
            c.drawPath(hp, paint(P["hair"]))
        elif self.hair == "bun":
            c.drawCircle(-58, -70, 30, paint(P["hair"]))
        elif self.hair == "hijab":
            hj = skia.Path(); hj.moveTo(60, -60)
            hj.cubicTo(30, -118, -110, -110, -100, 10)
            hj.cubicTo(-96, 80, -60, 120, 0, 124)
            hj.quadTo(40, 126, 60, 100); hj.quadTo(24, 84, 10, 40); hj.close()      # wraps under the chin
            c.drawPath(hj, paint(P["hair"]))
        oval(c, 6, 4, 66, 72, paint(P["skin"]))
        c.drawCircle(36, 42, 30, paint(P["skin"]))
        c.drawCircle(68, 4, 10, paint(P["skin"]))
        oval(c, 63, 9, 6, 4, paint(P["skin_shadow"], 0.6))
        if self.hair != "hijab":
            oval(c, -14, 8, 13, 19, paint(P["skin_shadow"]))
            oval(c, -12, 8, 6, 11, paint(mix(P["skin_shadow"], "#000000", 0.08)))
        c.drawCircle(30, 26, 14, paint(P["blush"], 0.28 + 0.22 * max(0, f["smile"]), blur=3))
        exx, eyy = 37 + 3 * lx, -3 + 3 * ly
        if f["happy"] > 0.5:
            pa = skia.Path(); pa.moveTo(exx - 8, eyy + 2); pa.quadTo(exx, eyy - 8, exx + 8, eyy + 2)
            c.drawPath(pa, paint(P["eye"], stroke=3.5))
        else:
            op = max(0.08, 1 - f["blink"])
            oval(c, exx, eyy, 6.5, 9.5 * op, paint(P["eye"]))
            if op > 0.5:
                c.drawCircle(exx + 2, eyy - 4, 2.2, paint("#FFFFFF"))
            if f["brow"] < -0.3:
                c.drawLine(exx - 8, eyy - 8, exx + 8, eyy - 10 + 4 * f["brow"], paint(P["skin_shadow"], stroke=3))
        br = f["brow"]
        yb = -24 - 4 * max(0, br)
        pa = skia.Path(); pa.moveTo(24, yb + 1); pa.quadTo(36, yb - 4, 48, yb - 1 - 6 * max(0, -br))
        c.drawPath(pa, paint(P.get("brow", P["hair"]) if self.hair != "hijab" else P.get("brow", "#2A2220"), stroke=4))
        sm = f["smile"]
        mo = f.get("mouth_open", 0.0)
        msh = f.get("mouth_shape")
        if msh is not None and msh["open"] + msh["closed"] + msh["round"] > 0.04:
            from .mouth import draw_mouth
            draw_mouth(c, 50, 38, 17, msh, line=P["mouth"], inner="#6B2E26", stroke=3.2, smile=0.25 + 0.4 * sm)
        elif mo > 0.02:
            oval(c, 50, 38 + 2 * mo, 7 + 2 * mo, 2 + 8 * mo, paint("#6B2E26"))
        else:
            pa = skia.Path(); pa.moveTo(42, 37 - 1.5 * sm); pa.quadTo(50, 37 + 7 * sm, 58, 36 - 2 * sm)
            c.drawPath(pa, paint(P["mouth"], stroke=3.2))
        if "glasses" in self.acc:
            c.drawCircle(exx, eyy, 15, paint("#3A3A3A", stroke=3))
            c.drawLine(exx + 15, eyy, 64, eyy + 2, paint("#3A3A3A", stroke=3))
            c.drawLine(exx - 15, eyy - 2, -6, eyy - 6, paint("#3A3A3A", stroke=3))
        if self.hair == "bob":
            fp = skia.Path(); fp.moveTo(-70, -36)
            fp.cubicTo(-56, -96, 40, -104, 70, -38)
            fp.quadTo(62, -32, 54, -28)
            fp.quadTo(44, -50, 18, -50)
            fp.quadTo(0, -36, -20, -30)
            fp.quadTo(-44, -20, -70, -36); fp.close()
            c.drawPath(fp, paint(P["hair"]))
            pa = skia.Path(); pa.moveTo(-30, -76); pa.quadTo(10, -92, 44, -70)
            c.drawPath(pa, paint(P["hair_highlight"], 0.8, stroke=5))
        elif self.hair in ("short", "bun"):
            fp = skia.Path(); fp.moveTo(-72, 10)
            fp.cubicTo(-80, -90, 40, -110, 68, -40)
            fp.quadTo(50, -46, 30, -50); fp.quadTo(0, -44, -24, -34)
            fp.quadTo(-40, -20, -44, 6); fp.close()
            c.drawPath(fp, paint(P["hair"]))
            pa = skia.Path(); pa.moveTo(-30, -76); pa.quadTo(10, -92, 44, -70)
            c.drawPath(pa, paint(P["hair_highlight"], 0.8, stroke=5))
        elif self.hair == "hijab":
            band = skia.Path(); band.moveTo(-80, -10)
            band.cubicTo(-70, -96, 46, -104, 72, -36)
            band.quadTo(56, -44, 34, -46); band.quadTo(-10, -48, -40, -20); band.quadTo(-56, 0, -60, 40)
            band.quadTo(-74, 30, -80, -10); band.close()
            c.drawPath(band, paint(P["hair"]))
            pa = skia.Path(); pa.moveTo(-40, -80); pa.quadTo(10, -96, 50, -66)
            c.drawPath(pa, paint(P["hair_highlight"], 0.8, stroke=5))
