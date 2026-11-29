"""
Pixel-parity of harvested SPAE drawing code vs the IMMUTABLE baseline missions/STRATA-MEDIA-002/tools/cartoon.py.
The baseline module is imported read-only (never modified). Both draw into separate CPU skia surfaces with identical
inputs; the RGBA arrays must be bit-identical (max abs diff 0).
Run:  cd engines/spae && python -m pytest -q tests/test_parity.py
"""
import json, os, sys
import numpy as np
import pytest

HERE = os.path.dirname(__file__)
ENGINE = os.path.abspath(os.path.join(HERE, ".."))
BASE_TOOLS = os.path.abspath(os.path.join(ENGINE, "..", "..", "missions", "STRATA-MEDIA-002", "tools"))
sys.path.insert(0, ENGINE)
from spae.gfx.backend import skia          # noqa: E402  (loads GL libs before baseline import)
sys.path.insert(0, BASE_TOOLS)
import cartoon as B                        # noqa: E402
from spae.rig.character import Character  # noqa: E402
from spae.props import library as L        # noqa: E402

SPEC = json.load(open(os.path.join(ENGINE, "examples", "second_cup", "characters", "protagonist.json")))
W, H = 1920, 1080


def surf():
    s = skia.Surface(W, H); s.getCanvas().clear(skia.ColorWHITE); return s


def arr(s):
    return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.int16)


def F(**kw):
    f = dict(look=(0.0, 0.0), happy=0.0, blink=0.0, brow=0.0, smile=0.0, slump=0.0, tilt=0.0); f.update(kw); return f


FACES = [F(), F(smile=0.8, happy=1.0, tilt=6, look=(0.6, -0.4)), F(brow=-0.7, smile=-0.5, slump=1.0, tilt=-10, blink=0.6),
         F(brow=0.5, blink=1.0, look=(-1, 1))]
POSES = [((860, 715), ((1000, 560), None, 0, 0), ((900, 640), None, 0, 0), False),
         ((900, 760), ((1080, 470), "mug1", -10, 0.8), ((960, 600), "teapot", 70, 0), True),
         ((820, 715), ((800, 566), "mug2", 0, 1.0), ((780, 640), None, 0, 0), False)]
MUGS = {"mug1": B.PAL["mug1"], "mug2": B.PAL["mug2"]}


def spae_prop(c, prop, x, y, ang, t):
    pid, steam = prop
    if pid == "teapot":
        L.draw(c, "teapot", x, y, ang, t)
    else:
        L.draw(c, "mug", x, y, ang, t, color=MUGS[pid], steam_amount=steam)


@pytest.mark.parametrize("fi", range(len(FACES)))
@pytest.mark.parametrize("pi", range(len(POSES)))
@pytest.mark.parametrize("t", [0.0, 2.37, 11.9])
def test_character_parity(fi, pi, t):
    root, near, far, legs = POSES[pi]
    f = FACES[fi]
    a = surf(); B.draw_character(a.getCanvas(), root, f, t, near, far, legs=legs, warm_side=0.4 if pi == 1 else 0.0)
    b = surf(); ch = Character(SPEC)
    cv = lambda h: dict(target=h[0], prop=(h[1], h[3]) if h[1] else None, angle=h[2])
    ch.draw(b.getCanvas(), root, f, t, cv(near), cv(far), legs=legs, warm_side=0.4 if pi == 1 else 0.0, draw_prop=spae_prop)
    d = np.abs(arr(a) - arr(b)).max()
    assert d == 0, f"max pixel diff {d}"


@pytest.mark.parametrize("t", [0.0, 3.3])
def test_props_parity(t):
    a = surf(); c = a.getCanvas()
    B.draw_mug(c, 300, 300, -20, B.PAL["mug1"], 0.9, t); B.draw_teapot(c, 700, 400, 60)
    B.draw_plant(c, 1400, 900, 0.7, 0.3, 0.5, t); B.draw_plant(c, 1000, 900, 1.0, 0.0, 1.0, t)
    b = surf(); c = b.getCanvas()
    L.draw(c, "mug", 300, 300, -20, t, color=B.PAL["mug1"], steam_amount=0.9); L.draw(c, "teapot", 700, 400, 60, t)
    L.draw(c, "plant", 1400, 900, 0, t, growth=0.7, droop=0.3, bloom=0.5); L.draw(c, "plant", 1000, 900, 0, t, growth=1.0, droop=0.0, bloom=1.0)
    d = np.abs(arr(a) - arr(b)).max()
    assert d == 0, f"max pixel diff {d}"


# ----------------------------------------------------------------------------- whole-frame scene parity
# The second_cup example (generated from story.py by examples/second_cup/port_from_baseline.py) rendered through the
# full SPAE stack (timeline -> scene -> rig -> props -> env -> lighting -> crossfade) vs baseline cartoon.scene_rgb().
# Exact for every frame without the neighbour; the neighbour and end-card are documented re-expressions (measured, not asserted).
EXACT_FRAMES = [15, 90, 135, 240, 360, 420, 510, 600, 701, 750, 837, 930, 1035, 1155, 1230, 1350, 1440, 1500, 1554, 1566, 1590, 1620]   # frame indices @30 fps
_R = {}


def renderer():
    if "r" not in _R:
        from spae.pipeline.render import Renderer
        _R["r"] = Renderer(os.path.join(ENGINE, "examples", "second_cup", "timeline.json"))
    return _R["r"]


@pytest.mark.parametrize("fi", EXACT_FRAMES)
def test_scene_parity_exact(fi):
    t = fi / 30
    d = np.abs(B.scene_rgb(t) - renderer().picture(t)).max()
    assert d == 0, f"t={t}: max pixel diff {d}"


def test_reexpressed_segments_are_bounded():
    """Neighbour segment differs by design; keep the difference local (< 6 % of pixels changed by > 2 levels)."""
    for t in (55.5, 57.0, 60.0):
        d = np.abs(B.scene_rgb(t) - renderer().picture(t)).max(axis=2)
        assert (d > 2).mean() < 0.06
