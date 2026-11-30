"""
Shared helpers for the SPAE v0.2 BIJAK demo timelines.

The builders (make_*.py) only WRITE the editable JSON sources (timeline.json + scenes/*.json); the engine reads
the JSON. Edit the JSON directly, or edit a builder and re-run it. Both are kept in the repo.
"""
import json, os

ASSET_DIR = "../../assets/bijak"
SHA = {
    "lebah_bijak": "87e977c8515ab478a29a44a07dcae030ce1f391638e3ff5be53392bd5c3bcf13",
    "tiger_bijak": "975b09456c65b9c7eda567cbaaaa6d4c383be1b57ab0989f19fc3000518e487a",
    "epal": "067a55fd22f66b241df6aa340af612ebc3edac9ad365b2020835a800c5c65421",
    "bola": "15862b3c58b1f04351b2ce1070a5adbeb47bda45e367f1deb441ed45e38827f4",
    "buku": "af09fdecac1e3314614ed9d5709453c41f753ed7c1992d9fd9b539de37c13738",
    "pensel": "1adcf04ba818e55c0ecd4136d46919b0464509a62111bbeecaa676e7607e2e75",
}
AUTH = ("client-provided BIJAK artwork (Polybeesnetwork, COL-11-BIJAK-FIRSTSTEP-001); no licence file found - "
        "ownership/licence confirmation required before public release (see assets/bijak/PROVENANCE.json)")
PAL = dict(blue="#1768AD", orange="#D97119", emerald="#087D63", purple="#7051A3", yellow="#F2C94C", navy="#17324B")


def assets(*names):
    out = {}
    for n in names:
        a = {"file": f"{ASSET_DIR}/{n}.svg", "sha256": SHA[n], "licence": "unconfirmed (client artwork)",
             "source": "Polybeesnetwork/honeycomb-Uniting@ad7fd0bb bijak_firststep", "authorization": AUTH}
        if n in ("lebah_bijak", "tiger_bijak"):
            a["rig"] = f"{ASSET_DIR}/rigs/{n}.rig.json"
        out[n] = a
    return out


def i18n(en, ms):
    return {"i18n": {"en": en, "ms": ms}}


def pop_keys(at, dur=0.35, lead=0.05):
    return [[f"{at}-{lead}", 0], [f"{at}+{dur}", 1]]


def write(folder, timeline, scenes):
    os.makedirs(os.path.join(folder, "scenes"), exist_ok=True)
    for name, spec in scenes.items():
        json.dump(spec, open(os.path.join(folder, "scenes", f"{name}.json"), "w"), indent=1, ensure_ascii=False)
    json.dump(timeline, open(os.path.join(folder, "timeline.json"), "w"), indent=1, ensure_ascii=False)
    print("wrote", folder)


def standard_overlays(title, subtitle, end_text, labels, end_props=()):
    return {
        "captions": {"font": "Andika-Bold", "size": 50, "accent": PAL["yellow"], "sequential": True},
        "watermark": {"text": "BIJAK · SPAE v0.2 demo", "opacity": 0.58, "size": 23},
        "title": {"text": title, "start": 0.3, "end": 3.0, "at": [820, 250], "font": "Andika-Bold", "size": 92,
                  "color": PAL["navy"], "subtitle": subtitle, "subtitle_font": "Andika-Bold", "subtitle_size": 42,
                  "subtitle_color": PAL["orange"], "shadow": 0.15},
        "labels": labels,
        "end_card": {"text": end_text, "start": None, "fade_in": 0.8, "font": "Andika-Bold", "emphasis_font": "Andika-Regular",
                     "size": 58, "background": [PAL["blue"], PAL["navy"]], "text_y": 640,
                     "illustration": {"scale": 1.0, "props": list(end_props)}},
    }


def standard_audio(progression, foley, accents=(), seed=21):
    return {
        "music": {"seed": seed, "progression": progression, "accents": list(accents)},
        "foley": foley, "foley_seed": 2026,
        "levels": {"voice": 0.95, "music": 0.36, "foley": 0.4}, "duck_db": 10,
        "master": {"lufs": -14.0, "tp_max": -1.5},
    }
