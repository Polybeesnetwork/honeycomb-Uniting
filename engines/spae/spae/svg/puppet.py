"""
Procedural part motion for SVG assets ("puppets"), defined in an asset RIG file. The artwork itself is never
edited. A rig groups the asset's shapes into named parts, each with a pivot, and defines motions:

  "parts":   {"wings": {"indices": [6, 7, 8], "pivot": [150, 120]}, "eyes": {"indices": [9, 10, 11, 12], "pivot": [150, 118]}}
  "motions": {"flap":  [{"part": "wings", "channel": "rotate", "wave": "sin", "freq": 7, "amp": 12}],
              "blink": [{"part": "eyes", "channel": "scale_y", "wave": "blink", "period": 3.4, "dur": 0.16, "min": 0.1}],
              "talk":  [{"part": "mouth", "channel": "scale_y", "wave": "level", "amp": 0.9}]}

At draw time `motions={"flap": 1.0, "blink": 1.0, "talk": 0.6}` gives the intensities (all keyframable).
Channels: rotate (deg), tx, ty, scale, scale_x, scale_y, opacity.
Waves:
- sin: amp * sin(2*pi*(freq*t + phase))
- blink: periodic eyelid closure; scale = 1 - (1 - min) * pulse
- level: amp * intensity (intensity is the signal, e.g. a narration mouth envelope)
- const: amp
Combination: rotate / tx / ty add, scales multiply, opacity multiplies.
"""
import math


def _blink(t, period, dur, offset=0.0):
    ph = ((t + offset) % period) / dur
    return math.sin(math.pi * ph) if ph < 1.0 else 0.0


def evaluate_motions(asset, intensities, t):
    out = {}
    rig_m = asset.rig.get("motions", {})
    for name, k in intensities.items():
        if not k:
            continue
        if name not in rig_m:
            raise KeyError(f"{asset.name}: unknown motion '{name}' (rig has {sorted(rig_m)})")
        for m in rig_m[name]:
            w = m.get("wave", "sin")
            if w == "sin":
                v = m.get("amp", 1.0) * k * math.sin(2 * math.pi * (m.get("freq", 1.0) * t + m.get("phase", 0.0)))
            elif w == "blink":
                pulse = _blink(t, m.get("period", 3.5), m.get("dur", 0.16), m.get("offset", 0.0)) * min(1.0, k)
                v = None
            elif w == "level":
                v = m.get("amp", 1.0) * k
            elif w == "const":
                v = m.get("amp", 0.0) * k
            else:
                raise ValueError(f"{asset.name}: unknown wave '{w}'")
            p = out.setdefault(m["part"], {})
            ch = m["channel"]
            if w == "blink":
                s = 1.0 - (1.0 - m.get("min", 0.1)) * pulse
                ch, v = ("scale_y", s) if ch in ("scale_y", "scale") else (ch, s)
                if ch == "scale_y":
                    sx, sy = p.get("scale", (1.0, 1.0)); p["scale"] = (sx, sy * v)
                    continue
            if ch == "rotate":
                p["rotate"] = p.get("rotate", 0.0) + v
            elif ch in ("tx", "ty"):
                dx, dy = p.get("translate", (0.0, 0.0))
                p["translate"] = (dx + v, dy) if ch == "tx" else (dx, dy + v)
            elif ch in ("scale", "scale_x", "scale_y"):
                sx, sy = p.get("scale", (1.0, 1.0))
                f = 1.0 + v
                p["scale"] = (sx * (f if ch != "scale_y" else 1.0), sy * (f if ch != "scale_x" else 1.0))
            elif ch == "opacity":
                p["opacity"] = p.get("opacity", 1.0) * max(0.0, min(1.0, 1.0 + v))
            else:
                raise ValueError(f"{asset.name}: unknown channel '{ch}'")
    return out
