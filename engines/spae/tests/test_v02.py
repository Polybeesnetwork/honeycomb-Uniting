"""
SPAE v0.2 tests: regression against v0.1 frames, alignment/G2P, visemes, bilingual localisation, SVG sanitiser
attacks, edu components. Run:  cd engines/spae && python -m pytest -q tests/test_v02.py
Needs ffmpeg on PATH for the audio-dependent tests (tools/setup_env.sh).
"""
import hashlib, json, os, shutil, subprocess, sys
import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, ENGINE)
from spae.gfx.backend import skia                     # noqa: E402

HAVE_FFMPEG = shutil.which(os.environ.get("FFMPEG", "ffmpeg")) is not None
needs_ffmpeg = pytest.mark.skipif(not HAVE_FFMPEG, reason="ffmpeg not on PATH")


# ---------------------------------------------------------------- v0.1 regression
@needs_ffmpeg
def test_v01_frames_unchanged():
    """v0.1 timeline frames must stay bit-identical to SPAE v0.1 @ 9d9510f (raw RGB before the encoder)."""
    fx = json.load(open(os.path.join(HERE, "fixtures", "v01_bijak_frame_sha256.json")))
    tl = os.path.join(ENGINE, fx["timeline"])
    subprocess.run([sys.executable, "-m", "spae", "audio", tl], cwd=ENGINE, check=True, capture_output=True)
    from spae.pipeline.render import Renderer
    r = Renderer(tl)
    bad = {n: h for n, h in fx["frames"].items() if hashlib.sha256(r.frame(int(n))).hexdigest() != h}
    assert not bad, f"{len(bad)}/{len(fx['frames'])} v0.1 frames changed: {sorted(bad, key=int)}"


# ---------------------------------------------------------------- language / alignment
def test_g2p_ms_rules():
    from spae.audio.lang import g2p_ms
    assert g2p_ms("satu") == ["S", "AA", "T", "UW"]
    assert g2p_ms("kawan-kawan") == ["K", "AA", "W", "AA", "N"] * 2
    assert g2p_ms("nyanyi") == ["N", "Y", "AA", "N", "Y", "IY"]
    assert g2p_ms("bunga") == ["B", "UW", "NG", "AH"]          # ng digraph, reduced final a
    assert g2p_ms("syabas")[0] == "SH"
    assert g2p_ms("epal")[0] == "EH" and g2p_ms("empat")[0] == "AH"   # taling exception vs pepet default
    assert g2p_ms("pantai")[-1] == "AY" and g2p_ms("air") == ["AA", "IY", "R"]
    assert g2p_ms("bijak")[-1] == "AA"                          # final k = glottal stop, omitted


def test_viseme_mapping_complete():
    from spae.audio.lang import PHONE_VISEME, VISEME_SHAPES
    from pocketsphinx import get_model_path
    cmu = set()
    for line in open(os.path.join(get_model_path(), "en-us", "cmudict-en-us.dict")):
        cmu.update(line.split()[1:])
    missing = sorted(p for p in cmu if p not in PHONE_VISEME)
    assert not missing, f"phones without viseme: {missing}"
    assert set(PHONE_VISEME.values()) <= set(VISEME_SHAPES)


@needs_ffmpeg
@pytest.mark.parametrize("lang,clip", [("en", "en_n1"), ("ms", "ms_n1")])
def test_forced_alignment_both_languages(lang, clip):
    """Malay must be force-aligned (pocketsphinx+g2p), not fall back to proportional timing."""
    from spae.audio.align import align
    texts = {"en": "Hello, friends! Let's count apples with Bijak Bee. One, two, three, four, five. Five apples! This is "
                   "the number five. Now, find five on the number line. One, two, three, four, five. Well done!",
             "ms": "Hai, kawan-kawan! Jom kira epal bersama Lebah Bijak. Satu, dua, tiga, empat, lima. Lima biji epal! "
                   "Ini nombor lima. Sekarang, cari lima pada garis nombor. Satu, dua, tiga, empat, lima. Syabas!"}
    al, method, info = align(os.path.join(ENGINE, "examples", "bijak_counting", "vo", f"{clip}.wav"), texts[lang], lang)
    assert method.startswith("pocketsphinx"), method
    assert not info["approximate"]
    assert len(al) == len(texts[lang].split())
    assert all(a["phones"] for a in al)
    starts = [a["start"] for a in al]
    assert starts == sorted(starts)
    if lang == "ms":
        assert method == "pocketsphinx+g2p" and len(info["g2p_words"]) == len(al)


