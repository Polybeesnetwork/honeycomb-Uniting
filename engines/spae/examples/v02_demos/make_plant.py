"""Demo 3 - primary science: how a plant grows (seed, roots, shoot, needs, measurement, flower), EN + BM. Writes ../bijak_plant_growth"""
import os
from common import assets, i18n, write, standard_overlays, standard_audio, PAL

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bijak_plant_growth")
N = "@n1:$"
marks = {
    "en": dict(how="how", seed="seed#1", soil="soil", water1="water#1", roots="roots", shoot="shoot", light="light",
               needs="needs", water2="water#2", sunlight="sunlight", air="air", leaves="leaves", bigger="bigger",
               measure="measure", ruler="ruler", ten="ten", final="finally", flower="flower"),
    "ms": dict(how="bagaimanakah", seed="biji#1", soil="tanah", water1="air#1", roots="akar", shoot="pucuk", light="cahaya#1",
               needs="memerlukan", water2="air#2", sunlight="matahari", air="udara", leaves="daunnya", bigger="besar",
               measure="ukur", ruler="pembaris", ten="sepuluh", final="akhirnya", flower="bunga"),
}
text = {
    "en": "How does a plant grow? First, we plant a seed in the soil. With water, the seed grows roots. Then a small shoot "
          "grows up towards the light. The plant needs water, sunlight and air. Its leaves grow bigger every day. Let's "
          "measure it with a ruler. Ten centimetres! Finally, the plant grows a flower.",
    "ms": "Bagaimanakah tumbuhan membesar? Mula-mula, kita tanam biji benih di dalam tanah. Dengan air, biji benih "
          "mengeluarkan akar. Kemudian, pucuk kecil tumbuh ke arah cahaya. Tumbuhan memerlukan air, cahaya matahari dan "
          "udara. Daunnya semakin besar setiap hari. Jom ukur dengan pembaris. Sepuluh sentimeter! Akhirnya, tumbuhan itu "
          "mengeluarkan bunga.",
}
GX, GY = 900, 760              # plant: soil-surface centre
PX_CM = 35                     # 350 px stem = 10 cm on the ruler (plant `height` 350)
garden = {
    "id": "garden",
    "notes": "Demo 3: cut-away soil with a growing plant; sun, water and air; measuring with a ruler; flower; Bijak Bee narrates.",
    "elements": [
        {"type": "sky", "bottom_y": 800}, {"type": "cloud", "x": 260, "y": 140, "speed": 9},
        {"type": "cloud", "x": 1250, "y": 120, "scale": 0.7, "speed": 6},
        {"type": "hills", "y": 690}, {"type": "ground", "y": GY},
    ],
    "props": [
        {"id": "sun", "type": "sun", "pos": [1640, 210], "params": {"radius": 80, "pop": 0, "glow": 0.4}},
        {"id": "rain", "type": "droplets", "pos": [GX - 110, 300], "params": {"width": 220, "height": 400, "amount": 0, "count": 12}},
        {"id": "plant", "type": "plant_growth", "pos": [GX, GY],
         "params": {"growth": 0, "flower": 0, "height": 350, "soil_width": 560, "soil_depth": 230, "appear": 0}},
        {"id": "ruler", "type": "ruler", "pos": [GX + 190, GY],
         "params": {"length_cm": 12, "px_per_cm": PX_CM, "orientation": "vertical", "reveal": 0, "measure": 0,
                    "readout": "10 cm", "readout_alpha": 0}},
        {"id": "air", "type": "arrow", "pos": [1560, 520],
         "params": {"dx": -500, "dy": 0, "bend": -60, "draw": 0, "color": "#7FB8E0", "width": 10,
                    "label": i18n("air", "udara"), "label_size": 44}},
        {"id": "c_roots", "type": "callout", "pos": [GX - 40, GY + 120],
         "params": {"text": i18n("roots", "akar"), "dx": -300, "dy": 60, "reveal": 0, "size": 44}},
        {"id": "c_shoot", "type": "callout", "pos": [GX - 10, GY - 50],
         "params": {"text": i18n("shoot", "pucuk"), "dx": -300, "dy": -110, "reveal": 0, "size": 44}},
        {"id": "c_leaves", "type": "callout", "pos": [GX - 50, GY - 200],
         "params": {"text": i18n("leaves", "daun"), "dx": -280, "dy": -60, "reveal": 0, "size": 44}},
        {"id": "c_flower", "type": "callout", "pos": [GX - 30, GY - 360],
         "params": {"text": i18n("flower", "bunga"), "dx": -300, "dy": -60, "reveal": 0, "size": 44}},
        {"id": "bee", "type": "svg", "pos": [-260, 260],
         "params": {"asset": "lebah_bijak", "height": 300, "motions": {"flap": 1.0, "blink": 1.0, "wiggle": 1.0},
                    "talk_from": "bee", "gait": "fly", "gait_stride": 140, "gait_speed_full": 260}},
    ],
    "camera": {"zoom": 1.0, "center": [960, 540]},
}


