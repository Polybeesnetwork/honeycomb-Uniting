#!/usr/bin/env python3
"""
Generate the SPAE spec files for "The Second Cup" from the IMMUTABLE STRATA-MEDIA-002 baseline story.py.

  python examples/second_cup/port_from_baseline.py      (run from engines/spae)

story.py is imported read-only. Every keyframe list is copied verbatim from story.py. Curves that are code rather
than keyframes in the baseline are BAKED (sampled at every frame time, linear segments) and marked
"baked from story.<fn>" in the timeline's notes:
  * time-lapse time-of-day / rain / lamp / screen flicker (22.6-28.0 s)
The jump-cut poses during the time-lapse become step keys; the walking bob becomes an additive `walk_bob` modifier;
the hallway lean pulses become linear keys (they are piecewise-linear in the baseline).
Re-expressed (NOT pixel-identical): the neighbour (baseline: bespoke half-figure; here: a second rigged Character
with an unclipped reaching arm), the soil droplets during the plant pour (not ported), end-card text (screen
overlay here vs. inside the graded picture in the baseline).
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "missions", "STRATA-MEDIA-002"))
sys.path.insert(0, os.path.join(BASE, "tools"))
import story as S  # noqa: E402

FPS = S.FPS
REL_BASE = os.path.relpath(BASE, HERE)


def frames(t0, t1):
    return [fi / FPS for fi in range(int(math.ceil(t0 * FPS - 1e-9)), int(math.floor(t1 * FPS + 1e-9)) + 1)]


def keys(lst, ease=None):
    out = []
    for k in lst:
        v = list(k[1]) if isinstance(k[1], tuple) else k[1]
        out.append([k[0], v] + ([ease] if ease else []))
    return out


def r(v, n=None):
    return v   # full precision: baked keys must reproduce frame values exactly


CT, POT_X = S.CT, S.POT_X
rn0 = S.rest_near(0.0)
rn1 = S.rest_near(41.5)

# ------------------------------------------------------------------------------------------------ characters
neighbour = {
    "id": "neighbour", "name": "The older neighbour",
    "notes": "Re-expression of the baseline's bespoke half-figure as a rigged character (grey bun, mustard cardigan).",
    "hair": {"style": "bun"}, "outfit": {"top": "cardigan", "pocket": False},
    "palette": {"skin": "#E2B48F", "skin_shadow": "#D9A985", "hair": "#BDB7B0", "hair_highlight": "#D3CEC8",
                "top": "#C9A04A", "top_shadow": "#B08A3C", "top_dark": "#8F6F2E", "inner": "#F1E6D2",
                "bottom": "#6B5A4A", "shoes": "#4A3C33", "brow": "#8A817A"},
    "proportions": {"scale": 0.95}, "motion": {"blink_period": 4.4, "blink_phase": 1.3, "breath_period": 4.8},
    "facing": "left",
}

# ------------------------------------------------------------------------------------------------ scenes
kitchen = {
    "id": "kitchen", "notes": "Port of cartoon.py kitchen_room()/sky()/glass().",
    "elements": [
        {"type": "wall", "colors": ["#EFE0C9", "#E3CFB3"]},
        {"type": "window", "id": "win", "rect": [1000, 170, 1720, 690], "transom_y": 420, "seed": 5,
         "curtain": {"color": "#D6B38D"}},
        {"type": "shelf", "x": 110, "y": 330, "w": 360, "face_down_frame": True},
        {"type": "lamp", "x": 700, "drop": 150},
        {"type": "counter", "y": CT, "x0": 380},
        {"type": "counter_front", "y": CT, "x0": 380, "top": "#B88A62"},
    ],
    "actors": [{"character": "protagonist", "root": [760, 860], "legs": False, "clip": {"below_y": CT + 18}}],
    "props": [
        {"id": "teapot", "type": "teapot", "pos": list(S.TP_REST)},
        {"id": "mug1", "type": "mug", "pos": list(S.C1_REST), "params": {"color": "#C9775B"}},
        {"id": "mug2", "type": "mug", "pos": list(S.C2_REST), "params": {"color": "#7C9DB8"}},
        {"id": "plant", "type": "plant", "pos": [POT_X, CT]},
    ],
    "channels": {"tod": 0.0, "rain": 1.0, "lamp": 1.0, "screen_dim": 0.0},
    "camera": {"zoom": 1.0, "center": [960, 540]},
    "lighting": {"night_tint": "#16203F", "night_strength": 0.5, "dust": True},
}
hallway = {
    "id": "hallway", "notes": "Port of cartoon.py draw_hallway(); neighbour re-expressed as a rigged character.",
    "elements": [
        {"type": "hallway"}, {"type": "sconce", "x": 580, "y": 320}, {"type": "picture", "rect": [170, 250, 400, 420]},
        {"type": "door", "id": "door", "rect": [1250, 250, 1545, 960], "open": {"channel": "door"}},
    ],
    "actors": [
        {"character": "neighbour", "root": [1372, 790], "legs": True, "facing": "left",
         "clip": {"element": "door", "unclipped": ["near_arm"]}},
        {"character": "protagonist", "root": list(S.H_ROOT), "legs": True},
    ],
    "props": [
        {"id": "h_plant", "type": "plant", "pos": [1680, 960], "params": {"growth": 0.75, "droop": 0.0, "bloom": 1.0, "time_scale": 0.6}},
        {"id": "h_mug1", "type": "mug", "pos": [0, 0], "params": {"color": "#C9775B", "steam_amount": 1.0}},
        {"id": "h_mug2", "type": "mug", "pos": [0, 0], "params": {"color": "#7C9DB8", "steam_amount": 1.0}},
    ],
    "channels": {"door": 0.0, "lamp": 0.0, "tod": 0.0},
    "camera": {"zoom": 1.0, "center": [1080, 520]},
    "lighting": {"night_strength": 0.0, "dust": False},
}

# ------------------------------------------------------------------------------------------------ tracks
T = []


def track(target, k, ease=None, scene=None, add=None, note=None):
    d = {"target": target, "keys": k}
    if ease:
        d["ease"] = ease
    if scene:
        d["scene"] = scene
    if add:
        d["add"] = add
    if note:
        d["note"] = note
    T.append(d)


TL0, TL1 = S.TL0, S.TL1
# kitchen environment (time-lapse baked)
track("scene.kitchen.tod", [[0, 0.0]] + [[r(t), r(S.k_tod(t)), "linear"] for t in frames(TL0, TL1)] + [[29.2, 0.55], [41.0, 0.55], [48.0, 1.0]],
      note="baked from story.k_tod in 22.6-28.0 (cosine day/night cycles), keys after")
track("scene.kitchen.rain", [[0, 1.0]] + [[r(t), r(S.k_rain(t)), "linear"] for t in frames(TL0, TL1)] + [[28.6, 0.0]], note="baked from story.k_rain")
track("scene.kitchen.lamp", [[0, 1.0]] + [[r(t), r(S.k_lamp(t)), "linear"] for t in frames(TL0, TL1)] + [[28.3, 0.0]], note="baked from story.k_lamp")
flick = lambda t: 0.06 * abs(math.sin(math.pi * (t - TL0) / ((TL1 - TL0) / 7))) if TL0 <= t < TL1 else 0.0
track("scene.kitchen.screen_dim", [[0, 0.0]] + [[r(t), r(flick(t)), "linear"] for t in frames(TL0, TL1)], note="baked from cartoon.draw_kitchen flicker")
track("prop.plant.growth", keys([(0, 0.45), (41.0, 0.45), (49.0, 1.0)]))
track("prop.plant.droop", keys([(0, 0.12), (TL0, 0.12), (TL1, 1.0), (38.4, 1.0), (43.0, 0.0)]))
track("prop.plant.bloom", keys([(47.5, 0.0), (49.6, 1.0)]))
track("prop.mug1.steam_amount", keys([(4.4, 0.0), (5.2, 1.0), (19.0, 1.0), (22.5, 0.0)]))
track("prop.mug2.steam_amount", keys([(7.6, 0.0), (8.4, 1.0), (15.5, 1.0), (21.5, 0.0)]))
track("prop.mug2.pos", [[0, list(S.C2_REST)], [40.8, list(S.C2_NEAR_POT), "step"]])
# kitchen camera (per component, verbatim)
track("camera.kitchen.zoom", keys([(0, 1.0), (10.5, 1.0), (13.6, 1.24), (14.6, 1.24), (16.8, 1.0), (29.5, 1.0), (33.0, 1.08), (35.0, 1.0), (42.0, 1.0), (50.5, 1.12)]))
track("camera.kitchen.x", keys([(0, 960), (10.5, 960), (13.6, 820), (14.6, 820), (16.8, 960), (29.5, 960), (33.0, 1100), (35.0, 960), (42.0, 960), (50.5, 1260)]))
track("camera.kitchen.y", keys([(0, 540), (10.5, 540), (13.6, 470), (14.6, 470), (16.8, 540), (42.0, 540), (50.5, 560)]))
# protagonist — kitchen
track("protagonist.root", keys([(0, (760, 860)), (33.8, (760, 860)), (35.3, (1110, 860))]), scene="kitchen",
      add=[{"type": "walk_bob", "start": 33.8, "end": 35.3, "step": 0.375, "amp": 7.0, "index": 1}])
track("protagonist.near", keys([(0, rn0), (1.5, rn0), (2.5, S.TP_REST), (3.5, S.P1), (5.9, S.P1), (6.8, S.P2), (8.9, S.P2), (9.9, S.TP_REST), (10.8, rn0),
                                (13.8, rn0), (15.0, S.C1_REST), (16.2, S.SIP), (18.2, S.SIP), (19.0, S.CHEST), (21.3, S.CHEST), (22.2, S.C1_REST), (23.0, rn0),
                                (33.8, rn0), (35.3, rn1), (36.0, S.C2_REST), (37.0, S.POUR_PLANT), (39.8, S.POUR_PLANT), (40.8, S.C2_NEAR_POT), (41.5, rn1)]), scene="kitchen")
track("protagonist.near.angle", keys([(3.5, 0), (3.9, 50), (5.5, 50), (5.9, 0), (6.8, 0), (7.2, 50), (8.5, 50), (8.9, 0),
                                      (16.2, 0), (16.6, -6), (17.6, -6), (18.0, 0), (37.0, 0), (37.4, 80), (39.4, 80), (39.8, 0)]), scene="kitchen")
track("protagonist.near.prop", [[0, None], [2.5, "teapot"], [9.9, None], [15.0, "mug1"], [22.2, None], [36.0, "mug2"], [40.8, None]], scene="kitchen")
track("protagonist.far", keys([(0, S.k_far(0)), (33.8, S.k_far(0)), (35.3, S.k_far(35.3))]), scene="kitchen")
seq = [14, 4, 17, 7, 12, 3, 15]
step = (TL1 - TL0) / len(seq)
tilt = [(0, 6), (10.8, 6), (11.6, 15), (14.5, 15), (16.0, -5), (19.0, -5), (20.0, 3), (22.4, 3)]
tk = keys(tilt) + [[r(TL0 + i * step), v, "step"] for i, v in enumerate(seq)] + [[TL1, 10, "step"]] + \
    keys([(29.5, 10), (30.6, 1), (33.8, 1), (35.3, 4), (37.0, 13), (40.5, 13), (42.0, 8), (46.5, 2), (49.0, -5)])
track("protagonist.face.tilt", tk, scene="kitchen", note="time-lapse jump-cut poses = step keys (story.tl_pose)")
track("protagonist.face.look", keys([(0, (1, 0.4)), (10.8, (1, 0.4)), (11.6, (1, 0.8)), (14.5, (1, 0.8)), (16.0, (1, -0.3)), (22.0, (1, -0.2)), (29.5, (0.6, 0.3)),
                                     (30.6, (1, 0.1)), (36.5, (1, 0.7)), (41.0, (1, 0.6)), (46.0, (1, 0.0)), (49.0, (1, -0.3))]), scene="kitchen")
track("protagonist.face.brow", keys([(0, 0.0), (12.0, 0.0), (13.2, -1.0), (16.0, -0.7), (19.0, -0.85), (29.8, -0.85), (31.2, 0.6), (33.5, 0.3), (40.0, 0.2), (45.0, 0.4)]), scene="kitchen")
track("protagonist.face.smile", keys([(0, 0.05), (12.0, 0.05), (13.2, -0.55), (16.0, -0.4), (30.0, -0.45), (31.6, -0.1), (38.0, 0.05), (41.5, 0.15), (49.0, 0.8)]), scene="kitchen")
track("protagonist.face.slump", keys([(0, 0.15), (12.0, 0.15), (13.3, 1.0), (29.5, 1.0), (31.6, 0.6), (41.5, 0.6), (48.0, 0.05)]), scene="kitchen")
track("protagonist.face.happy", [[49.3, 0.0], [49.55, 1.0], [50.55, 1.0], [50.8, 0.0]], ease="linear", scene="kitchen", note="story.pulse(49.3, 50.8, 0.25)")
track("protagonist.face.mouth_open", [[0, 0.0]], note="no lip-sync: narrator is not on screen")
# protagonist — hallway
lean = [(52.65, 0), (52.77, 9), (52.83, 9), (52.95, 0), (53.05, 0), (53.17, 9), (53.23, 9), (53.35, 0)]
track("protagonist.root", [[t, [S.H_ROOT[0] + v, S.H_ROOT[1]]] for t, v in lean], ease="linear", scene="hallway", note="story.h_root lean pulses")
track("protagonist.near", keys([(52.0, (1012, 598)), (55.8, (1012, 598)), (56.9, (1150, 574)), (57.25, (1150, 574)), (58.2, (994, 616))]), scene="hallway")
track("protagonist.near.prop", [[0, "h_mug2"], [57.25, None]], scene="hallway")
track("protagonist.far", [[0, [990, 612]]], scene="hallway")
track("protagonist.far.prop", [[0, "h_mug1"]], scene="hallway")
track("protagonist.warm", keys([(54.0, 0.0), (55.2, 1.0)]), scene="hallway")
track("protagonist.face.tilt", keys([(52.0, 7), (53.8, 7), (54.6, -1), (56.5, 2), (58.4, 6)]), scene="hallway")
track("protagonist.face.look", keys([(52.0, (1, 0.5)), (53.8, (1, 0.5)), (54.6, (1, -0.1)), (57.0, (1, 0.0))]), scene="hallway")
track("protagonist.face.brow", keys([(52.0, -0.2), (54.2, -0.2), (54.8, 0.6), (56.5, 0.3)]), scene="hallway")
track("protagonist.face.smile", keys([(52.0, 0.1), (55.2, 0.15), (56.6, 0.75), (58.5, 0.9)]), scene="hallway")
track("protagonist.face.slump", keys([(52.0, 0.3), (54.6, 0.1)]), scene="hallway")
track("protagonist.face.happy", [[58.5, 0.0], [58.75, 1.0], [59.35, 1.0], [59.6, 0.0]], ease="linear", scene="hallway")
track("scene.hallway.door", keys([(54.0, 0.0), (55.2, 1.0)]))
track("camera.hallway.zoom", [[52.0, 1.0], [62.4, 1.07]], ease="linear")
# neighbour
track("neighbour.visible", [[0, False], [54.15, True]], note="door > ~0.05; body is revealed by the door-opening clip")
track("neighbour.face", [[0, "hopeful"]])
track("neighbour.face.smile", keys([(56.0, 0.0), (57.6, 1.0)]))
track("neighbour.face.tilt", keys([(55.0, 2), (57.0, -3)]))
track("neighbour.near", keys([(54.0, (1330, 640)), (55.3, (1330, 566)), (56.9, (1196, 566)), (57.25, (1196, 566)), (58.4, (1300, 574))]))
track("neighbour.near.prop", [[0, None], [57.25, "h_mug2"]])
track("neighbour.far", [[0, [1400, 700]]])

timeline = {
    "id": "STRATA-MEDIA-002-C2-SECONDCUP", "title": "The Second Cup", "spae_version": "0.1",
    "notes": "Generated by port_from_baseline.py from missions/STRATA-MEDIA-002/tools/story.py (immutable baseline). "
             "Baked curves are marked in track notes. The original film is NOT re-rendered by this example; "
             "it exists to prove the format can express the production.",
    "output": {"width": 1920, "height": 1080, "fps": FPS, "duration": S.T_END, "dir": "out", "file": "second_cup_spae.mp4"},
    "narration": [{"id": k, "file": f"{REL_BASE}/03_audio/vo/{k}.wav", "at": S.VO_AT[k], "text": S.VO_TEXT[k], "language": "en"} for k in ("n1", "n2", "n3")],
    "characters": {"protagonist": "characters/protagonist.json", "neighbour": "characters/neighbour.json"},
    "scenes": [
        {"id": "kitchen", "spec": "scenes/kitchen.json", "start": 0, "end": S.HALL_CUT + S.XF / 2},
        {"id": "hallway", "spec": "scenes/hallway.json", "start": S.HALL_CUT - S.XF / 2, "end": S.EC0 + 0.4},
        {"id": "end", "type": "end_card", "spec": None, "start": S.EC0 - 0.4, "end": S.T_END + 1},
    ],
    "tracks": T,
    "gestures": [],
    "streams": [
        {"actor": "protagonist", "hand": "near", "anchor": "spout_tip", "to": [1060, CT - 62], "start": 2.5, "end": 6.5, "min_angle": 40, "scene": "kitchen"},
        {"actor": "protagonist", "hand": "near", "anchor": "spout_tip", "to": [1150, CT - 62], "start": 6.5, "end": 9.9, "min_angle": 40, "scene": "kitchen"},
        {"actor": "protagonist", "hand": "near", "anchor": "rim_right", "to": [POT_X - 4, CT - 92], "start": 36.0, "end": 40.8, "min_angle": 65, "width": 6, "droplets": True, "scene": "kitchen"},
    ],
    "slow_blinks": {"protagonist": [[11.85, 0.45], [30.85, 0.18]]},
    "captions": {"cues": [list(c) for c in S.CUES], "key_words": sorted(S.KEY_WORDS)},
    "overlays": {
        "captions": {"font": "Inter-Medium", "size": 46, "accent": "#F3C783"},
        "watermark": {"text": "faiz agentic", "opacity": 0.58, "size": 23},
        "title": {"text": "The Second Cup", "start": 0.6, "end": 3.8, "at": [140, 200]},
        "end_card": {"text": S.END_TEXT, "start": S.EC0, "fade_in": S.EC_FADE_IN, "background": ["#2B2230", "#4B3530"],
                     "illustration": {"scale": 0.62, "props": [
                         {"type": "mug", "pos": [760, 330], "params": {"color": "#C9775B", "steam_amount": 0.8}},
                         {"type": "mug", "pos": [1090, 330], "params": {"color": "#7C9DB8", "steam_amount": 0.8}},
                         {"type": "plant", "pos": [960, 360], "params": {"growth": 1.0, "droop": 0.0, "bloom": 1.0}}]}},
    },
    "post": {"grain": 4.0, "vignette": 0.22, "fade_in": 1.0, "fade_out": S.EC_FADE_OUT},
    "audio": {
        "music": {"seed": 7, "progression": [list(p) + ([{"octave_doubling": True}] if p[1] in ("Dadd9", "D") and p[0] >= 49 else []) for p in [
            (0.0, "Bm", 0.35, 0.45), (4.0, "G", 0.5, 0.5), (8.0, "D", 0.5, 0.5), (11.4, "A", 0.3, 0.42), (14.5, "Bm", 0.25, 0.4), (18.8, "G", 0.3, 0.42),
            (22.6, "Em", 3.0, 0.32), (25.3, "A", 3.0, 0.32), (28.0, "Bm", 0.0, 0.0), (30.6, "G", 0.25, 0.45), (33.8, "G", 0.6, 0.5), (37.4, "D", 0.6, 0.5),
            (41.5, "Em", 1.0, 0.5), (44.0, "G", 1.5, 0.55), (46.5, "A", 2.0, 0.58), (49.0, "Dadd9", 0.8, 0.6), (52.0, "Gmaj7", 0.5, 0.5), (55.2, "D", 0.7, 0.55),
            (58.4, "A", 0.5, 0.5), (60.6, "D", 0.4, 0.5), (62.4, "G", 0.3, 0.42), (66.4, "D", 0.25, 0.4), (71.0, "D", 0.0, 0.0)]],
            "accents": [[30.62, "D5", 0.55], [57.0, "F#5", 0.6], [57.0, "D4", 0.35]]},
        "foley": [
            {"type": "clink", "t": 2.5, "f0": 1500, "d": 0.18, "gain": 0.35, "pan": -0.1}, {"type": "pour", "t": 3.9, "d": 1.6, "gain": 0.55, "pan": 0.05},
            {"type": "pour", "t": 7.2, "d": 1.3, "gain": 0.55, "pan": 0.15}, {"type": "clink", "t": 9.9, "f0": 1500, "d": 0.2, "gain": 0.45, "pan": -0.1},
            {"type": "clink", "t": 15.0, "gain": 0.4, "pan": 0.05}, {"type": "clink", "t": 22.2, "gain": 0.5, "pan": 0.05},
            {"type": "clink", "t": 36.0, "f0": 2000, "gain": 0.45, "pan": 0.2}, {"type": "clink", "t": 40.8, "f0": 2000, "gain": 0.45, "pan": 0.3},
            {"type": "pour", "t": 37.4, "d": 2.0, "f_lo": 400, "f_hi": 520, "gain": 0.38, "pan": 0.35},
            {"type": "thud", "t": 33.85, "gain": 0.5, "pan": 0.15, "repeat": {"n": 4, "every": 0.375}},
            {"type": "thud", "t": 51.4, "gain": 0.32, "pan": -0.2, "repeat": {"n": 3, "every": 0.42}},
            {"type": "bell", "t": 52.75, "f": 659.3, "d": 2.0, "gain": 0.35, "pan": 0.4}, {"type": "bell", "t": 53.25, "f": 523.3, "d": 2.4, "gain": 0.35, "pan": 0.4},
            {"type": "clink", "t": 53.95, "f0": 900, "d": 0.08, "gain": 0.5, "pan": 0.45}, {"type": "creak", "t": 54.0, "d": 1.2, "gain": 0.18, "pan": 0.45},
            {"type": "clink", "t": 57.2, "f0": 2100, "d": 0.2, "gain": 0.35, "pan": 0.3}, {"type": "sparkle", "t": 47.7, "gain": 0.12, "pan": 0.3}],
        "ambience": {"rain": {"scene": "kitchen", "channel": "rain", "until": S.HALL_CUT}, "birds": [[29.0, S.HALL_CUT - 1]], "room": 0.004},
        "levels": {"voice": 0.95, "music": 0.55, "foley": 0.32, "rain": 0.08, "birds": 0.05},
        "duck_db": 13.98, "master": {"lufs": -14.0, "tp_max": -1.5},
    },
    "qa": {"end_text": S.END_TEXT, "lufs": -14.0, "tp_max": -1.0, "caption_sync_ms": 100, "endcard_min_s": 8.0},
}


def dump(rel, obj):
    p = os.path.join(HERE, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump(obj, f, indent=1)
    print("wrote", rel, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    dump("characters/neighbour.json", neighbour)
    dump("scenes/kitchen.json", kitchen)
    dump("scenes/hallway.json", hallway)
    dump("timeline.json", timeline)
