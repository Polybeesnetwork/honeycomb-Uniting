"""
THE SECOND CUP — story timeline (pure Python, shared by the renderer and the audio builder).

Every animated quantity is a function of time t (seconds), driven by eased keyframes.
World coordinates: 1920x1080, y down. Character faces right (profile).
"""
import math

FPS, W, H = 30, 1920, 1080
CT = 715                      # kitchen counter-top y
T_END = 73.4
EC0 = 62.4                    # end-card start
EC_FADE_IN, EC_FADE_OUT = 1.0, 0.9
HALL_CUT, XF = 52.0, 0.8      # kitchen -> hallway cross-dissolve centre / length
VO_AT = {"n1": 17.0, "n2": 35.4, "n3": 56.4}
VO_TEXT = {
    "n1": "Some habits outlive the love that made them.",
    "n2": "Maybe what we kept for them, can help something new to grow.",
    "n3": "Be patient with yourself. One small step at a time.",
}
CUES = [("n1", "Some habits outlive the love that made them."),
        ("n2", "Maybe what we kept for them,"), ("n2", "can help something new to grow."),
        ("n3", "Be patient with yourself."), ("n3", "One small step at a time.")]
END_TEXT = ("If you feel hopeless or think about harming yourself, please reach out to a trusted "
            "person or a local crisis helpline. You deserve support.")
KEY_WORDS = {"habits", "love", "grow", "patient", "step"}

# beats (for documentation / QA)
BEATS = [("Habit", 0.0, 14.5), ("Weight", 14.5, 28.0), ("Turn", 28.0, 33.8), ("Small act", 33.8, 41.5),
         ("Change", 41.5, 52.0), ("Reaching out", 52.0, 62.4), ("End card", 62.4, T_END)]


# ----------------------------------------------------------------------------- easing / keyframes
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(u):
    u = clamp(u)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def lerp(a, b, u):
    if isinstance(a, tuple):
        return tuple(x + (y - x) * u for x, y in zip(a, b))
    return a + (b - a) * u


