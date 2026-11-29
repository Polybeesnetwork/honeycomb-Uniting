#!/usr/bin/env python3
"""
THE SECOND CUP — audio + caption build.

1. Forced-aligns the three narration clips (PocketSphinx, offline) -> 03_audio/words.json (absolute times)
2. Caption cues -> 02_plan/cues.json (renderer, word-lit captions) and 07_final/captions.srt
3. ORIGINAL procedural score written to the picture (felt piano + pad, B minor -> D major), with
   synthesised foley locked to story.py events: teapot pours, ceramic clinks, footsteps, watering,
   doorbell, door latch/creak, rain (follows k_rain), birds (after the rain stops), bloom shimmer.
4. Voice-keyed ducking, mix, two-pass loudnorm (-14 LUFS, TP <= -1.5 dBTP, linear) -> 03_audio/mix_final.wav

Reuses the generic DSP helpers from STRATA-MEDIA-001/tools/build_audio.py (align, piano_note, loudnorm).
Deterministic: fixed RNG seeds.
"""
import json, os, re, subprocess, sys
import numpy as np
from scipy import signal
import pyloudnorm as pyln

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "STRATA-MEDIA-001", "tools"))
import story as S
import build_audio as B1          # STRATA-MEDIA-001 helpers

ROOT = os.path.abspath(os.path.join(HERE, ".."))
P = lambda *a: os.path.join(ROOT, *a)
SR = 48000
T = S.T_END
N = int(T * SR)
tt = np.arange(N) / SR
rng = np.random.default_rng(2002)


def place(buf, x, t0, gain=1.0):
    a = int(t0 * SR)
    if a >= len(buf):
        return
    b = min(len(buf), a + len(x))
    buf[a:b] += gain * x[: b - a]


def pan(x, p):          # p -1..1
    return np.stack([x * np.sqrt((1 - p) / 2), x * np.sqrt((1 + p) / 2)], axis=1)


def bp(x, lo, hi, order=2):
    b, a = signal.butter(order, [lo / (SR / 2), hi / (SR / 2)], btype="band")
    return signal.lfilter(b, a, x, axis=0)


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2))
    return signal.lfilter(b, a, x, axis=0)


# ----------------------------------------------------------------------------- 1-2 alignment & captions
def build_words_and_cues():
    words = {}
    for k, text in S.VO_TEXT.items():
        al = B1.align(P("03_audio", "vo", f"{k}.wav"), text)
        # PocketSphinx sometimes pins the first word to 0.00 s (absorbing the TTS leading silence).
        # Refine the FIRST word onset only, with a leading-silence detector (5 ms RMS, -45 dB re clip peak).
        x = B1.load_audio(P("03_audio", "vo", f"{k}.wav"), 16000)
        e = 20 * np.log10(np.sqrt(np.convolve(x ** 2, np.ones(80) / 80, "same")[::80]) + 1e-9)
        lead = float(np.argmax(e > e.max() - 45) * 0.005)
        if lead > al[0]["start"]:
            al[0]["start_aligner"] = al[0]["start"]; al[0]["start"] = round(lead, 3)
        toks = text.split()
        words[k] = [dict(text=tok, w=a["w"], start=round(S.VO_AT[k] + a["start"], 3),
                         end=round(S.VO_AT[k] + a["end"], 3), conf=a["conf"],
                         **({"start_aligner": round(S.VO_AT[k] + a["start_aligner"], 3)} if "start_aligner" in a else {})) for tok, a in zip(toks, al)]
    json.dump(words, open(P("03_audio", "words.json"), "w"), indent=1)
    cues, used = [], {k: 0 for k in words}
    for k, text in S.CUES:
        n = len(text.split())
        ws = words[k][used[k]: used[k] + n]; used[k] += n
        assert " ".join(w["text"] for w in ws) == text, (text, ws)
        cues.append(dict(clip=k, text=text, start=ws[0]["start"], end=ws[-1]["end"] + 0.45,
                         words=[dict(text=w["text"], start=w["start"], end=w["end"]) for w in ws]))
    for a, b in zip(cues, cues[1:]):
        a["end"] = round(min(a["end"], b["start"] - 0.08), 3)
    os.makedirs(P("02_plan"), exist_ok=True); os.makedirs(P("07_final"), exist_ok=True)
    json.dump(cues, open(P("02_plan", "cues.json"), "w"), indent=1)
    with open(P("07_final", "captions.srt"), "w") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{B1.srt_time(c['start'])} --> {B1.srt_time(c['end'])}\n{B1.srt_wrap(c['text'])}\n\n")
        f.write(f"{len(cues) + 1}\n{B1.srt_time(S.EC0 + 0.6)} --> {B1.srt_time(T - 0.5)}\n"
                "If you feel hopeless or think about harming yourself,\n"
                "please reach out to a trusted person or a local crisis helpline.\n"
                "You deserve support.\n\n")
    assert "If you feel hopeless or think about harming yourself, please reach out to a trusted person or a local crisis helpline. You deserve support." == S.END_TEXT
    return words, cues


