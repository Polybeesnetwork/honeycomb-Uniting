"""Demo 2 - primary fractions (halves, quarters, equivalence), EN + BM, presented by TIGER BIJAK. Writes ../bijak_fractions"""
import os
from common import assets, i18n, write, standard_overlays, standard_audio, PAL

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bijak_fractions")
N = "@n1:$"
marks = {
    "en": dict(fractions="fractions", whole="whole", cut2="cut#1", two_parts="two#1", half1="half#1", cut4="cut#2", four="four",
               quarter1="quarter", three_parts="three#1", shaded="shaded", three_quarters="quarters#1", bars="bars",
               half2="half#2", same="same", two_quarters="quarters#2"),
    "ms": dict(fractions="pecahan", whole="penuh", cut2="potong#1", two_parts="dua#1", half1="perdua#1", cut4="potong#2", four="empat",
               quarter1="perempat#1", three_parts="tiga#1", shaded="berwarna", three_quarters="perempat#2", bars="bar",
               half2="perdua#2", same="sama#3", two_quarters="perempat#3"),
}
text = {
    "en": "Let's learn about fractions. Here is one whole cake. We cut it into two equal parts. Each part is one half. Now we "
          "cut it into four equal parts. Each part is one quarter. Three parts are shaded, so we have three quarters. Look at "
          "the bars. One half is the same as two quarters.",
    "ms": "Jom belajar tentang pecahan. Ini sebiji kek yang penuh. Kita potong kepada dua bahagian yang sama. Setiap bahagian "
          "ialah satu perdua. Sekarang kita potong kepada empat bahagian yang sama. Setiap bahagian ialah satu perempat. Tiga "
          "bahagian berwarna, jadi kita ada tiga perempat. Lihat pada bar ini. Satu perdua sama dengan dua perempat.",
}
CAKE = [1120, 430]
room = {
    "id": "classroom",
    "notes": "Demo 2: fraction circle (cake) cut into halves and quarters, then fraction bars showing 1/2 = 2/4.",
    "elements": [
        {"type": "wall", "colors": ["#EAF2F8", "#D5E5F0"]},
        {"type": "board", "rect": [560, 90, 1860, 790], "kind": "white", "frame": PAL["blue"]},
        {"type": "floor", "y": 940, "color": "#C9A47A"},
    ],
    "props": [
        {"id": "tiger", "type": "svg", "pos": [-320, 700],
         "params": {"asset": "tiger_bijak", "height": 480, "motions": {"tail_sway": 1.0, "blink": 1.0, "nod": 0.6},
                    "talk_from": "tiger", "gait": "hop", "gait_stride": 160, "gait_speed_full": 300,
                    "aim": {"part": "arm_r", "anchor": "pointer_tip", "at": "cake", "limit": [-110, 60], "suppress_motion": "wave"},
                    "aim_amount": 0, "motion_wave": 0}},
        {"id": "cake", "type": "fraction_circle", "pos": CAKE,
         "params": {"denominator": 1, "shaded": 1, "radius": 230, "cut": 1, "color": PAL["orange"], "empty": "#FFF3DC",
                    "label": "1", "label_alpha": 0, "label_size": 84, "appear": 0}},
        {"id": "bar2", "type": "fraction_bar", "pos": [720, 290],
         "params": {"denominator": 2, "shaded": 1, "width": 820, "height": 110, "color": PAL["orange"], "label": "1/2", "appear": 0}},
        {"id": "bar4", "type": "fraction_bar", "pos": [720, 470],
         "params": {"denominator": 4, "shaded": 0, "width": 820, "height": 110, "color": PAL["blue"], "label": "2/4", "appear": 0}},
        {"id": "eq", "type": "equation", "pos": [1130, 680],
         "params": {"tokens": ["1/2", "=", "2/4"], "reveal": 0, "size": 84, "highlight": 1, "highlight_color": PAL["emerald"]}},
    ],
    "camera": {"zoom": 1.0, "center": [960, 540]},
}
step = {"ease": "step"}
tracks = [
    {"target": "prop.tiger.pos", "keys": [[0.2, [-320, 700]], [1.7, [300, 700]]], "ease": "out_quad"},
    {"target": "prop.tiger.motion_wave", "keys": [[1.6, 0], [1.9, 1], [f"{N}whole-0.6", 1], [f"{N}whole-0.3", 0]]},
    {"target": "prop.tiger.aim_amount", "keys": [[f"{N}whole-0.4", 0], [f"{N}whole", 1], [f"{N}three_quarters+1.0", 1],
                                                  [f"{N}bars-0.3", 0], [f"{N}bars+0.2", 0.8], [f"{N}two_quarters+0.8", 0.8],
                                                  [f"{N}two_quarters+1.3", 0]]},
    {"target": "prop.cake.appear", "keys": [[f"{N}whole-0.5", 0], [f"{N}whole", 1], [f"{N}bars-0.5", 1], [f"{N}bars-0.1", 0]],
     "ease": "linear"},
    {"target": "prop.cake.denominator", "keys": [[0, 1], [f"{N}cut2-0.05", 2], [f"{N}cut4-0.05", 4]], **step},
    {"target": "prop.cake.cut", "keys": [[f"{N}cut2-0.05", 0], [f"{N}two_parts+0.3", 1], [f"{N}cut4-0.05", 0],
                                         [f"{N}four+0.4", 1]], "ease": "linear"},
    {"target": "prop.cake.shaded", "keys": [[0, 1], [f"{N}cut2-0.05", 2], [f"{N}half1-0.1", 1], [f"{N}cut4-0.05", 4],
                                            [f"{N}quarter1-0.1", 1], [f"{N}three_parts", 1], [f"{N}shaded+0.3", 3]],
     "ease": "step"},
    {"target": "prop.cake.explode", "keys": [[f"{N}half1-0.2", 0], [f"{N}half1+0.3", 26], [f"{N}cut4-0.3", 26], [f"{N}cut4-0.05", 0],
                                             [f"{N}quarter1-0.2", 0], [f"{N}quarter1+0.3", 22]]},
    {"target": "prop.cake.label", "keys": [[0, "1"], [f"{N}half1-0.1", "1/2"], [f"{N}quarter1-0.1", "1/4"],
                                           [f"{N}three_quarters-0.15", "3/4"]]},
    {"target": "prop.cake.label_alpha", "keys": [[f"{N}whole", 0], [f"{N}whole+0.3", 1], [f"{N}cut2-0.2", 1], [f"{N}cut2", 0],
                                                 [f"{N}half1-0.1", 0], [f"{N}half1+0.2", 1], [f"{N}cut4-0.2", 1], [f"{N}cut4", 0],
                                                 [f"{N}quarter1-0.1", 0], [f"{N}quarter1+0.2", 1], [f"{N}three_parts-0.1", 1],
                                                 [f"{N}three_parts+0.1", 0], [f"{N}three_quarters-0.15", 0],
                                                 [f"{N}three_quarters+0.2", 1]]},
    {"target": "prop.bar2.appear", "keys": [[f"{N}bars-0.1", 0], [f"{N}bars+0.35", 1]], "ease": "linear"},
    {"target": "prop.bar4.appear", "keys": [[f"{N}bars+0.2", 0], [f"{N}bars+0.6", 1]], "ease": "linear"},
    {"target": "prop.bar4.shaded", "keys": [[f"{N}two_quarters-0.3", 0], [f"{N}two_quarters+0.5", 2]], "ease": "linear"},
    {"target": "prop.eq.reveal", "keys": [[f"{N}half2-0.1", 0], [f"{N}half2+0.2", 1], [f"{N}same-0.05", 1], [f"{N}same+0.25", 2],
                                          [f"{N}two_quarters-0.05", 2], [f"{N}two_quarters+0.3", 3]], "ease": "linear"},
]
labels = [
    {"text": i18n("1 whole", "1 penuh"), "at": [1120, 760], "start": f"{N}whole", "end": f"{N}cut2", "scene": "classroom",
     "size": 56, "color": PAL["navy"]},
    {"text": i18n("one half", "satu perdua"), "at": [1120, 760], "start": f"{N}half1", "end": f"{N}cut4-0.2", "size": 56, "color": PAL["navy"]},
    {"text": i18n("one quarter", "satu perempat"), "at": [1120, 760], "start": f"{N}quarter1", "end": f"{N}three_parts-0.2", "size": 56,
     "color": PAL["navy"]},
    {"text": i18n("three quarters", "tiga perempat"), "at": [1120, 760], "start": f"{N}three_quarters", "end": f"{N}bars-0.4",
     "size": 56, "color": PAL["orange"]},
]
timeline = {
    "id": "BIJAK-SPAE-V02-DEMO-2-FRACTIONS",
    "title": "Halves and Quarters / Perdua dan Perempat",
    "spae_version": "0.2",
    "languages": ["en", "ms"],
    "notes": "Primary fractions: one whole, halves, quarters, three quarters, and 1/2 = 2/4 with fraction bars. TIGER BIJAK "
             "presents (viseme lip-sync, hop-in gait, arm aimed at the cake by single-bone IK).",
    "output": {"width": 1920, "height": 1080, "fps": 30, "duration": "@n1.end+7.0", "dir": "out_{lang}",
               "file": "bijak_fractions_{lang}.mp4"},
    "assets": assets("tiger_bijak"),
    "narration": [{"id": "n1", "at": 1.0, "speaker": "tiger",
                   "variants": {l: {"file": f"vo/{l}_n1.wav", "text": text[l], "marks": marks[l]} for l in ("en", "ms")}}],
    "characters": {},
    "scenes": [
        {"id": "classroom", "spec": "scenes/classroom.json", "start": 0, "end": "@n1.end+1.6"},
        {"id": "end", "type": "end_card", "spec": None, "start": "@n1.end+1.2", "end": "@n1.end+7.0"},
    ],
    "tracks": tracks,
    "gestures": [],
    "captions": {"auto": True, "max_chars": 56,
                 "key_words": i18n(["half", "quarter", "quarters", "whole", "fractions", "equal"],
                                   ["perdua", "perempat", "penuh", "pecahan", "sama"])},
    "overlays": standard_overlays(
        i18n("Fractions", "Pecahan"), i18n("BIJAK Maths · Primary", "Matematik BIJAK · Sekolah Rendah"),
        i18n("Great work! A fraction is an equal part of one whole.",
             "Syabas! Pecahan ialah bahagian yang sama daripada satu keseluruhan."),
        labels,
        end_props=[{"type": "svg", "pos": [960, 300], "params": {"asset": "tiger_bijak", "height": 330,
                                                                "motions": {"tail_sway": 1.0, "blink": 1.0, "wave": 1.0}}}]),
    "post": {"grain": 1.5, "vignette": 0.1, "fade_in": 0.5, "fade_out": 0.7},
    "audio": standard_audio(
        [[0, "F", 1.0, 0.34], [7.0, "C", 1.0, 0.34], [14.0, "G", 1.2, 0.36], [21.0, "C", 1.0, 0.38, {"octave_doubling": True}]],
        [{"type": "whoosh", "t": 0.3, "gain": 0.2, "pan": -0.5},
         {"type": "pop", "t": f"{N}whole-0.2", "gain": 0.4},
         {"type": "whoosh", "t": f"{N}cut2", "gain": 0.25, "pan": 0.2},
         {"type": "tick", "t": f"{N}half1", "gain": 0.3},
         {"type": "whoosh", "t": f"{N}cut4", "gain": 0.25, "pan": 0.2},
         {"type": "tick", "t": f"{N}quarter1", "gain": 0.3},
         {"type": "pop", "t": f"{N}shaded", "gain": 0.35, "f0": 620},
         {"type": "ding", "t": f"{N}three_quarters", "gain": 0.3},
         {"type": "pop", "t": f"{N}bars", "gain": 0.35, "f0": 560},
         {"type": "sparkle", "t": f"{N}two_quarters", "gain": 0.18}],
        accents=[[f"{N}three_quarters", "E5", 0.45], [f"{N}two_quarters", "G5", 0.5]], seed=33),
    "qa": {"lufs": -14.0, "tp_max": -1.0, "caption_sync_ms": 100, "endcard_min_s": 3.5},
}
timeline["overlays"]["end_card"]["start"] = "@n1.end+1.6"
timeline["overlays"]["title"]["at"] = [640, 240]
write(D, timeline, {"classroom": room})
