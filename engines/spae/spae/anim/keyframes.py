"""
Keyframe animation core (story-independent).

Values that can be keyframed: numbers, vectors (lists/tuples), dicts of numbers/vectors (blended per key),
strings / None / bools (stepped: hold the previous value until the next key's time).
`K()` is bit-compatible with the STRATA-MEDIA-002 baseline (story.K with ease = cosine in-out).
"""
import math


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(u):                                   # baseline default (cosine in-out)
    u = clamp(u)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def _out_back(u, s=1.70158):
    u = clamp(u) - 1
    return u * u * ((s + 1) * u + s) + 1


def _out_bounce(u):
    u = clamp(u)
    n, d = 7.5625, 2.75
    if u < 1 / d:
        return n * u * u
    if u < 2 / d:
        u -= 1.5 / d; return n * u * u + 0.75
    if u < 2.5 / d:
        u -= 2.25 / d; return n * u * u + 0.9375
    u -= 2.625 / d; return n * u * u + 0.984375


EASES = {
    "linear": lambda u: clamp(u),
    "inout_sine": ease,
    "in_quad": lambda u: clamp(u) ** 2,
    "out_quad": lambda u: 1 - (1 - clamp(u)) ** 2,
    "inout_cubic": lambda u: 4 * clamp(u) ** 3 if u < 0.5 else 1 - (-2 * clamp(u) + 2) ** 3 / 2,
    "out_back": _out_back,
    "out_bounce": _out_bounce,
    "step": lambda u: 1.0 if u >= 1 else 0.0,
}


def lerp(a, b, u):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return a + (b - a) * u
    if isinstance(a, (tuple, list)) and isinstance(b, (tuple, list)):
        return tuple(lerp(x, y, u) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a) | set(b)
        return {k: (lerp(a[k], b[k], u) if k in a and k in b else (b.get(k, a.get(k)) if u >= 0.5 else a.get(k, b.get(k))))
                for k in keys}
    return b if u >= 1.0 else a                 # stepped types


def K(t, keys, fn=ease):
    """Piecewise eased keyframes [(t, value), ...]; holds outside the range. (baseline-compatible)"""
    if t <= keys[0][0]:
        return keys[0][1]
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if t <= tb:
            return lerp(va, vb, fn((t - ta) / (tb - ta)) if tb > ta else 1.0)
    return keys[-1][1]


class Track:
    """A keyframed channel. keys: [[t, value] or [t, value, ease_name_for_segment_ending_here], ...]."""

    def __init__(self, keys, ease_name="inout_sine", resolve=None, add=()):
        self.add = [dict(m, start=resolve(m["start"]) if resolve else m["start"], end=resolve(m["end"]) if resolve else m["end"]) for m in add]
        self.keys = []
        for k in keys:
            t = resolve(k[0]) if resolve else k[0]
            self.keys.append((float(t), self._tup(k[1]), k[2] if len(k) > 2 else ease_name))
        self.keys.sort(key=lambda k: k[0])

    @staticmethod
    def _tup(v):
        return tuple(v) if isinstance(v, list) else v

    def __call__(self, t):
        v = self._eval(t)
        for m in self.add:                     # additive procedural modifiers
            if m["type"] == "walk_bob":
                d = walk_bob(t, m["start"], m["end"], m.get("step", 0.375), m.get("amp", 7.0))
            elif m["type"] == "wobble":
                d = m.get("amp", 1.0) * math.sin(2 * math.pi * m.get("freq", 1.0) * t) if m["start"] <= t < m["end"] else 0.0
            else:
                raise KeyError(f"unknown track modifier {m['type']}")
            if d:
                i = m.get("index")
                v = tuple(x + d if j == i else x for j, x in enumerate(v)) if i is not None else v + d
        return v

    def _eval(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return ks[0][1]
        for (ta, va, _), (tb, vb, e) in zip(ks, ks[1:]):
            if t <= tb:
                if tb <= ta:
                    return vb
                return lerp(va, vb, EASES[e]((t - ta) / (tb - ta)))
        return ks[-1][1]


def pulse(t, t0, t1, edge=0.15):
    """0 -> 1 -> 0 window with soft edges."""
    return clamp((t - t0) / edge) * clamp((t1 - t) / edge)


def rot(p, deg):
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def blink_track(t, period=3.9, first=1.9, jitter=0.7, dur=0.16, extra=(), phase=0.0):
    """Natural blinks (deterministic) + explicit slow blinks [(t0, dur)]. Defaults reproduce the baseline."""
    v = 0.0
    i0 = max(0, int((t - first) / period) - 1)
    for i in range(i0, i0 + 3):
        b = first + period * i + jitter * math.sin(i * 1.7 + phase)
        if b <= t < b + dur:
            v = max(v, math.sin(math.pi * (t - b) / dur))
    for b, d in extra:
        if b <= t < b + d:
            v = max(v, math.sin(math.pi * (t - b) / d) ** 0.5)
    return v


def walk_bob(t, t0, t1, step=0.375, amp=7.0):
    """Vertical bob while walking between t0 and t1 (negative = up)."""
    if t0 < t < t1:
        return -amp * abs(math.sin(math.pi * (t - t0) / step))
    return 0.0