def test_alignment_benchmark_results_recorded():
    r = json.load(open(os.path.join(ENGINE, "benchmarks", "alignment", "results.json")))
    assert "NOT human-annotated" in r["reference"]
    ms = r["languages"]["ms"]["aligners"]
    assert ms["pocketsphinx"]["onset"]["median_ms"] < ms["proportional_v01"]["onset"]["median_ms"]


# ---------------------------------------------------------------- visemes
def test_viseme_track_and_blend():
    from spae.rig.mouth import viseme_track, shape_at, is_speaking
    words = [{"phones": [["M", 1.0, 1.08], ["AA", 1.08, 1.25], ["P", 1.25, 1.3]]},
             {"phones": [["OW", 1.6, 1.8]]}]
    tr = viseme_track(words)
    assert [v for _, _, v in tr] == ["MBP", "AI", "MBP", "rest", "O"]
    assert shape_at(tr, 0.5)["open"] == 0.0
    assert shape_at(tr, 1.04)["closed"] > 0.5                 # lips closed on M
    mid = shape_at(tr, 1.2)
    assert mid["open"] > 0.9 and is_speaking(mid)
    assert 0 < shape_at(tr, 1.11)["open"] < 1.0               # cross-fade, no snapping


def test_svg_viseme_replaces_mouth_only_while_speaking():
    from spae.svg import registry
    from spae.rig.mouth import shape_at
    a = registry.register("tiger_t", os.path.join(ENGINE, "assets", "bijak", "tiger_bijak.svg"),
                          rig=os.path.join(ENGINE, "assets", "bijak", "rigs", "tiger_bijak.rig.json"))

    def img(sh):
        s = skia.Surface(320, 320); c = s.getCanvas(); c.clear(skia.ColorWHITE)
        a.draw(c, 160, 160, mouth_shape=sh)
        return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    base, rest = img(None), img(shape_at([], 0))
    assert (base == rest).all(), "at rest the original artwork mouth must be drawn untouched"
    opened = img(shape_at([(0, 1, "AI")], 0.5))
    diff = np.argwhere((opened != base).any(-1))
    assert len(diff) > 50
    y0, x0 = diff.min(0); y1, x1 = diff.max(0)
    assert 120 < (y0 + y1) / 2 < 200 and 120 < (x0 + x1) / 2 < 200, "only the mouth region may change"


# ---------------------------------------------------------------- bilingual
def test_localize_i18n_and_variants():
    from spae.timeline.model import localize
    doc = {"title": {"i18n": {"en": "Count", "ms": "Kira"}},
           "narration": [{"id": "n1", "at": 1.0, "variants": {"en": {"file": "en.wav", "text": "One."},
                                                            "ms": {"file": "ms.wav", "text": "Satu."}}}]}
    ms = localize(doc, "ms", ["en", "ms"])
    assert ms["title"] == "Kira" and ms["narration"][0]["text"] == "Satu." and ms["narration"][0]["language"] == "ms"
    with pytest.raises(ValueError):
        localize({"t": {"i18n": {"en": "x"}}}, "en", ["en", "ms"])


def test_auto_cues_split():
    from spae.audio.align import auto_cue_texts

    class P:
        narr = {"n1": {"text": "Hello, friends! Let's count apples with Bijak Bee. One, two, three, four, five, six, seven, "
                               "eight, nine, ten, eleven, twelve."}}
    cues = auto_cue_texts(P, max_chars=40)
    assert " ".join(c for _, c in cues) == P.narr["n1"]["text"]
    assert all(len(c) <= 40 for _, c in cues)


