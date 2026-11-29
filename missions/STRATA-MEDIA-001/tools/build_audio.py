#!/usr/bin/env python3
"""
STRATA-MEDIA-001 — Phase 4 "Audio first".

1. Loads TTS voice-over clips (03_audio/vo/voNN.wav).
2. Word-level forced alignment with PocketSphinx (offline, PyPI-bundled en-US model)
   -> 03_audio/words.json   (substitute for whisper_words.json; Whisper weights unreachable)
3. Builds the real timeline from measured VO durations -> 02_plan/timeline.json
4. Captions -> 07_final/captions.srt (cue start = aligned first-word onset)
5. Synthesises an ORIGINAL procedural score (pad + felt-piano + reverb) and ambience
   (rain -> silence -> soft wind), ducks it under the voice, mixes, and runs a
   two-pass ffmpeg loudnorm to -14 LUFS / -1.5 dBTP -> 03_audio/mix_final.wav

Deterministic: fixed RNG seeds.
"""
import json, os, re, subprocess, sys, wave
import numpy as np
from scipy import signal
import pyloudnorm as pyln

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
CFG = json.load(open(P("02_plan", "timeline_config.json")))
SR = CFG["sample_rate"]


def sh(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def load_audio(path, sr):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def load_audio_st(path):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64).reshape(-1, 2)


