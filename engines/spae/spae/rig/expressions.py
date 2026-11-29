"""
Procedural facial expressions.

Face parameters (all continuous, blendable):
  tilt   head angle in degrees (+ = nod down / sad, - = chin up)
  look   (dx, dy) gaze direction, each -1..1
  brow   -1 sad/worried (inner end up) .. 0 neutral .. +1 lifted/surprised
  smile  -1 frown .. +1 broad smile
  slump  0 upright .. 1 slumped shoulders
  happy  0..1 eye-smile (closed ^ eyes)
  mouth_open 0..1 (talking / surprise); 0 reproduces the baseline closed mouth
  blink  0..1 (normally generated procedurally; can be forced)
Presets below were tuned on STRATA-MEDIA-002 (values taken from its keyframes) plus education presets.
"""
from ..anim.keyframes import lerp

NEUTRAL = dict(tilt=6.0, look=(1.0, 0.4), brow=0.0, smile=0.05, slump=0.15, happy=0.0, mouth_open=0.0)

PRESETS = {
    "neutral": {},
    "sad": dict(tilt=15.0, look=(1.0, 0.8), brow=-1.0, smile=-0.55, slump=1.0),
    "wistful": dict(tilt=-5.0, look=(1.0, -0.3), brow=-0.7, smile=-0.4, slump=1.0),
    "tired": dict(tilt=10.0, look=(0.6, 0.3), brow=-0.85, smile=-0.45, slump=1.0),
    "noticing": dict(tilt=1.0, look=(1.0, 0.1), brow=0.6, smile=-0.1, slump=0.6),
    "hopeful": dict(tilt=2.0, look=(1.0, 0.0), brow=0.4, smile=0.4, slump=0.2),
    "happy": dict(tilt=-2.0, look=(1.0, -0.1), brow=0.3, smile=0.8, slump=0.05),
    "joyful": dict(tilt=-5.0, look=(1.0, -0.3), brow=0.4, smile=0.9, slump=0.05, happy=1.0),
    # --- education presenter set
    "explaining": dict(tilt=0.0, look=(1.0, 0.0), brow=0.35, smile=0.45, slump=0.05),
    "thinking": dict(tilt=-6.0, look=(0.6, -0.8), brow=0.5, smile=0.0, slump=0.1),
    "surprised": dict(tilt=-3.0, look=(1.0, 0.0), brow=1.0, smile=0.1, slump=0.0, mouth_open=0.7),
    "encouraging": dict(tilt=4.0, look=(1.0, 0.2), brow=0.3, smile=0.7, slump=0.0),
    "proud": dict(tilt=-4.0, look=(1.0, 0.0), brow=0.2, smile=0.85, slump=0.0, happy=0.6),
}


def resolve(v):
    """Preset name, dict (partial override) or {"preset": name, ...overrides} -> full face dict."""
    out = dict(NEUTRAL)
    if v is None:
        return out
    if isinstance(v, str):
        if v not in PRESETS:
            raise KeyError(f"unknown expression preset '{v}' (have: {sorted(PRESETS)})")
        out.update(PRESETS[v]); return out
    if "preset" in v:
        out.update(PRESETS[v["preset"]])
    out.update({k: (tuple(x) if isinstance(x, list) else x) for k, x in v.items() if k != "preset"})
    return out


def blend(a, b, u):
    return lerp(resolve(a), resolve(b), u)