def show(target, mark_in, mark_out=None, dur=0.5, v=1):
    keys = [[f"{N}{mark_in}-0.1", 0], [f"{N}{mark_in}+{dur}", v]]
    if mark_out:
        keys += [[f"{N}{mark_out}-0.3", v], [f"{N}{mark_out}", 0]]
    return {"target": target, "keys": keys}


tracks = [
    {"target": "prop.bee.pos", "keys": [[0.2, [-260, 260]], [2.0, [330, 300]], [f"{N}final-0.2", [330, 300]],
                                        [f"{N}flower+0.2", [GX + 150, GY - 470]]], "ease": "inout_sine"},
    {"target": "prop.plant.appear", "keys": [[f"{N}seed-0.4", 0], [f"{N}seed+0.1", 1]], "ease": "linear"},
    {"target": "prop.plant.growth", "keys": [[f"{N}water1", 0], [f"{N}roots+0.6", 0.25], [f"{N}shoot-0.2", 0.25],
                                             [f"{N}light+0.3", 0.5], [f"{N}needs", 0.5], [f"{N}air+0.3", 0.62],
                                             [f"{N}leaves-0.1", 0.62], [f"{N}bigger+1.0", 1.0]], "ease": "linear"},
    {"target": "prop.plant.flower", "keys": [[f"{N}flower-0.2", 0], [f"{N}flower+0.8", 1]]},
    {"target": "prop.rain.amount", "keys": [[f"{N}water1-0.2", 0], [f"{N}water1+0.3", 1], [f"{N}roots+0.5", 1], [f"{N}roots+1.0", 0],
                                            [f"{N}water2-0.2", 0], [f"{N}water2+0.3", 1], [f"{N}sunlight+0.4", 1],
                                            [f"{N}sunlight+0.8", 0]]},
    {"target": "prop.sun.pop", "keys": [[f"{N}light-0.1", 0], [f"{N}light+0.5", 1]], "ease": "linear"},
    {"target": "prop.sun.glow", "keys": [[f"{N}sunlight-0.1", 0.4], [f"{N}sunlight+0.3", 1.0], [f"{N}air", 0.6]]},
    {"target": "prop.air.draw", "keys": [[f"{N}air-0.1", 0], [f"{N}air+0.6", 1], [f"{N}leaves", 1], [f"{N}leaves+0.3", 0]]},
    show("prop.c_roots.reveal", "roots", "shoot"),
    show("prop.c_shoot.reveal", "shoot", "needs"),
    show("prop.c_leaves.reveal", "leaves", "measure"),
    show("prop.c_flower.reveal", "flower"),
    {"target": "prop.ruler.reveal", "keys": [[f"{N}measure-0.1", 0], [f"{N}measure+0.5", 1], [f"{N}final", 1], [f"{N}final+0.4", 0]]},
    {"target": "prop.ruler.measure", "keys": [[f"{N}ruler", 0], [f"{N}ten", 10], [f"{N}final", 10], [f"{N}final+0.3", 0]]},
    {"target": "prop.ruler.readout_alpha", "keys": [[f"{N}ten-0.05", 0], [f"{N}ten+0.25", 1], [f"{N}final", 1], [f"{N}final+0.3", 0]]},
]
timeline = {
    "id": "BIJAK-SPAE-V02-DEMO-3-PLANT-GROWTH",
    "title": "How Does a Plant Grow? / Bagaimanakah Tumbuhan Membesar?",
    "spae_version": "0.2",
    "languages": ["en", "ms"],
    "notes": "Primary science: seed -> roots -> shoot -> leaves -> flower; needs (water, sunlight, air); measurement in cm. "
             "Simplified for young learners (not to scale; days compressed).",
    "output": {"width": 1920, "height": 1080, "fps": 30, "duration": "@n1.end+7.0", "dir": "out_{lang}",
               "file": "bijak_plant_growth_{lang}.mp4"},
    "assets": assets("lebah_bijak"),
    "narration": [{"id": "n1", "at": 1.0, "speaker": "bee",
                   "variants": {l: {"file": f"vo/{l}_n1.wav", "text": text[l], "marks": marks[l]} for l in ("en", "ms")}}],
    "characters": {},
    "scenes": [
        {"id": "garden", "spec": "scenes/garden.json", "start": 0, "end": "@n1.end+1.6"},
        {"id": "end", "type": "end_card", "spec": None, "start": "@n1.end+1.2", "end": "@n1.end+7.0"},
    ],
    "tracks": tracks,
    "gestures": [],
    "captions": {"auto": True, "max_chars": 56,
                 "key_words": i18n(["seed", "roots", "shoot", "water", "sunlight", "air", "leaves", "ruler", "flower"],
                                   ["benih", "akar", "pucuk", "air", "cahaya", "matahari", "udara", "daunnya", "pembaris", "bunga"])},
    "overlays": standard_overlays(
        i18n("How Plants Grow", "Tumbuhan Membesar"), i18n("BIJAK Science · Primary", "Sains BIJAK · Sekolah Rendah"),
        i18n("Plants need water, sunlight and air. Try growing a seed at home!",
             "Tumbuhan memerlukan air, cahaya matahari dan udara. Cuba tanam biji benih di rumah!"),
        [],
        end_props=[{"type": "plant_growth", "pos": [960, 470], "params": {"growth": 1.0, "flower": 1.0, "height": 300,
                                                                         "section": False}}]),
    "post": {"grain": 1.5, "vignette": 0.1, "fade_in": 0.5, "fade_out": 0.7},
    "audio": standard_audio(
        [[0, "G", 1.0, 0.34], [7.0, "C", 1.0, 0.34], [14.0, "D", 1.2, 0.36], [21.0, "G", 1.0, 0.38, {"octave_doubling": True}]],
        [{"type": "whoosh", "t": 0.4, "gain": 0.2, "pan": -0.5},
         {"type": "pop", "t": f"{N}seed", "gain": 0.4, "f0": 480},
         {"type": "tick", "t": f"{N}roots", "gain": 0.25},
         {"type": "sparkle", "t": f"{N}light", "gain": 0.15, "pan": 0.5},
         {"type": "whoosh", "t": f"{N}air", "gain": 0.2, "pan": 0.4},
         {"type": "tick", "t": f"{N}ten", "gain": 0.3},
         {"type": "ding", "t": f"{N}ten+0.2", "gain": 0.28},
         {"type": "sparkle", "t": f"{N}flower", "gain": 0.2}],
        accents=[[f"{N}ten", "E5", 0.45], [f"{N}flower", "G5", 0.5]], seed=45),
    "qa": {"lufs": -14.0, "tp_max": -1.0, "caption_sync_ms": 100, "endcard_min_s": 3.5},
}
timeline["overlays"]["end_card"]["start"] = "@n1.end+1.6"
timeline["overlays"]["end_card"]["text_y"] = 760
write(D, timeline, {"garden": garden})