def write_wav(path, x, sr):
    x = np.clip(x, -1, 1)
    if x.ndim == 1:
        x = x[:, None]
    pcm = (x * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(pcm.shape[1]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# --------------------------------------------------------------------------- alignment
def norm_token(t):
    return re.sub(r"[^a-z']", "", t.lower().replace("\u2019", "'"))


def align(path, text):
    from pocketsphinx import Decoder
    pcm16 = (np.clip(load_audio(path, 16000), -1, 1) * 32767).astype("<i2").tobytes()
    words = [norm_token(t) for t in text.split()]
    d = Decoder(samprate=16000, bestpath=False)
    d.set_align_text(" ".join(words))
    d.start_utt(); d.process_raw(pcm16, full_utt=True); d.end_utt()
    segs = [s for s in d.seg() if not s.word.startswith("<") and s.word not in ("[NOISE]",)]
    out = []
    for s in segs:
        w = re.sub(r"\(\d+\)$", "", s.word)
        out.append({"w": w, "start": s.start_frame / 100.0, "end": (s.end_frame + 1) / 100.0, "conf": round(float(s.prob if s.prob else 1.0), 3)})
    if len(out) != len(words):
        raise RuntimeError(f"alignment token mismatch for {path}: {len(out)} vs {len(words)}")
    for o, w in zip(out, words):
        if o["w"] != w:
            raise RuntimeError(f"alignment word mismatch {o['w']} != {w}")
    return out


# --------------------------------------------------------------------------- music synthesis
NOTE = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}


def hz(n):
    m = re.match(r"([A-G]#?)(\d)", n)
    return 440.0 * 2 ** ((NOTE[m.group(1)] + 12 * (int(m.group(2)) - 4)) / 12)


CHORDS = {
    "Am": (["A2", "E3", "A3", "C4", "E4"], ["A4", "C5", "E5", "B4"]),
    "F": (["F2", "C3", "F3", "A3", "C4"], ["A4", "C5", "F5", "G4"]),
    "C": (["C3", "G3", "C4", "E4", "G4"], ["G4", "C5", "E5", "D5"]),
    "G": (["G2", "D3", "G3", "B3", "D4"], ["B4", "D5", "G4", "A4"]),
    "Fadd9": (["F2", "C3", "F3", "A3", "G4"], ["A4", "C5", "G5", "F5"]),
    "Cmaj": (["C3", "G3", "C4", "E4", "G4", "D5"], ["E5", "G5", "C5", "D5"]),
}


def piano_note(f, dur, sr, vel):
    n = int(dur * sr); t = np.arange(n) / sr
    y = np.zeros(n)
    for k in range(1, 8):
        fk = f * k * (1 + 0.0004 * k * k)  # slight inharmonicity
        if fk > sr / 2.2: break
        tau = 1.6 / (k ** 0.8)
        y += (1.0 / k ** 1.6) * np.sin(2 * np.pi * fk * t) * np.exp(-t / tau)
    att = np.minimum(1, t / 0.008)
    # felt hammer: soften with lowpass
    b, a = signal.butter(2, min(0.99, 3200 / (sr / 2)))
    return vel * signal.lfilter(b, a, y * att)


def synth_music(T, sr, intensity_fn, endcard_start):
    rng = np.random.default_rng(7)
    n = int(T * sr); t = np.arange(n) / sr
    pad = np.zeros(n); pno = np.zeros(n)
    bar = 4.0
    prog = ["Am", "F", "C", "G", "Am", "F", "C", "G", "F", "C", "G", "Am", "Fadd9", "G", "Cmaj", "Cmaj"]
    nb = int(np.ceil(T / bar)) + 1
    for i in range(nb):
        name = prog[min(i, len(prog) - 1)]
        s0 = i * bar
        if s0 > T: break
        low, mel = CHORDS[name]
        # ---- pad: detuned sine pairs, slow attack/release, overlap 1.5s
        seg_len = bar + 2.5
        a, b_ = int(s0 * sr), min(n, int((s0 + seg_len) * sr))
        tt = np.arange(b_ - a) / sr
        env = np.minimum(1, tt / 1.6) * np.clip((seg_len - tt) / 2.0, 0, 1)
        y = np.zeros(b_ - a)
        for note in low:
            f = hz(note)
            for det in (-0.0018, 0.0018):
                y += np.sin(2 * np.pi * f * (1 + det) * tt + rng.uniform(0, 6.28)) * (0.5 if f < 150 else 0.35)
        pad[a:b_] += y * env * intensity_fn(s0 + bar / 2) ** 0.7
        # ---- piano: sparse early, denser as hope grows
        inten = intensity_fn(s0 + bar / 2)
        step = 2.0 if inten < 0.45 else (1.0 if inten < 0.8 else 1.0)
        k = 0
        for j in np.arange(0, bar, step):
            st = max(0.05, s0 + j + rng.uniform(-0.03, 0.03))
            if st >= T - 1: continue
            note = mel[k % len(mel)]; k += 1
            dur = 3.5
            yy = piano_note(hz(note), dur, sr, 0.55 + 0.35 * inten)
            a2 = int(st * sr); b2 = min(n, a2 + len(yy))
            pno[a2:b2] += yy[: b2 - a2]
            if inten > 0.75 and rng.random() < 0.6:   # soft lower octave doubling in hopeful section
                yy = piano_note(hz(note) / 2, dur, sr, 0.25)
                pno[a2:b2] += yy[: b2 - a2]
    # gentle lowpass on pad, warmth
    b, a = signal.butter(2, 1800 / (sr / 2)); pad = signal.lfilter(b, a, pad)
    dry = 0.55 * pad / (np.abs(pad).max() + 1e-9) + 0.9 * pno / (np.abs(pno).max() + 1e-9)
    # stereo reverb: exponentially decaying noise IR (2.8 s)
    irn = int(2.8 * sr); ti = np.arange(irn) / sr
    L = signal.fftconvolve(dry, rng.standard_normal(irn) * np.exp(-ti / 0.75), mode="full")[:n]
    R = signal.fftconvolve(dry, rng.standard_normal(irn) * np.exp(-ti / 0.75), mode="full")[:n]
    L /= np.abs(L).max(); R /= np.abs(R).max()
    st = np.stack([0.65 * dry + 0.55 * L, 0.65 * dry + 0.55 * R], axis=1)
    # final fade-out over last 2.5 s
    fo = np.clip((T - t) / 2.5, 0, 1) ** 1.5
    fi = np.clip(t / 1.5, 0, 1)
    return st * (fo * fi)[:, None]


def synth_ambience(T, sr, rain_end):
    rng = np.random.default_rng(11)
    n = int(T * sr); t = np.arange(n) / sr
    # rain: band-limited noise + sparse droplets
    w = rng.standard_normal((n, 2))
    b, a = signal.butter(2, [400 / (sr / 2), 5000 / (sr / 2)], btype="band")
    rain = signal.lfilter(b, a, w, axis=0)
    drops = np.zeros((n, 2))
    idx = rng.integers(0, n - 2000, size=int(T * 35))
    for i in idx:
        c = rng.integers(0, 2)
        L = 600
        drops[i:i + L, c] += rng.uniform(0.2, 1.0) * np.exp(-np.arange(L) / 90) * rng.standard_normal(L)
    b2, a2 = signal.butter(2, [1500 / (sr / 2), 7000 / (sr / 2)], btype="band")
    drops = signal.lfilter(b2, a2, drops, axis=0)
    rain = rain / np.abs(rain).max() + 0.6 * drops / (np.abs(drops).max() + 1e-9)
    renv = np.clip(t / 1.0, 0, 1) * np.clip((rain_end - t) / 3.5, 0, 1)
    # wind for hillside scenes: slowly modulated low band noise
    w2 = rng.standard_normal((n, 2))
    b3, a3 = signal.butter(2, [120 / (sr / 2), 900 / (sr / 2)], btype="band")
    wind = signal.lfilter(b3, a3, w2, axis=0)
    wind /= np.abs(wind).max()
    mod = 0.6 + 0.4 * np.sin(2 * np.pi * 0.09 * t + 1.3)
    return rain * renv[:, None], wind * mod[:, None]


def onepole(x, sr, att, rel):
    y = np.zeros_like(x); ga = np.exp(-1 / (att * sr)); gr = np.exp(-1 / (rel * sr)); v = 0.0
    for i in range(len(x)):
        g = ga if x[i] > v else gr
        v = g * v + (1 - g) * x[i]; y[i] = v
    return y


def loudnorm_two_pass(src, dst, I=-14.0, TP=-1.5, LRA=11.0):
    # Pre-stage: gain to ~target integrated loudness, then a brick-wall limiter at -2.7 dBFS so the
    # loudnorm second pass can stay in *linear* mode (no dynamic pumping).
    x = load_audio_st(src)
    gain = I - pyln.Meter(SR).integrated_loudness(x)
    lim = src.replace(".wav", "_lim.wav")
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", src, "-af",
                    f"volume={gain:.2f}dB,alimiter=limit=0.733:attack=3:release=60:level=false:asc=1",
                    "-c:a", "pcm_f32le", lim], check=True)
    src = lim
    flt = f"loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json"
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", src, "-af", flt, "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    flt2 = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true:print_format=json")
    r2 = subprocess.run([FFMPEG, "-hide_banner", "-y", "-i", src, "-af", flt2, "-ar", str(SR), "-c:a", "pcm_s24le", dst],
                        capture_output=True, text=True, check=True)
    m2 = json.loads(r2.stderr[r2.stderr.rfind("{"):r2.stderr.rfind("}") + 1])
    return m, m2


