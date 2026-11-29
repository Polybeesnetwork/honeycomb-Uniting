"""Unit tests: keyframes, IK, time anchors, schema validation, alignment fallback, SRT helpers, foley determinism."""
import json, math, os, sys, copy
import numpy as np
import pytest

ENGINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ENGINE)
from spae.anim.keyframes import Track, K, EASES, walk_bob, blink_track          # noqa: E402
from spae.rig.character import ik                                               # noqa: E402
from spae.timeline.model import Production, validate, load_json                 # noqa: E402
from spae.audio.align import srt_time, srt_wrap, _proportional, build_cues      # noqa: E402

SC = os.path.join(ENGINE, "examples", "second_cup")
BJ = os.path.join(ENGINE, "examples", "bijak_count_apples")


def test_track_matches_baseline_K():
    keys = [(0, 760), (33.8, 760), (35.3, 1110)]
    tr = Track([list(k) for k in keys])
    for t in np.linspace(-1, 40, 400):
        assert tr(t) == K(t, keys)


def test_track_step_and_strings():
    tr = Track([[0, None], [2.5, "teapot"], [9.9, None]])
    assert tr(2.49) is None and tr(2.5) == "teapot" and tr(9.89) == "teapot" and tr(9.9) is None


def test_track_vector_and_per_key_ease():
    tr = Track([[0, [0, 0]], [1, [10, 20], "linear"]])
    assert tr(0.5) == (5.0, 10.0)


def test_eases_endpoints():
    for name, f in EASES.items():
        assert abs(f(1.0) - 1.0) < 1e-9, name
        if name != "step":
            assert abs(f(0.0)) < 1e-9, name


def test_walk_bob_modifier():
    tr = Track([[0, [0, 860]], [10, [100, 860]]], "linear", add=[{"type": "walk_bob", "start": 0, "end": 10, "index": 1}])
    assert tr(0.1875)[1] == pytest.approx(860 + walk_bob(0.1875, 0, 10))


def test_ik_reach_and_bone_lengths():
    for tx, ty in [(1000, 600), (850, 700), (2000, 0)]:
        (ex, ey), (hx, hy) = ik(800, 560, tx, ty, 148, 142)
        assert math.hypot(ex - 800, ey - 560) == pytest.approx(148, abs=1e-6)
        assert math.hypot(hx - ex, hy - ey) == pytest.approx(142, abs=0.6)
        if math.hypot(tx - 800, ty - 560) < 289:
            assert (hx, hy) == pytest.approx((tx, ty), abs=1e-6)


def test_blink_track_baseline_defaults():
    sys.path.insert(0, os.path.join(ENGINE, "..", "..", "missions", "STRATA-MEDIA-002", "tools"))
    import story as S
    for t in np.arange(0, 73.4, 1 / 30):
        assert blink_track(t, extra=[(11.85, 0.45)]) == S.blink_track(t, extra=[(11.85, 0.45)])


def test_examples_validate():
    for tl in (os.path.join(SC, "timeline.json"), os.path.join(BJ, "timeline.json")):
        Production(tl, strict_anchors=False)


def test_schema_rejects_bad_specs():
    ch = load_json(os.path.join(SC, "characters", "protagonist.json"))
    bad = dict(ch, hair={"style": "mohawk"})
    with pytest.raises(ValueError):
        validate(bad, "CHARACTER_SCHEMA.json")
    tl = load_json(os.path.join(SC, "timeline.json"))
    bad = copy.deepcopy(tl); bad["tracks"][0]["target"] = "nonsense"
    with pytest.raises(ValueError):
        validate(bad, "TIMELINE_SCHEMA.json")
    bad = copy.deepcopy(tl); del bad["output"]["duration"]
    with pytest.raises(ValueError):
        validate(bad, "TIMELINE_SCHEMA.json")


def test_word_anchors():
    p = Production(os.path.join(BJ, "timeline.json"), strict_anchors=False)
    words = {"n1": [{"text": "Let's", "start": 1.0, "end": 1.2}], "n2": [
        {"text": "One.", "start": 5.0, "end": 5.4}, {"text": "Two.", "start": 6.0, "end": 6.4}, {"text": "Three.", "start": 7.0, "end": 7.5},
        {"text": "Three", "start": 8.0, "end": 8.3}, {"text": "apples!", "start": 8.35, "end": 9.0}]}
    p.words = words
    assert p.time("@n2:two") == 6.0
    assert p.time("@n2:three#2") == 8.0
    assert p.time("@n2:three:end+0.1") == pytest.approx(7.6)
    assert p.time("@n2.end") == 9.0
    with pytest.raises(ValueError):
        p.time("@n2:four")
    p.words, p.strict = None, True
    with pytest.raises(ValueError):
        p.time("@n2:two")


def test_srt_helpers():
    assert srt_time(63.0456) == "00:01:03,046"
    w = srt_wrap("Some habits outlive the love that made them.", 42)
    assert all(len(l) <= 42 for l in w.split("\n"))


def test_proportional_alignment_monotonic():
    x = np.zeros(16000 * 3); x[8000:40000] = 0.3 * np.sin(np.arange(32000) * 0.3)
    al = _proportional(x, "Satu. Dua. Tiga.")
    assert [a["w"] for a in al] == ["satu", "dua", "tiga"]
    assert all(a["start"] < a["end"] <= b["start"] for a, b in zip(al, al[1:]))
    assert al[0]["start"] == pytest.approx(0.5, abs=0.02)


def test_foley_deterministic():
    from spae.audio.foley import Foley
    ev = [{"type": t, "t": 0.1 + 0.4 * i} for i, t in enumerate(Foley.TYPES)]
    assert np.array_equal(Foley(3).render(ev, 6.0), Foley(3).render(ev, 6.0))