def K(t, keys, fn=ease):
    """Piecewise eased keyframes [(t, value), ...]; holds outside the range."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if t <= tb:
            return lerp(va, vb, fn((t - ta) / (tb - ta)) if tb > ta else 1.0)
    return keys[-1][1]


def pulse(t, t0, t1, edge=0.15):
    """0->1->0 window with soft edges."""
    return clamp((t - t0) / edge) * clamp((t1 - t) / edge)


def rot(p, deg):
    a = math.radians(deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


# ----------------------------------------------------------------------------- props geometry
TEAPOT_TIP = (140, -32)        # spout tip, relative to handle grip
MUG_RIM_R = (66, -34)          # right rim corner, relative to handle grip
MUG_CX = 37                    # mug body centre x offset from grip


def grip_for_tip(tip_world, tip_local, deg):
    r = rot(tip_local, deg)
    return (tip_world[0] - r[0], tip_world[1] - r[1])


TP_REST = (860, CT - 42)                       # teapot handle grip when resting
C1_REST = (1060 - MUG_CX, CT - 30)             # terracotta mug (hers)
C2_REST = (1150 - MUG_CX, CT - 30)             # blue mug (the "second cup")
C2_NEAR_POT = (1250, CT - 30)
POT_X = 1420
P1 = grip_for_tip((1060, 626), TEAPOT_TIP, 50)
P2 = grip_for_tip((1150, 626), TEAPOT_TIP, 50)
POUR_PLANT = grip_for_tip((POT_X - 6, 604), MUG_RIM_R, 80)
SIP = (800, 566)        # cradles the mug under her chin (steam rises past the face)
CHEST = (848, 600)


# ----------------------------------------------------------------------------- kitchen channels
def k_root(t):
    x = K(t, [(0, 760), (33.8, 760), (35.3, 1110)])
    bob = 0.0
    if 33.8 < t < 35.3:
        bob = -7 * abs(math.sin(math.pi * (t - 33.8) / 0.375))
    return (x, 860 + bob)


def rest_near(t):
    r = k_root(t)
    return (r[0] + 150, 712)


def k_near(t):
    """Near-hand target (world) and the prop it holds: (pos, prop, angle)."""
    rn = rest_near(t)
    if t < 13.0:
        pos = K(t, [(0, rn), (1.5, rn), (2.5, TP_REST), (3.5, P1), (5.9, P1), (6.8, P2), (8.9, P2),
                    (9.9, TP_REST), (10.8, rn)])
        ang = K(t, [(3.5, 0), (3.9, 50), (5.5, 50), (5.9, 0), (6.8, 0), (7.2, 50), (8.5, 50), (8.9, 0)])
        prop = "teapot" if 2.5 <= t < 9.9 else None
        return pos, prop, ang
    if t < 23.5:
        pos = K(t, [(13.8, rn), (15.0, C1_REST), (16.2, SIP), (18.2, SIP), (19.0, CHEST), (21.3, CHEST),
                    (22.2, C1_REST), (23.0, rn)])
        ang = K(t, [(16.2, 0), (16.6, -6), (17.6, -6), (18.0, 0)])
        prop = "mug1" if 15.0 <= t < 22.2 else None
        return pos, prop, ang
    if t < 34.0:
        return rn, None, 0
    if t < 42.0:
        pos = K(t, [(35.3, rest_near(35.3)), (36.0, C2_REST), (37.0, POUR_PLANT), (39.8, POUR_PLANT),
                    (40.8, C2_NEAR_POT), (41.5, rest_near(41.5))])
        if t < 35.3:
            pos = rn
        ang = K(t, [(37.0, 0), (37.4, 80), (39.4, 80), (39.8, 0)])
        prop = "mug2" if 36.0 <= t < 40.8 else None
        return pos, prop, ang
    return rn, None, 0


def k_far(t):
    r = k_root(t)
    return (r[0] + 104, 716)


TL0, TL1 = 22.6, 28.0          # time-lapse 1 ("days pass")


def k_tod(t):
    """Time of day: 0 night .. 0.55 morning .. 1 bright day."""
    if t < TL0:
        return 0.0
    if t < TL1:
        ph = (t - TL0) / (TL1 - TL0) * 2.6
        return 0.5 - 0.5 * math.cos(2 * math.pi * ph)
    return K(t, [(TL1, 0.5 - 0.5 * math.cos(2 * math.pi * 2.6)), (29.2, 0.55), (41.0, 0.55), (48.0, 1.0)])


def k_rain(t):
    if t < TL0:
        return 1.0
    if t < TL1:
        return clamp(1 - 1.6 * k_tod(t))
    return K(t, [(TL1, clamp(1 - 1.6 * k_tod(TL1))), (28.6, 0.0)])


def k_lamp(t):
    if t < TL0:
        return 1.0
    if t < TL1:
        return clamp(1.2 - 1.4 * k_tod(t))
    return K(t, [(TL1, 0.0), (28.3, 0.0)])


def k_plant(t):
    """(growth, droop, bloom)"""
    g = K(t, [(0, 0.45), (41.0, 0.45), (49.0, 1.0)])
    d = K(t, [(0, 0.12), (TL0, 0.12), (TL1, 1.0), (38.4, 1.0), (43.0, 0.0)])
    b = K(t, [(47.5, 0.0), (49.6, 1.0)])
    return g, d, b


def k_steam(t):
    s1 = K(t, [(4.4, 0.0), (5.2, 1.0), (19.0, 1.0), (22.5, 0.0)])
    s2 = K(t, [(7.6, 0.0), (8.4, 1.0), (15.5, 1.0), (21.5, 0.0)])
    return s1, s2


def tl_pose(t):
    """Jump-cut pose changes during the time-lapse (one per half day)."""
    seq = [14, 4, 17, 7, 12, 3, 15]
    i = int((t - TL0) / ((TL1 - TL0) / len(seq)))
    i = max(0, min(len(seq) - 1, i))
    return seq[i]


def k_face(t):
    """dict: tilt (deg, + = nod down), look (dx,dy), brow (-1 sad..+1 lifted), smile (-1..1),
    slump (0..1), blink (0..1), happy (0..1 eye-smile)"""
    tilt = K(t, [(0, 6), (10.8, 6), (11.6, 15), (14.5, 15), (16.0, -5), (19.0, -5), (20.0, 3), (22.4, 3)])
    if TL0 <= t < TL1:
        tilt = tl_pose(t)
    elif t >= TL1:
        tilt = K(t, [(TL1, 10), (29.5, 10), (30.6, 1), (33.8, 1), (35.3, 4), (37.0, 13), (40.5, 13),
                     (42.0, 8), (46.5, 2), (49.0, -5)])
    look = K(t, [(0, (1, 0.4)), (10.8, (1, 0.4)), (11.6, (1, 0.8)), (14.5, (1, 0.8)), (16.0, (1, -0.3)),
                 (22.0, (1, -0.2)), (29.5, (0.6, 0.3)), (30.6, (1, 0.1)), (36.5, (1, 0.7)), (41.0, (1, 0.6)),
                 (46.0, (1, 0.0)), (49.0, (1, -0.3))])
    brow = K(t, [(0, 0.0), (12.0, 0.0), (13.2, -1.0), (16.0, -0.7), (19.0, -0.85), (29.8, -0.85),
                 (31.2, 0.6), (33.5, 0.3), (40.0, 0.2), (45.0, 0.4)])
    smile = K(t, [(0, 0.05), (12.0, 0.05), (13.2, -0.55), (16.0, -0.4), (30.0, -0.45), (31.6, -0.1),
                  (38.0, 0.05), (41.5, 0.15), (49.0, 0.8)])
    slump = K(t, [(0, 0.15), (12.0, 0.15), (13.3, 1.0), (29.5, 1.0), (31.6, 0.6), (41.5, 0.6), (48.0, 0.05)])
    blink = blink_track(t, extra=[(11.85, 0.45), (30.85, 0.18)])
    happy = pulse(t, 49.3, 50.8, 0.25)
    return dict(tilt=tilt, look=look, brow=brow, smile=smile, slump=slump, blink=blink, happy=happy)


def blink_track(t, extra=()):
    """Natural blinks every ~3.3-4.6 s (deterministic) + explicit slow blinks [(t0, dur)]."""
    v = 0.0
    times = [1.9 + 3.9 * i + 0.7 * math.sin(i * 1.7) for i in range(40)]
    for b in times:
        if b <= t < b + 0.16:
            v = max(v, math.sin(math.pi * (t - b) / 0.16))
    for b, d in extra:
        if b <= t < b + d:
            v = max(v, math.sin(math.pi * (t - b) / d) ** 0.5)
    return v


def k_cam(t):
    """(zoom, centre_x, centre_y) for the kitchen camera."""
    z = K(t, [(0, 1.0), (10.5, 1.0), (13.6, 1.24), (14.6, 1.24), (16.8, 1.0), (29.5, 1.0), (33.0, 1.08),
              (35.0, 1.0), (42.0, 1.0), (50.5, 1.12)])
    cx = K(t, [(0, 960), (10.5, 960), (13.6, 820), (14.6, 820), (16.8, 960), (29.5, 960), (33.0, 1100),
               (35.0, 960), (42.0, 960), (50.5, 1260)])
    cy = K(t, [(0, 540), (10.5, 540), (13.6, 470), (14.6, 470), (16.8, 540), (42.0, 540), (50.5, 560)])
    return z, cx, cy


# ----------------------------------------------------------------------------- hallway channels
H_ROOT = (900, 760)


def h_root(t):
    lean = 9 * (pulse(t, 52.65, 52.95, 0.12) + pulse(t, 53.05, 53.35, 0.12))
    return (H_ROOT[0] + lean, H_ROOT[1])


def h_hands(t):
    """near (pos, prop), far (pos, prop), neighbour hand (pos or None, holding_mug)"""
    near = K(t, [(52.0, (1012, 598)), (55.8, (1012, 598)), (56.9, (1150, 574)), (57.25, (1150, 574)),
                 (58.2, (994, 616))])
    far = (990, 612)
    near_prop = "mug2" if t < 57.25 else None
    nb = None
    if t >= 55.3:
        nb = K(t, [(55.3, (1330, 566)), (56.9, (1196, 566)), (57.25, (1196, 566)), (58.4, (1300, 574))])
    return (near, near_prop), (far, "mug1"), (nb, t >= 57.25)


def h_door(t):
    return K(t, [(54.0, 0.0), (55.2, 1.0)])


def h_face(t):
    tilt = K(t, [(52.0, 7), (53.8, 7), (54.6, -1), (56.5, 2), (58.4, 6)])
    look = K(t, [(52.0, (1, 0.5)), (53.8, (1, 0.5)), (54.6, (1, -0.1)), (57.0, (1, 0.0))])
    brow = K(t, [(52.0, -0.2), (54.2, -0.2), (54.8, 0.6), (56.5, 0.3)])
    smile = K(t, [(52.0, 0.1), (55.2, 0.15), (56.6, 0.75), (58.5, 0.9)])
    slump = K(t, [(52.0, 0.3), (54.6, 0.1)])
    blink = blink_track(t)
    happy = pulse(t, 58.5, 59.6, 0.25)
    return dict(tilt=tilt, look=look, brow=brow, smile=smile, slump=slump, blink=blink, happy=happy)


def h_cam(t):
    z = K(t, [(52.0, 1.0), (62.4, 1.07)], fn=lambda u: u)
    return z, 1080, 520


def title_alpha(t):
    return clamp((t - 0.6) / 0.7) * clamp((3.8 - t) / 0.7)