# ----------------------------------------------------------------------------- 3 score
CH = {   # (pad/bass voicing, melody pool)
    "Bm": (["B1", "F#2", "B2", "D3", "F#3"], ["F#4", "B4", "D5", "C#5"]),
    "G": (["G1", "D2", "G2", "B2", "D3"], ["B4", "D5", "F#4", "G4"]),
    "D": (["D2", "A2", "D3", "F#3", "A3"], ["A4", "D5", "F#5", "E5"]),
    "A": (["A1", "E2", "A2", "C#3", "E3"], ["C#5", "E5", "A4", "B4"]),
    "Em": (["E2", "B2", "E3", "G3", "B3"], ["G4", "B4", "E5", "D5"]),
    "Gmaj7": (["G1", "D2", "G2", "B2", "F#3"], ["F#5", "D5", "B4", "A4"]),
    "Dadd9": (["D2", "A2", "D3", "F#3", "E4"], ["F#5", "A5", "E5", "D5"]),
}
# (start, chord, piano density: notes per second, velocity)
PROG = [(0.0, "Bm", 0.35, 0.45), (4.0, "G", 0.5, 0.5), (8.0, "D", 0.5, 0.5), (11.4, "A", 0.3, 0.42),
        (14.5, "Bm", 0.25, 0.4), (18.8, "G", 0.3, 0.42), (22.6, "Em", 3.0, 0.32), (25.3, "A", 3.0, 0.32),
        (28.0, "Bm", 0.0, 0.0), (30.6, "G", 0.25, 0.45), (33.8, "G", 0.6, 0.5), (37.4, "D", 0.6, 0.5),
        (41.5, "Em", 1.0, 0.5), (44.0, "G", 1.5, 0.55), (46.5, "A", 2.0, 0.58), (49.0, "Dadd9", 0.8, 0.6),
        (52.0, "Gmaj7", 0.5, 0.5), (55.2, "D", 0.7, 0.55), (58.4, "A", 0.5, 0.5), (60.6, "D", 0.4, 0.5),
        (62.4, "G", 0.3, 0.42), (66.4, "D", 0.25, 0.4), (71.0, "D", 0.0, 0.0)]


