"""
Soundtrack assembly: narration placement + voice-keyed ducking + procedural score + Foley + ambience
-> loudness-mastered WAV, plus a balance report. Driven entirely by timeline['audio'] and timeline['narration'].
"""
import json, os
import numpy as np
from .dsp import SR, load_audio, place, write_wav, onepole, master
from .music import score
from .foley import Foley, ambience


def build_soundtrack(prod, outdir):
    A = prod.tl.get("audio", {})
    T = prod.duration
    N = int(T * SR)
    vo = np.zeros((N, 2))
    for nid, n in prod.narr.items():
        x = load_audio(prod.p(n["file"]), SR)
        place(vo, np.stack([x, x], 1), prod.time(n["at"]), n.get("gain", 1.0))
    m_cfg = A.get("music")
    music = np.zeros((N, 2))
    if m_cfg:
        prog = [[prod.time(r[0])] + list(r[1:]) for r in m_cfg["progression"]]
        acc = [[prod.time(a[0])] + list(a[1:]) for a in m_cfg.get("accents", [])]
        music = score(prog, T, acc, seed=m_cfg.get("seed", 7))
    fx = Foley(A.get("foley_seed", 2002)).render(A.get("foley", []), T, prod.time,
                                                 per_event_seed=not prod.is_v01)
    amb_cfg = A.get("ambience", {})
    rain_fn = None
    if "rain" in amb_cfg:
        rc = amb_cfg["rain"]
        rain_fn = lambda t: (prod.tv(f"scene.{rc['scene']}.{rc.get('channel', 'rain')}", t, 0.0) or 0.0) * (1.0 if t < prod.time(rc.get("until", T)) else 0.0)
    amb = ambience(T, rain_fn, [[prod.time(a), prod.time(b)] for a, b in amb_cfg.get("birds", [])], amb_cfg.get("room", 0.004))
    env = onepole(np.abs(vo[:, 0]), SR, 0.03, 0.5)
    depth = 1 - 10 ** (-A.get("duck_db", 14) / 20)
    duck = 1 - depth * np.clip(env / (env.max() * 0.25 + 1e-12), 0, 1)
    lv = dict(dict(voice=0.95, music=0.55, foley=0.32, rain=0.08, birds=0.05), **A.get("levels", {}))
    mix = (lv["voice"] * vo + lv["music"] * music * duck[:, None] + lv["foley"] * fx * (0.6 + 0.4 * duck[:, None])
           + lv["rain"] * amb.get("rain", 0) * duck[:, None] + lv["birds"] * amb.get("birds", 0) + amb["room"])
    mix = mix / max(1.0, np.abs(mix).max() / 0.95)
    os.makedirs(outdir, exist_ok=True)
    pre = os.path.join(outdir, "mix_pre.wav"); final = os.path.join(outdir, "mix_final.wav")
    write_wav(pre, mix)
    mt = A.get("master", {})
    rep = dict(master=master(pre, final, mt.get("lufs", -14.0), mt.get("tp_max", -1.5)))
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    sp = np.convolve(np.abs(vo[:, 0]) > 1e-4, np.ones(SR // 10), "same") > 0
    if sp.sum() > SR:
        bed = mix - lv["voice"] * vo
        rep["vo_lufs_in_speech"] = round(float(meter.integrated_loudness(lv["voice"] * vo[sp])), 2)
        rep["bed_lufs_in_speech"] = round(float(meter.integrated_loudness(bed[sp])), 2)
        rep["voice_over_bed_db"] = round(rep["vo_lufs_in_speech"] - rep["bed_lufs_in_speech"], 2)
    rep["duck_depth_db"] = round(float(-20 * np.log10(duck.min())), 2)
    rep["limiter_max_gain_reduction_db"] = round(float(20 * np.log10(np.abs(mix).max()) + rep["master"]["pre_gain_db"] - rep["master"]["limiter_ceiling_db"]), 2)
    json.dump(rep, open(os.path.join(outdir, "audio_report.json"), "w"), indent=1)
    return final, rep
