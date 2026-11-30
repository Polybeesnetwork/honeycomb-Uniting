"""
Scene composition: turns a SCENE spec + an evaluated timeline state into pixels.

Draw order (per frame, inside the camera transform):
  1. window views (sky, skyline, rain, glass) — seen through holes in the wall
  2. ROOM LAYER (saveLayer): back elements -> resting props (layer back) -> actors (with occluder clips / masks)
     -> pour streams -> front elements (e.g. counter_front) -> resting props (layer front)
     -> lighting overlays (SrcATop: night tint, lamp pool, daylight + beams) only touch room pixels
  3. post-room light: lamp glow, dust motes
  4. world-space labels (numbers/words that live in the scene and zoom with the camera)
"""
import math
from ..gfx.backend import skia
from ..gfx.paint import paint, R
from ..props import library as props
from ..env import effects as fx
from ..anim.keyframes import rot
from . import sets


class Scene:
    def __init__(self, spec, characters, label_drawer=None, prop_fonts=None):
        self.spec = spec
        self.id = spec["id"]
        self.chars = characters
        self.elements = spec.get("elements", [])
        for e in self.elements:
            if e["type"] not in sets.ELEMENTS:
                raise KeyError(f"scene {self.id}: unknown element type '{e['type']}' (have {sorted(sets.ELEMENTS)})")
        self.actor_cfg = {a["character"]: a for a in spec.get("actors", [])}
        self.prop_cfg = {p["id"]: p for p in spec.get("props", [])}
        for p_ in self.prop_cfg.values():
            if p_["type"] not in props.REGISTRY:
                raise KeyError(f"scene {self.id}: unknown prop type '{p_['type']}' (have {sorted(props.REGISTRY)})")
        self.lighting_cfg = spec.get("lighting", {})
        self.label_drawer = label_drawer
        self.prop_fonts = prop_fonts or {}
        lamps = [e for e in self.elements if e["type"] == "lamp"]
        self.lamp_xy = (lamps[0].get("x", 700), lamps[0].get("drop", 150) + 66) if lamps else None

    # ------------------------------------------------------------------ helpers
    def _prop_params(self, pid, pstate):
        params = dict(self.prop_cfg.get(pid, {}).get("params", {}))
        params.update(pstate.get("params", {}))
        ptype = self.prop_cfg[pid]["type"]
        if ptype == "number_tile" and "font" not in params:
            params["font"] = self.prop_fonts.get("tile")
        return ptype, params

    def _draw_resting_props(self, c, t, state, layer):
        for pid, cfg in self.prop_cfg.items():
            ps = state["props"].get(pid, {})
            if ps.get("held_by") or not ps.get("visible", True) or cfg.get("layer", "back") != layer:
                continue
            ptype, params = self._prop_params(pid, ps)
            x, y = ps.get("pos", cfg.get("pos"))
            if "appear" in params:                 # v0.2 generic pop-in for ANY prop type (overshoot scale about pos)
                ap = params.pop("appear")
                ap = 1.0 if ap is None else ap
                if ap <= 0:
                    continue
                if ap < 1:
                    s = props._pop_scale(ap)
                    c.save(); c.translate(x, y); c.scale(s, s); c.translate(-x, -y)
                    props.draw(c, ptype, x, y, ps.get("angle", 0.0), t, **params)
                    c.restore()
                    continue
            props.draw(c, ptype, x, y, ps.get("angle", 0.0), t, **params)

    def _clip_for(self, c, acfg, ch):
        clip = acfg.get("clip")
        if not clip:
            return
        if "below_y" in clip:
            c.clipRect(R(-2000, -2000, 4000, clip["below_y"]))
        if "element" in clip:
            el = next(e for e in self.elements if e.get("id") == clip["element"])
            c.clipRect(R(*sets.door_opening(el, ch)))

    # ------------------------------------------------------------------ main
    def draw(self, c, t, state):
        ch = state["channels"]
        z, cx, cy = state["camera"]
        W, H = 1920, 1080
        c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-cx, -cy)
        for e in self.elements:
            if e["type"] == "window":
                sets.draw_window_view(c, e, ch, t)
        c.saveLayer(None, None)
        front = [e for e in self.elements if e.get("layer") == "front" or e["type"] == "counter_front"]
        for e in self.elements:
            if e not in front:
                sets.ELEMENTS[e["type"]](c, e, ch, t, scene=self.spec)
        self._draw_resting_props(c, t, state, "back")

        def draw_held(c_, pid, hx, hy, ang, t_):
            ps = state["props"].get(pid, {})
            ptype, params = self._prop_params(pid, ps)
            props.draw(c_, ptype, hx, hy, ang, t_, **params)

        for aid, a in state["actors"].items():
            if not a.get("visible", True) or aid not in self.actor_cfg:
                continue
            acfg = self.actor_cfg[aid]
            c.save(); self._clip_for(c, acfg, ch)
            self.chars[aid].draw(c, a["root"], a["face"], t, a["near"], a["far"], legs=acfg.get("legs", False),
                                 warm_side=a.get("warm", 0.0), facing=a.get("facing"), draw_prop=draw_held)
            c.restore()
            if "near_arm" in (acfg.get("clip") or {}).get("unclipped", []):
                self.chars[aid].draw(c, a["root"], a["face"], t, a["near"], a["far"], legs=acfg.get("legs", False),
                                     facing=a.get("facing"), draw_prop=draw_held, only="near_arm")
        for s in state.get("streams", []):
            ch_ = self.chars[s["actor"]]
            hand = ch_.last_hand.get(s["hand"])
            ang = state["actors"][s["actor"]][s["hand"]].get("angle", 0.0)
            pid = state["actors"][s["actor"]][s["hand"]].get("prop")
            if hand is None or pid is None or ang < s.get("min_angle", 40):
                continue
            anchor = props.ANCHORS[self.prop_cfg[pid]["type"]][s["anchor"]]
            r_ = rot(anchor, ang)
            props.stream(c, (hand[0] + r_[0], hand[1] + r_[1]), tuple(s["to"]), t, s.get("color", "#A86A33"), width=s.get("width", 7))
            if s.get("droplets"):                  # sparkling droplets where the stream lands (baseline plant pour)
                for k in range(4):
                    ph = (t * 2 + k / 4) % 1
                    c.drawCircle(s["to"][0] - 16 + 14 * k, s["to"][1] - 4 - 18 * math.sin(math.pi * ph), 3, paint("#E8F4FF", 0.6 * (1 - ph)))
        for e in front:
            sets.ELEMENTS[e["type"]](c, e, ch, t, scene=self.spec)
        self._draw_resting_props(c, t, state, "front")
        L = self.lighting_cfg
        day = fx.lighting(c, t, ch.get("tod", L.get("tod", 0.8)), ch.get("lamp", L.get("lamp", 0.0)), self.lamp_xy,
                          sets.window_rects(self.spec), night_tint=L.get("night_tint", "#16203F"),
                          night_strength=L.get("night_strength", 0.5))
        c.restore()
        if self.lamp_xy and ch.get("lamp", 0.0) > 0:
            c.drawCircle(self.lamp_xy[0], self.lamp_xy[1] + 6, 60, paint("#FFE2A0", 0.35 * ch["lamp"], blur=25))
        if L.get("dust", True) and sets.window_rects(self.spec):
            fx.dust(c, t, day)
        if self.label_drawer:
            self.label_drawer(c, t, self.id)
        c.restore()
        if ch.get("screen_dim", 0.0) > 0:          # screen-space dim (e.g. time-lapse flicker)
            c.drawRect(R(0, 0, W, H), paint("#000000", ch["screen_dim"]))