def srt_wrap(text, maxc=42):
    """Balanced 2-line wrap for cues longer than maxc characters (YouTube/BBC style)."""
    if len(text) <= maxc:
        return text
    w = text.split(); best = None
    for i in range(1, len(w)):
        a, b = " ".join(w[:i]), " ".join(w[i:])
        if len(a) <= maxc and len(b) <= maxc:
            sc = abs(len(a) - len(b))
            if best is None or sc < best[0]:
                best = (sc, a + "\n" + b)
    return best[1] if best else text


def srt_time(s):
    ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def main():
    for d in ("07_final", "05_render/cache", "06_qa/frames"):
        os.makedirs(P(d), exist_ok=True)
    lines = CFG["lines"]
    # ---- 1) load + align
    vo, words_all = {}, []
    t = CFG["vo_start"]
    for ln in lines:
        path = P("03_audio", "vo", ln["id"] + ".wav")
        x = load_audio(path, SR)
        al = align(path, ln["text"])
        ln["start"] = round(t, 3); ln["dur"] = round(len(x) / SR, 3); ln["end"] = round(t + len(x) / SR, 3)
        disp = ln["text"].split()
        ln["words"] = [{"text": d, "start": round(t + a["start"], 3), "end": round(t + a["end"], 3), "conf": a["conf"]}
                       for d, a in zip(disp, al)]
        words_all += [dict(w, line=ln["id"]) for w in ln["words"]]
        vo[ln["id"]] = (t, x)
        t = ln["end"] + ln["pause_after"]
    endcard_start = round(t, 3)
    ec = CFG["end_card"]
    T = round(endcard_start + ec["duration"], 3)
    T = round(np.ceil(T * CFG["fps"]) / CFG["fps"], 3)

    # ---- 2) shots: cut in the middle of the pause after `cut_after`
    byid = {l["id"]: l for l in lines}
    shots, prev = [], 0.0
    for i, s in enumerate(CFG["shots"]):
        l = byid[s["cut_after"]]
        nxt = lines[lines.index(l) + 1]["start"] if lines.index(l) + 1 < len(lines) else endcard_start
        end = endcard_start if i == len(CFG["shots"]) - 1 else round((l["end"] + nxt) / 2, 3)
        if s.get("cut_at_cue"):
            ws = l["words"]; k = len(" ".join(l["text"].split()[:0]).split())
            words_txt = [w["text"] for w in ws]; cue_first = s["cut_at_cue"].split()
            for j in range(1, len(ws)):
                if words_txt[j:j + len(cue_first)] == cue_first:
                    end = round((ws[j - 1]["end"] + ws[j]["start"]) / 2, 3); break
            else:
                raise RuntimeError("cue not found: " + s["cut_at_cue"])
        shots.append(dict(s, start=round(prev, 3), end=end)); prev = end

    # ---- 3) caption cues
    cues = []
    for ln in lines:
        wi = 0
        for ctext in ln["cues"]:
            n = len(ctext.split())
            ws = ln["words"][wi:wi + n]; wi += n
            assert " ".join(w["text"] for w in ws) == ctext, (ctext, ws)
            cues.append({"text": ctext, "start": ws[0]["start"], "last_word_end": ws[-1]["end"], "words": ws, "line": ln["id"]})
        assert wi == len(ln["words"])
    for i, c in enumerate(cues):
        nxt = cues[i + 1]["start"] if i + 1 < len(cues) else endcard_start
        hold = c["last_word_end"] + 0.45
        c["end"] = round(min(nxt - 0.04, max(hold, c["last_word_end"] + 0.25)) if nxt - c["last_word_end"] < 0.9 else hold, 3)
        c["end"] = round(min(c["end"], nxt - 0.04), 3)
    key = set(CFG["key_words"])

    timeline = {"fps": CFG["fps"], "width": CFG["width"], "height": CFG["height"], "duration": T,
                "endcard_start": endcard_start, "endcard": ec, "crossfade": CFG["crossfade"],
                "lines": [{k: l[k] for k in ("id", "scene", "start", "end", "dur", "text")} for l in lines],
                "shots": shots, "cues": cues, "key_words": sorted(key)}
    json.dump(timeline, open(P("02_plan", "timeline.json"), "w"), indent=1)
    json.dump({"engine": "pocketsphinx 5.1.1 forced alignment (en-us acoustic model, 10 ms frames)",
               "words": words_all}, open(P("03_audio", "words.json"), "w"), indent=1)

    # SRT: narration cues + end-card support message (on-screen text, kept as a cue for accessibility)
    with open(P("07_final", "captions.srt"), "w") as f:
        k = 1
        for c in cues:
            f.write(f"{k}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{srt_wrap(c['text'])}\n\n"); k += 1
        es = endcard_start + ec["text_fade_in"]
        f.write(f"{k}\n{srt_time(es)} --> {srt_time(T - ec['fade_out'])}\n[On-screen support message]\n{ec['text']}\n\n")

    # ---- 4) stems
    n = int(T * SR); tt = np.arange(n) / SR
    voice = np.zeros(n)
    for lid, (st, x) in vo.items():
        a = int(round(st * SR)); voice[a:a + len(x)] += x[: max(0, min(len(x), n - a))]
    b, a = signal.butter(2, 70 / (SR / 2), btype="high"); voice = signal.lfilter(b, a, voice)

    scene_of = lambda s: 1 if s < shots[2]["start"] else 2 if s < shots[4]["start"] else 3 if s < shots[6]["start"] else 4
    def intensity(s):
        # emotional arc: loneliness(0.25) -> understanding(0.35) -> transformation(0.6) -> hope(0.85) -> peace(1.0)
        pts = [(0, 0.22), (shots[2]["start"], 0.32), (shots[4]["start"], 0.55), (shots[6]["start"], 0.82), (endcard_start, 1.0), (T, 0.9)]
        xs, ys = zip(*pts); return float(np.interp(s, xs, ys))
    music = synth_music(T, SR, intensity, endcard_start)
    rain, wind = synth_ambience(T, SR, rain_end=shots[4]["start"] + 1.5)
    wenv = np.clip((tt - shots[6]["start"] + 1.0) / 2.0, 0, 1) * np.clip((T - tt) / 2.5, 0, 1)
    wind = wind * wenv[:, None]

    meter = pyln.Meter(SR)
    def set_lufs(x, target):
        cur = meter.integrated_loudness(x if x.ndim > 1 else x[:, None])
        return x * 10 ** ((target - cur) / 20), cur
    vmask = np.abs(voice) > 1e-4
    v_active = voice[vmask]
    gv = 10 ** ((-16.0 - meter.integrated_loudness(v_active[:, None])) / 20); voice *= gv
    # music swell: intensity-shaped gain (+6 dB from start to end card)
    mgain = 10 ** ((-6 + 6 * np.array([intensity(s) for s in tt[::480]])) / 20)
    mgain = np.interp(tt, tt[::480], mgain)
    music, _ = set_lufs(music, -23.0); music *= mgain[:, None]
    # rain level measured only over the section where it is present (scenes 1-2)
    rain = rain * 10 ** ((-31.0 - meter.integrated_loudness(rain[: int(shots[3]["end"] * SR)])) / 20)
    wind = wind * 10 ** ((-36.0 - meter.integrated_loudness(wind[int(shots[6]["start"] * SR):] + 1e-9)) / 20)

    # ---- 5) ducking (sidechain from voice): -12 dB music, -5 dB ambience, attack 80 ms / release 450 ms
    hop = 240
    env = np.sqrt(np.maximum(0, signal.convolve(voice ** 2, np.ones(1440) / 1440, mode="same")))[::hop]
    active = (env > 10 ** (-45 / 20)).astype(float)
    sm = onepole(active, SR / hop, 0.08, 0.45)
    sm = np.interp(tt, tt[::hop][: len(sm)], sm)
    music *= (10 ** (-12 * sm / 20))[:, None]
    amb = (rain + wind) * (10 ** (-5 * sm / 20))[:, None]

    mix = voice[:, None] * np.array([[1.0, 1.0]]) + music + amb
    # 20 ms fades at the edges
    mix[: int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))[:, None]
    os.makedirs(P("05_render", "cache"), exist_ok=True)
    pre = P("05_render", "cache", "mix_pre.wav")
    write_wav(pre, mix / max(1.0, np.abs(mix).max() / 0.89), SR)
    for name, x in (("stem_voice.wav", voice), ("stem_music.wav", music), ("stem_ambience.wav", amb)):
        write_wav(P("05_render", "cache", name), x, SR)
    m1, m2 = loudnorm_two_pass(pre, P("03_audio", "mix_final.wav"))
    json.dump({"pass1_measured": m1, "pass2_result": m2, "duration": T, "endcard_start": endcard_start},
              open(P("03_audio", "loudnorm_report.json"), "w"), indent=1)
    print(json.dumps({"duration": T, "endcard_start": endcard_start, "pass2_output_i": m2.get("output_i"),
                      "pass2_output_tp": m2.get("output_tp"), "normalization_type": m2.get("normalization_type"),
                      "shots": [(s["id"], s["start"], s["end"]) for s in shots]}, indent=1))


if __name__ == "__main__":
    main()