# ---------------------------------------------------------------- SVG sanitiser attacks
ATTACKS = {
    "script": '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script><rect width="10" height="10"/></svg>',
    "onload": '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect width="10" height="10" onclick="x()"/></svg>',
    "javascript_href": '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
                       '<a xlink:href="javascript:alert(1)"><rect width="10" height="10"/></a></svg>',
    "external_image": '<svg xmlns="http://www.w3.org/2000/svg"><image href="http://evil.example/x.png" width="5" height="5"/>'
                      '<rect width="10" height="10"/></svg>',
    "external_use": '<svg xmlns="http://www.w3.org/2000/svg"><use href="http://evil.example/a.svg#x"/><rect width="10" height="10"/></svg>',
    "foreign_object": '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><iframe src="http://evil"/></foreignObject>'
                      '<rect width="10" height="10"/></svg>',
    "css_import": '<svg xmlns="http://www.w3.org/2000/svg"><style>@import url(http://evil/x.css);</style>'
                  '<rect width="10" height="10" style="fill:url(http://evil/p)"/></svg>',
}


@pytest.mark.parametrize("name", sorted(ATTACKS))
def test_sanitizer_strips_attack(name):
    import xml.etree.ElementTree as ET
    from spae.svg.sanitize import sanitize
    root, report = sanitize(ATTACKS[name].encode())
    s = ET.tostring(root, encoding="unicode")
    low = s.lower()
    for bad in ("<script", "onload", "onclick", "javascript:", "http://evil", "foreignobject", "@import"):
        assert bad not in low, f"{name}: '{bad}' survived: {s}"
    assert "<rect" in s or "rect" in low, "harmless content must survive"


@pytest.mark.parametrize("fixture", ["xxe.svg", "entity_bomb.svg"])
def test_sanitizer_rejects_entities(fixture):
    from spae.svg.sanitize import sanitize, SVGSecurityError
    data = open(os.path.join(HERE, "svg_fixtures", fixture), "rb").read()
    with pytest.raises(SVGSecurityError):
        sanitize(data)


def test_bijak_svgs_unmodified():
    prov = json.load(open(os.path.join(ENGINE, "assets", "bijak", "PROVENANCE.json")))
    items = [dict(v, file=k) for k, v in prov["files"].items()]
    assert len(items) == 6
    for it in items:
        p = os.path.join(ENGINE, "assets", "bijak", os.path.basename(it["file"]))
        assert hashlib.sha256(open(p, "rb").read()).hexdigest() == it["sha256"], it["file"]


# ---------------------------------------------------------------- edu components
EDU_CASES = [
    ("number_line", dict(start=0, end=10, highlight=[5], jumps=5.0, marker=5, reveal=1.0)),
    ("dot_array", dict(rows=2, cols=5, reveal=10)),
    ("counting_group", dict(count=5, reveal=5)),
    ("multiplication_array", dict(rows=3, cols=4)),
    ("fraction_circle", dict(denominator=4, shaded=3)),
    ("fraction_bar", dict(denominator=2, shaded=1)),
    ("bar_model", dict(bars=[{"label": "A", "parts": [[3, "#1768AD", "3"], [2, "#D97119", "2"]]}])),
    ("shape", dict(kind="triangle", label="segi tiga")),
    ("ruler", dict(length_cm=15, measure=10)),
    ("equation", dict(tokens=["3", "+", "2", "=", "5"])),
    ("plant_growth", dict(growth=0.8)),
    ("sun", dict()), ("droplets", dict(amount=1.0)), ("arrow", dict(dx=200, draw=1.0)),
    ("callout", dict(text="Lima!", reveal=1.0)), ("highlight_ring", dict(radius=60)),
]


@pytest.mark.parametrize("kind,params", EDU_CASES, ids=[k for k, _ in EDU_CASES])
def test_edu_component_draws(kind, params):
    from spae.props import library as L
    assert kind in L.REGISTRY
    s = skia.Surface(800, 600); c = s.getCanvas(); c.clear(skia.ColorWHITE)
    L.draw(c, kind, 400, 300, 0.0, 2.0, **params)
    a = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    assert (a[..., :3] != 255).any(), f"{kind} drew nothing"