def score():
    pad = np.zeros(N); pno = np.zeros(N)
    r = np.random.default_rng(7)
    for i, (s0, name, dens, vel) in enumerate(PROG):
        s1 = PROG[i + 1][0] if i + 1 < len(PROG) else T
        low, mel = CH[name]
        seg = (s1 - s0) + 2.2
        a, b = int(s0 * SR), min(N, int((s0 + seg) * SR))
        t = np.arange(b - a) / SR
        env = np.minimum(1, t / 1.4) * np.clip((seg - t) / 1.8, 0, 1)
        y = np.zeros(b - a)
        lvl = 0.55 if 28.0 <= s0 < 30.6 else 1.0          # "the turn": near silence, held low pad
        for note in low:
            f = B1.hz(note)
            for det in (-0.0017, 0.0017):
                y += np.sin(2 * np.pi * f * (1 + det) * t + r.uniform(0, 6.28)) * (0.5 if f < 140 else 0.3)
        pad[a:b] += y * env * lvl
        if dens <= 0:
            continue
        step = 1.0 / dens
        k = 0
        for st in np.arange(s0 + 0.05, s1 - 0.05, step):
            if st > T - 3:
                break
            note = mel[k % len(mel)] if dens < 2.5 else mel[[0, 1, 2, 1][k % 4]]   # ostinato in time-lapse
            k += 1
            yy = B1.piano_note(B1.hz(note), 3.2 if dens < 2.5 else 1.2, SR, vel * (0.85 + 0.15 * r.random()))
            place(pno, yy, st + r.uniform(-0.02, 0.02))
            if name in ("Dadd9", "D") and s0 >= 49 and r.random() < 0.5:
                place(pno, B1.piano_note(B1.hz(note) / 2, 3.2, SR, 0.22), st)
    # single "lifting her head" note at 30.6 and resolution note when the mug is handed over (57.0)
    for t0, n_, v in ((30.62, "D5", 0.55), (57.0, "F#5", 0.6), (57.0, "D4", 0.35)):
        place(pno, B1.piano_note(B1.hz(n_), 4.0, SR, v), t0)
    pad = lp(pad, 1700)
    dry = 0.5 * pad / (np.abs(pad).max() + 1e-9) + 0.9 * pno / (np.abs(pno).max() + 1e-9)
    irn = int(2.6 * SR); ti = np.arange(irn) / SR
    L = signal.fftconvolve(dry, r.standard_normal(irn) * np.exp(-ti / 0.7), mode="full")[:N]
    R = signal.fftconvolve(dry, r.standard_normal(irn) * np.exp(-ti / 0.7), mode="full")[:N]
    L /= np.abs(L).max(); R /= np.abs(R).max()
    st = np.stack([0.65 * dry + 0.5 * L, 0.65 * dry + 0.5 * R], axis=1)
    fade = np.clip(tt / 1.2, 0, 1) * np.clip((T - tt) / 3.0, 0, 1) ** 1.5
    return st * fade[:, None]


# ----------------------------------------------------------------------------- foley (all synthesised)
def clink(f0=2300, d=0.22, g=1.0):
    t = np.arange(int(d * SR)) / SR
    y = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t / (d * dd)) for m, a, dd in
            ((1, 1, 0.35), (1.47, 0.6, 0.25), (2.31, 0.35, 0.18), (3.1, 0.2, 0.12)))
    y = y + 0.3 * np.exp(-t / 0.004) * rng.standard_normal(len(t))
    return g * y / np.abs(y).max()


def thud(g=1.0):
    t = np.arange(int(0.12 * SR)) / SR
    y = lp(rng.standard_normal(len(t)), 260) * np.exp(-t / 0.025) + 0.5 * np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.03)
    return g * y / np.abs(y).max()


def pour(d, f_lo, f_hi, g=1.0):
    n = int(d * SR); t = np.arange(n) / SR
    noise = bp(rng.standard_normal(n), 500, 4200)
    gurgle = 0.6 + 0.4 * np.sin(2 * np.pi * (9 + 3 * np.sin(2 * np.pi * 0.7 * t)) * t)
    f = f_lo + (f_hi - f_lo) * (t / d)                    # cavity resonance rises as the cup fills
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * rng.random(n)) * 0.35
    env = np.minimum(1, t / 0.12) * np.clip((d - t) / 0.25, 0, 1)
    y = (noise / np.abs(noise).max() * gurgle + bp(tone, 300, 3000)) * env
    return g * y / np.abs(y).max()


def bell(f, d=2.2, g=1.0):
    t = np.arange(int(d * SR)) / SR
    y = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t / (d * dd)) for m, a, dd in
            ((1, 1, 0.4), (2.76, 0.4, 0.2), (5.4, 0.2, 0.1), (2.0, 0.3, 0.3)))
    return g * y * np.minimum(1, t / 0.003) / np.abs(y).max()


def creak(d=1.1, g=1.0):
    n = int(d * SR); t = np.arange(n) / SR
    f = 170 + 70 * np.sin(np.pi * t / d) + 15 * np.sin(2 * np.pi * 3.3 * t)
    ph = np.cumsum(f) / SR
    saw = 2 * (ph % 1) - 1
    y = bp(saw * (0.6 + 0.4 * rng.random(n)), 300, 2400) * np.sin(np.pi * t / d) ** 2
    return g * y / np.abs(y).max()


