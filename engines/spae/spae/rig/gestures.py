"""
Gesture library: procedural hand-target generators (world coordinates) that feed the 2-bone IK arms.

Every gesture is a function g(t, root, p) -> (x, y) evaluated only inside its [start, end] window;
the timeline blends into / out of it over `blend` seconds from whatever the hand was doing.
root = character root (feet/hip anchor); positions are offset for a right-facing character and are
mirrored automatically for left-facing characters by the caller.
"""
import math
from ..anim.keyframes import clamp, ease


def rest(t, root, p, near=True):
    return (root[0] + (150 if near else 104), root[1] - (148 if near else 144))


def point(t, root, p, near=True):
    """Point at p['at'] = [x, y] (arm nearly straight towards the target, small emphasis beat)."""
    ax, ay = p["at"]
    sx, sy = root[0] + 10, root[1] - 282
    dx, dy = ax - sx, ay - sy
    d = math.hypot(dx, dy) or 1
    reach = min(d, p.get("reach", 255))
    beat = 6 * math.sin(2 * math.pi * p.get("beat_hz", 1.2) * t) if p.get("beat", True) else 0
    return (sx + dx / d * (reach + beat), sy + dy / d * (reach + beat))


def wave(t, root, p, near=True):
    hz = p.get("hz", 1.6)
    return (root[0] + 120 + 38 * math.sin(2 * math.pi * hz * t), root[1] - 430 - 10 * math.cos(4 * math.pi * hz * t))


def present(t, root, p, near=True):
    """Open-palm 'here it is' towards p.get('side', +1) (front)."""
    return (root[0] + 230, root[1] - 300 + 4 * math.sin(2 * math.pi * 0.8 * t))


def raise_hand(t, root, p, near=True):
    return (root[0] + 60, root[1] - 560)


def count_beat(t, root, p, near=True):
    """Little downward 'tap' on each time in p['beats'] (e.g. word anchors of 'one', 'two', 'three')."""
    base = p.get("at", [root[0] + 220, root[1] - 250])
    y = base[1]
    for b in p.get("beats", []):
        if b - 0.05 <= t < b + 0.35:
            y += 26 * math.sin(math.pi * clamp((t - b + 0.05) / 0.4))
    return (base[0], y)


def hold(t, root, p, near=True):
    """Hold a prop at a chest/chin pose (p['at'] overrides)."""
    return tuple(p.get("at", (root[0] + 88, root[1] - 260)))


GESTURES = {"rest": rest, "point": point, "wave": wave, "present": present, "raise_hand": raise_hand,
            "count_beat": count_beat, "hold": hold}


def weight(t, start, end, blend):
    """0..1 influence of a gesture window with eased blend-in/out."""
    if t <= start - 1e-9 or t >= end + blend:
        return 0.0
    if t < start + blend:
        return ease((t - start) / blend)
    if t > end:
        return 1 - ease((t - end) / blend)
    return 1.0
