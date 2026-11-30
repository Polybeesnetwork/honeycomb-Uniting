"""
Locomotion + aiming (v0.2).

Walk cycle (procedural Character rig)
  The gait PHASE is locked to the distance the root has travelled (phase = distance / stride length), so a planted
  foot never slides regardless of the root keyframe easing. When the root stops, `amount` eases to 0 and the
  feet settle back to the stance pose. Each leg is a 2-bone IK chain (hip -> knee -> ankle) solved with the same
  analytic solver as the arms (spae.rig.character.ik).

Gaits for SVG mascots (puppets without leg bones)
  hop   whole-body bounce |sin| with squash on landing (tiger)
  fly   gentle bob + forward tilt with speed (bee)
  walk  small alternating sway + bob (any upright mascot)

Aiming (object interaction)
  aim_rotation() = single-bone IK: rotate a rig part about its pivot so that a part-bound anchor (e.g. the
  tiger's pointer_tip on arm_r) points at a world target (a point or another prop's position).
"""
import math
from ..anim.keyframes import clamp


def gait_state(pos_fn, t, stride=150.0, dt=1 / 30, speed_full=120.0, start=0.0):
    """pos_fn(t) -> (x, y). Returns (phase, amount, direction): phase in cycles (distance-locked), amount 0..1
    (current speed / speed_full, eased), direction +1/-1 of horizontal motion."""
    # distance travelled along the root path since `start`, integrated at frame resolution (exact at frames)
    dist, prev, tt = 0.0, pos_fn(start), start
    while tt < t - 1e-9:
        tt = min(t, tt + dt)
        cur = pos_fn(tt)
        dist += math.hypot(cur[0] - prev[0], cur[1] - prev[1])
        prev = cur
    x0, y0 = pos_fn(t - dt)
    x1, y1 = pos_fn(t + dt)
    speed = math.hypot(x1 - x0, y1 - y0) / (2 * dt)
    amount = clamp(speed / speed_full, 0.0, 1.0)
    amount = amount * amount * (3 - 2 * amount)
    return dist / (2 * stride), amount, (1 if x1 >= x0 else -1)


def leg_targets(hip, phase, amount, leg_len, stride=150.0, lift=36.0, spread=40.0):
    """Ankle targets for the two legs (near, far) of a walking character facing +x.
    Stance phase (half the cycle) moves the foot backwards linearly at ground level; swing phase moves it
    forwards on a raised arc."""
    hx, hy = hip
    out = []
    for k, off in ((0, 0.0), (1, 0.5)):
        p = (phase + off) % 1.0
        if p < 0.5:                                # stance: foot on the ground, moving back
            u = p / 0.5
            fx = stride / 2 * (1 - 2 * u)
            fy = 0.0
        else:                                      # swing: forward, lifted
            u = (p - 0.5) / 0.5
            fx = -stride / 2 + stride * (0.5 - 0.5 * math.cos(math.pi * u))
            fy = -lift * math.sin(math.pi * u)
        base_x = (-spread / 2 if k else spread / 2)
        out.append((hx + base_x + fx * amount, hy + leg_len + fy * amount))
    return out


def body_bob(phase, amount, amp=7.0):
    """Vertical bob (two bumps per cycle: highest at mid-stance)."""
    return -amp * amount * abs(math.cos(2 * math.pi * phase))


def mascot_gait(kind, phase, amount, height=1.0):
    """-> dict(dy, rotate, sx, sy) for an SVG mascot, all scaled by amount (and `height` px per unit)."""
    if amount <= 0 or kind in (None, "none"):
        return dict(dy=0.0, rotate=0.0, sx=1.0, sy=1.0)
    if kind == "hop":
        s = abs(math.sin(math.pi * phase * 2))           # one hop per half-cycle
        land = max(0.0, 1 - s / 0.25) if s < 0.25 else 0.0
        return dict(dy=-60 * height * s * amount, rotate=4 * math.sin(2 * math.pi * phase) * amount,
                    sx=1 + 0.08 * land * amount, sy=1 - 0.1 * land * amount)
    if kind == "fly":
        return dict(dy=-14 * height * math.sin(2 * math.pi * phase * 2) * amount, rotate=-10 * amount,
                    sx=1.0, sy=1.0)
    if kind == "walk":
        return dict(dy=-10 * height * abs(math.sin(2 * math.pi * phase)) * amount,
                    rotate=5 * math.sin(2 * math.pi * phase) * amount, sx=1.0, sy=1.0)
    raise ValueError(f"unknown gait '{kind}' (hop, fly, walk)")


def aim_rotation(pivot_w, tip_w, target_w, limit=(-150, 150)):
    """Degrees to rotate a bone about pivot_w so that tip_w points at target_w (single-bone IK)."""
    a0 = math.atan2(tip_w[1] - pivot_w[1], tip_w[0] - pivot_w[0])
    a1 = math.atan2(target_w[1] - pivot_w[1], target_w[0] - pivot_w[0])
    d = math.degrees(a1 - a0)
    d = (d + 180) % 360 - 180
    return clamp(d, *limit)


def leg_ik(hx, hy, tx, ty, l1, l2):
    """2-bone leg IK with the knee bending FORWARD (+x; the caller mirrors left-facing characters)."""
    dx, dy = tx - hx, ty - hy
    d = max(1e-3, min(math.hypot(dx, dy), l1 + l2 - 0.5))
    a = math.atan2(dy, dx)
    b = math.acos(max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
    knee = max(((hx + l1 * math.cos(a + s * b), hy + l1 * math.sin(a + s * b)) for s in (1, -1)), key=lambda k: k[0])
    return knee, (hx + math.cos(a) * d, hy + math.sin(a) * d)