def chirp_group():
    out = np.zeros(int(0.6 * SR))
    tpos = 0
    for _ in range(int(rng.integers(2, 5))):
        d = rng.uniform(0.05, 0.1); n = int(d * SR); t = np.arange(n) / SR
        f = rng.uniform(3200, 4600) + rng.uniform(-1500, 1500) * t / d
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) ** 2
        a = int(tpos * SR); out[a:a + n] += y[: len(out) - a]
        tpos += d + rng.uniform(0.02, 0.08)
    return out


def foley():
    fx = np.zeros((N, 2))
    # teapot: lift, two pours, set down
    place(fx, pan(clink(1500, 0.18, 0.35), -0.1), 2.5)
    place(fx, pan(pour(1.6, 650, 1250, 0.55), 0.05), 3.9)
    place(fx, pan(pour(1.3, 650, 1250, 0.55), 0.15), 7.2)
    place(fx, pan(clink(1500, 0.2, 0.45), -0.1), 9.9)
    # mug pickups / set-downs / pour into the plant
    for t0, g, p in ((15.0, 0.4, 0.05), (22.2, 0.5, 0.05), (36.0, 0.45, 0.2), (40.8, 0.45, 0.3)):
        place(fx, pan(clink(2300 if t0 < 30 else 2000, 0.22, g), p), t0)
    place(fx, pan(lp(pour(2.0, 400, 520, 0.38), 2500), 0.35), 37.4)
    # footsteps (kitchen walk 33.8-35.3; hallway approach before the doorbell)
    for i in range(4):
        place(fx, pan(thud(0.5), 0.1 + 0.08 * i), 33.85 + i * 0.375)
    for i in range(3):
        place(fx, pan(thud(0.32), -0.2), 51.4 + i * 0.42)
    # doorbell (two-tone), latch + creak, neighbour's mug taken
    place(fx, pan(bell(659.3, 2.0, 0.35), 0.4), 52.75)
    place(fx, pan(bell(523.3, 2.4, 0.35), 0.4), 53.25)
    place(fx, pan(clink(900, 0.08, 0.5), 0.45), 53.95)
    place(fx, pan(creak(1.2, 0.18), 0.45), 54.0)
    place(fx, pan(clink(2100, 0.2, 0.35), 0.3), 57.2)
    # bloom shimmer (high bell arpeggio) as the flower opens
    for i, f in enumerate((1174.7, 1480.0, 1760.0, 2349.3)):
        place(fx, pan(bell(f, 2.6, 0.12), 0.3), 47.7 + i * 0.45)
    return fx


def ambience():
    # rain, enveloped by the picture's rain channel
    w = rng.standard_normal((N, 2))
    rain = bp(w, 400, 5200); rain /= np.abs(rain).max()
    drops = np.zeros((N, 2))
    for i in rng.integers(0, N - 2000, size=int(T * 30)):
        L = 500; drops[i:i + L, rng.integers(0, 2)] += rng.uniform(0.2, 1) * np.exp(-np.arange(L) / 80) * rng.standard_normal(L)
    drops = bp(drops, 1500, 7000); drops /= np.abs(drops).max() + 1e-9
    renv = np.array([S.k_rain(x) for x in np.arange(0, T, 0.01)])
    renv = np.interp(tt, np.arange(len(renv)) * 0.01, renv)
    renv *= np.clip(tt / 1.0, 0, 1) * (tt < S.HALL_CUT + 0.4)
    amb = (rain + 0.6 * drops) * renv[:, None]
    # birds after the rain stops (kitchen only)
    birds = np.zeros((N, 2))
    t0 = 29.0
    while t0 < S.HALL_CUT - 1:
        place(birds, pan(chirp_group(), rng.uniform(0.3, 0.9)), t0, rng.uniform(0.3, 1.0))
        t0 += rng.uniform(1.2, 3.2)
    birds = bp(birds, 2000, 8000)
    # room tone
    room = lp(rng.standard_normal((N, 2)), 400); room /= np.abs(room).max()
    return amb, birds, room


