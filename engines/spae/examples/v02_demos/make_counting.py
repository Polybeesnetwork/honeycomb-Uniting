"""Demo 1 - early childhood counting and number recognition (ages 4-6), EN + BM. Writes ../bijak_counting/*.json"""
import os
from common import assets, i18n, pop_keys, write, standard_overlays, standard_audio, PAL

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bijak_counting")
N = "@n1:$"
APPLE_X = [860 + 200 * i for i in range(5)]
COUNT = ["one1", "two1", "three1", "four1", "five1"]
COUNT2 = ["one2", "two2", "three2", "four2", "five2"]

marks = {
    "en": dict(hello="hello", count="count", one1="one#1", two1="two#1", three1="three#1", four1="four#1", five1="five#1",
               five_apples="five#2", this="this", number_five="five#3", find="find", five_line="five#4",
               one2="one#2", two2="two#2", three2="three#2", four2="four#2", five2="five#5", well_done="well"),
    "ms": dict(hello="hai", count="kira", one1="satu#1", two1="dua#1", three1="tiga#1", four1="empat#1", five1="lima#1",
               five_apples="lima#2", this="ini", number_five="lima#3", find="cari", five_line="lima#4",
               one2="satu#2", two2="dua#2", three2="tiga#2", four2="empat#2", five2="lima#5", well_done="syabas"),
}
text = {
    "en": "Hello, friends! Let's count apples with Bijak Bee. One, two, three, four, five. Five apples! This is the number "
          "five. Now, find five on the number line. One, two, three, four, five. Well done!",
    "ms": "Hai, kawan-kawan! Jom kira epal bersama Lebah Bijak. Satu, dua, tiga, empat, lima. Lima biji epal! Ini nombor "
          "lima. Sekarang, cari lima pada garis nombor. Satu, dua, tiga, empat, lima. Syabas!",
}

BEE = {"asset": "lebah_bijak", "height": 340, "motions": {"flap": 1.0, "blink": 1.0, "wiggle": 1.0},
       "talk_from": "bee", "gait": "fly", "gait_stride": 140, "gait_speed_full": 260}

garden = {
    "id": "garden",
    "notes": "Demo 1 scene A: garden table with five BIJAK apples (epal.svg) counted by Bijak Bee.",
    "elements": [
        {"type": "sky"}, {"type": "cloud", "x": 300, "y": 150, "speed": 10}, {"type": "cloud", "x": 1400, "y": 110, "scale": 0.8, "speed": 7},
        {"type": "hills", "y": 720}, {"type": "ground", "y": 880},
        {"type": "table", "x0": 740, "x1": 1820, "y": 770, "color": PAL["yellow"]},
    ],
    "props": [
        {"id": "apples", "type": "counting_group", "pos": [APPLE_X[0], 700],
         "params": {"item": "svg", "item_params": {"asset": "epal", "height": 190, "anchor": "center"}, "count": 0,
                    "spacing": 200, "numbered": 0, "number_size": 64, "number_offset": 135, "number_color": PAL["navy"]}},
        {"id": "bee", "type": "svg", "pos": [-260, 300], "params": dict(BEE)},
    ],
    "camera": {"zoom": 1.0, "center": [960, 540]},
}
board = {
    "id": "board",
    "notes": "Demo 1 scene B: number recognition (numeral 5) and the number line 0-10.",
    "elements": [
        {"type": "wall", "colors": ["#F6EBD6", "#EBDCC0"]},
        {"type": "board", "rect": [600, 120, 1840, 720], "kind": "white", "frame": PAL["orange"]},
        {"type": "floor", "y": 940, "color": "#C9A47A"},
    ],
    "props": [
        {"id": "bee", "type": "svg", "pos": [330, 470], "params": dict(BEE, height=380)},
        {"id": "dots", "type": "dot_array", "pos": [1040, 640], "params": {"rows": 1, "cols": 5, "spacing": 90, "radius": 30, "reveal": 0,
                                                                         "color": PAL["orange"]}},
        {"id": "nl", "type": "number_line", "pos": [720, 470], "params": {"start": 0, "end": 10, "length": 1000, "reveal": 0,
                                                                         "jumps": 0, "jump_from": 0, "label_size": 46}},
        {"id": "ring5", "type": "highlight_ring", "pos": [1220, 470], "params": {"radius": 62, "amount": 0, "color": PAL["orange"]}},
    ],
    "camera": {"zoom": 1.0, "center": [960, 540]},
}

