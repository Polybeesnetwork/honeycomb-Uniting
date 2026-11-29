"""
`python -m spae selftest` — engine smoke test that needs no production files:
  * renders every prop, every hair style / outfit, both facings, every expression preset and every set element
  * runs the audio generators (music, every Foley type) and checks determinism
  * --stub-audit: asserts the GL/EGL stub libraries were called ZERO times during all of the above
Exit code 0 = pass.
"""
import hashlib
import numpy as np


def selftest(stub_audit=False):
    from .gfx.backend import skia, BACKEND_INFO, stub_hits
    from .rig.character import Character
    from .rig.expressions import PRESETS
    from .props import library as props
    from .scene import sets
    from .audio.music import score
    from .audio.foley import Foley
    from .text.overlay import font
    fails = []
    s = skia.Surface(1920, 1080); c = s.getCanvas()
    # characters
    for hair in ("bob", "bun", "short", "hijab"):
        for outfit in ("cardigan", "tshirt", "blazer"):
            ch = Character({"id": "t", "hair": {"style": hair}, "outfit": {"top": outfit}, "accessories": ["glasses"] if hair == "short" else []})
            for i, (name, facing) in enumerate([(p, f) for p in PRESETS for f in ("right", "left")]):
                c.clear(skia.ColorWHITE)
                f = ch.face(name, 1.0)
                ch.draw(c, (900, 860), f, 1.0, dict(target=(1050, 600), prop="m"), dict(target=(1000, 620)), legs=True, facing=facing,
                        draw_prop=lambda c_, pid, x, y, a, t: props.draw(c_, "mug", x, y, a, t, steam_amount=1.0))
    # props
    tile = font("Andika-Bold", 84)
    for ptype in props.REGISTRY:
        c.clear(skia.ColorWHITE)
        props.draw(c, ptype, 900, 700, 0, 1.0, **({"font": tile} if ptype == "number_tile" else {}))
    # set elements
    scene = {"elements": [{"type": "window", "rect": [1000, 170, 1720, 690]}]}
    for et, fn in sets.ELEMENTS.items():
        c.clear(skia.ColorWHITE)
        el = {"type": et, "y": 715} if et in ("counter", "counter_front") else {"type": et, "rect": [1000, 170, 1720, 690]} if et == "window" else {"type": et}
        fn(c, el, {"tod": 0.5, "rain": 0.5, "lamp": 1.0, "door": 0.5}, 1.0, scene=scene)
    img = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    if img[..., :3].std() < 1:
        fails.append("render produced a blank image")
    # audio determinism
    a1 = score([[0, "Bm", 0.5, 0.5], [2, "Gmaj7", 1.0, 0.5], [4, "Dadd9", 3.0, 0.4]], 6.0)
    a2 = score([[0, "Bm", 0.5, 0.5], [2, "Gmaj7", 1.0, 0.5], [4, "Dadd9", 3.0, 0.4]], 6.0)
    if not np.array_equal(a1, a2):
        fails.append("music not deterministic")
    fx = Foley(1).render([{"type": t, "t": 0.2 + i * 0.3} for i, t in enumerate(Foley.TYPES)], 8.0)
    if not np.isfinite(fx).all() or np.abs(fx).max() == 0:
        fails.append("foley render invalid")
    h = stub_hits()
    print(f"gl_mode={BACKEND_INFO['gl_mode']} skia={BACKEND_INFO['skia_version']} stub_calls={h}")
    print("music sha256", hashlib.sha256(a1.tobytes()).hexdigest()[:16])
    if stub_audit:
        if BACKEND_INFO["gl_mode"] != "stub":
            print("stub audit: N/A (system GL in use)")
        elif h != 0:
            fails.append(f"stub GL functions were called {h} times")
    print("SELFTEST", "PASS" if not fails else "FAIL: " + "; ".join(fails))
    return 0 if not fails else 1