# ----------------------------------------------------------------------------- 4 mix
def measure(path):
    """Integrated LUFS + true peak (dBTP) via ffmpeg ebur128."""
    r = subprocess.run([B1.FFMPEG, "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    summ = r[r.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1))
    return I, tp


def master(src, dst, I_t=-14.0, tp_max=-1.5):
    """Pre-gain + brick-wall limiter, then one exact *linear* make-up gain to the target.
    The limiter ceiling is lowered until the make-up gain keeps true peak <= tp_max - 0.3 dB."""
    x = B1.load_audio_st(src)
    g0 = I_t - pyln.Meter(SR).integrated_loudness(x)
    tmp = src.replace(".wav", "_lim.wav")
    for ceil_db in (-3.0, -3.5, -4.0, -4.5, -5.0, -6.0):
        subprocess.run([B1.FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", src, "-af",
                        f"volume={g0 + 1.0:.2f}dB,alimiter=limit={10 ** (ceil_db / 20):.4f}:attack=3:release=80:level=false:asc=1",
                        "-c:a", "pcm_f32le", tmp], check=True)
        I1, tp1 = measure(tmp)
        g1 = I_t - I1
        if tp1 + g1 <= tp_max - 0.3:
            break
    subprocess.run([B1.FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", tmp, "-af", f"volume={g1:.3f}dB",
                    "-ar", str(SR), "-c:a", "pcm_s24le", dst], check=True)
    I2, tp2 = measure(dst)
    return dict(limiter_ceiling_db=ceil_db, pre_gain_db=round(g0 + 1.0, 2), makeup_gain_db=round(g1, 3),
                post_limiter=dict(I=I1, TP=tp1), output=dict(I=I2, TP=tp2), mode="linear make-up after limiter")


def main():
    words, cues = build_words_and_cues()
    vo = np.zeros((N, 2))
    for k, t0 in S.VO_AT.items():
        x = B1.load_audio(P("03_audio", "vo", f"{k}.wav"), SR)
        place(vo, np.stack([x, x], 1), t0)
    music = score(); fx = foley(); amb, birds, room = ambience()
    # voice-keyed duck (envelope follower on VO)
    env = B1.onepole(np.abs(vo[:, 0]), SR, 0.03, 0.5)
    duck = 1 - 0.80 * np.clip(env / (env.max() * 0.25), 0, 1)          # ~ -14 dB under speech
    m = 0.55 * music * duck[:, None]
    mix = (0.95 * vo + m + 0.32 * fx * (0.6 + 0.4 * duck[:, None]) + 0.08 * amb * duck[:, None]
           + 0.05 * birds + 0.004 * room)
    pre = P("03_audio", "mix_pre.wav")
    mix = mix / max(1.0, np.abs(mix).max() / 0.95)
    B1.write_wav(pre, mix, SR)
    m1 = master(pre, P("03_audio", "mix_final.wav")); m2 = m1["output"]
    # stems-based balance metrics
    meter = pyln.Meter(SR)
    sp = np.abs(vo[:, 0]) > 1e-4
    sp = np.convolve(sp, np.ones(SR // 10), "same") > 0
    bed = (mix - 0.95 * vo)
    rep = dict(master=m1,
               vo_lufs_in_speech=round(meter.integrated_loudness(0.95 * vo[sp]), 2),
               bed_lufs_in_speech=round(meter.integrated_loudness(bed[sp]), 2),
               duck_depth_db=round(-20 * np.log10(duck.min()), 2),
               cues=[(c["text"], c["start"], c["end"]) for c in cues])
    rep["limiter_max_gain_reduction_db"] = round(20 * np.log10(np.abs(mix).max()) + m1["pre_gain_db"] - m1["limiter_ceiling_db"], 2)
    rep["voice_over_bed_db"] = round(rep["vo_lufs_in_speech"] - rep["bed_lufs_in_speech"], 2)
    json.dump(rep, open(P("03_audio", "loudnorm_report.json"), "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ("vo_lufs_in_speech", "bed_lufs_in_speech", "voice_over_bed_db", "duck_depth_db", "limiter_max_gain_reduction_db")}))
    print("master:", m1)


if __name__ == "__main__":
    main()