tracks = [
    # scene A: bee flies in, then over each apple as it is counted
    {"target": "prop.bee.pos", "scene": "garden", "keys":
        [[0.2, [-260, 300]], [1.8, [380, 420]], [f"{N}one1-0.45", [380, 420]]]
        + sum([[[f"{N}{m}-0.05", [x, 400]], [f"{N}{COUNT[i + 1]}-0.45", [x, 400]]] if i < 4 else [[f"{N}{m}-0.05", [x, 400]]]
               for i, (m, x) in enumerate(zip(COUNT, APPLE_X))], [])
        + [[f"{N}five_apples+0.6", [380, 400]]], "ease": "inout_sine"},
    {"target": "prop.apples.count", "keys": sum([[[f"{N}{m}-0.05", i], [f"{N}{m}+0.3", i + 1]] for i, m in enumerate(COUNT)], []),
     "ease": "linear"},
    {"target": "prop.apples.numbered", "keys": sum([[[f"{N}{m}", i], [f"{N}{m}+0.3", i + 1]] for i, m in enumerate(COUNT)], []),
     "ease": "linear"},
    # scene B
    {"target": "prop.dots.reveal", "keys": [[f"{N}number_five", 0], [f"{N}number_five+0.8", 5], [f"{N}find-0.4", 5],
                                            [f"{N}find-0.1", 0]], "ease": "linear"},
    {"target": "prop.nl.reveal", "keys": [[f"{N}find", 0], [f"{N}find+0.9", 1]]},
    {"target": "prop.nl.jumps", "keys": sum([[[f"{N}{m}-0.1", i], [f"{N}{m}+0.3", i + 1]] for i, m in enumerate(COUNT2)], []),
     "ease": "linear"},
    {"target": "prop.ring5.amount", "keys": [[f"{N}five2+0.2", 0], [f"{N}five2+0.6", 1]]},
]
labels = [
    {"text": "= 5", "at": [1790, 640], "start": f"{N}five_apples", "end": f"{N}this+0.2", "scene": "garden", "size": 110, "color": PAL["blue"]},
    {"text": "5", "at": [1220, 455], "start": f"{N}number_five", "end": f"{N}find-0.2", "scene": "board", "size": 320, "color": PAL["blue"]},
    {"text": i18n("five", "lima"), "at": [1220, 560], "start": f"{N}number_five+0.3", "end": f"{N}find-0.2", "scene": "board",
     "size": 72, "color": PAL["orange"]},
    {"text": i18n("Well done!", "Syabas!"), "at": [1220, 290], "start": f"{N}well_done", "scene": "board", "size": 96, "color": PAL["emerald"]},
]
timeline = {
    "id": "BIJAK-SPAE-V02-DEMO-1-COUNTING",
    "title": "Let's Count to 5! / Jom Kira Hingga 5!",
    "spae_version": "0.2",
    "languages": ["en", "ms"],
    "notes": "Early-childhood counting + number recognition. All timing uses language-neutral marks ($one1 ...), so each "
             "language's own word timings drive the same animation.",
    "output": {"width": 1920, "height": 1080, "fps": 30, "duration": "@n1.end+7.0", "dir": "out_{lang}",
               "file": "bijak_counting_{lang}.mp4"},
    "assets": assets("lebah_bijak", "epal"),
    "narration": [{"id": "n1", "at": 1.0, "speaker": "bee",
                   "variants": {l: {"file": f"vo/{l}_n1.wav", "text": text[l], "marks": marks[l]} for l in ("en", "ms")}}],
    "characters": {},
    "scenes": [
        {"id": "garden", "spec": "scenes/garden.json", "start": 0, "end": f"{N}this+0.1"},
        {"id": "board", "spec": "scenes/board.json", "start": f"{N}this-0.5", "end": "@n1.end+1.6"},
        {"id": "end", "type": "end_card", "spec": None, "start": "@n1.end+1.2", "end": "@n1.end+7.0"},
    ],
    "tracks": tracks,
    "gestures": [],
    "captions": {"auto": True, "max_chars": 56,
                 "key_words": i18n(["one", "two", "three", "four", "five", "apples"], ["satu", "dua", "tiga", "empat", "lima", "epal"])},
    "overlays": standard_overlays(
        i18n("Let's Count!", "Jom Kira!"), i18n("BIJAK Maths · Ages 4-6", "Matematik BIJAK · Umur 4-6"),
        i18n("Great counting! Can you find five things around you today?",
             "Hebat mengira! Bolehkah kamu cari lima benda di sekeliling kamu hari ini?"),
        labels,
        end_props=[{"type": "svg", "pos": [960, 300], "params": {"asset": "lebah_bijak", "height": 300,
                                                                "motions": {"flap": 1.0, "blink": 1.0, "wiggle": 1.0}}}]),
    "post": {"grain": 1.5, "vignette": 0.1, "fade_in": 0.5, "fade_out": 0.7},
    "audio": standard_audio(
        [[0, "C", 1.0, 0.36], [5.5, "F", 1.0, 0.36], [11.0, "G", 1.2, 0.38], [16.0, "C", 1.0, 0.4, {"octave_doubling": True}]],
        [{"type": "pop", "t": f"{N}{m}", "gain": 0.45, "pan": -0.3 + 0.15 * i, "f0": 520 + 60 * i} for i, m in enumerate(COUNT)]
        + [{"type": "ding", "t": f"{N}five_apples", "gain": 0.3}]
        + [{"type": "tick", "t": f"{N}{m}", "gain": 0.3} for m in COUNT2]
        + [{"type": "sparkle", "t": f"{N}well_done", "gain": 0.18, "pan": 0.2}, {"type": "whoosh", "t": 0.4, "gain": 0.2, "pan": -0.4}],
        accents=[[f"{N}five_apples", "E5", 0.5], [f"{N}well_done", "G5", 0.5]]),
    "qa": {"lufs": -14.0, "tp_max": -1.0, "caption_sync_ms": 100, "endcard_min_s": 3.5},
}
timeline["overlays"]["end_card"]["start"] = "@n1.end+1.6"
write(D, timeline, {"garden": garden, "board": board})
