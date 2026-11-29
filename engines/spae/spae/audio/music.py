"""
Procedural music: felt-piano model + detuned pad + noise-IR stereo reverb, scored from a progression spec.

progression: [[time, chord, piano_density_notes_per_s, velocity, {optional: pad_level, low, mel}], ...]
  chord names: root (C..B with #/b) + quality: "" maj, "m", "7", "maj7", "m7", "add9", "sus2", "sus4", "dim"
  density >= 2.5 switches to an arpeggiated ostinato (e.g. time-lapse)
accents: [[time, note, velocity, duration?], ...]   single notes on story moments
All original synthesis, no samples. Deterministic (seed).
"""
import re
import numpy as np
from scipy import signal
from .dsp import SR, place, lp

PC = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
NOTE_RE = re.compile(r"^([A-G][#b]?)(-?\d)$")


def midi(note):
    m = NOTE_RE.match(note)
    return 12 * (int(m.group(2)) + 1) + PC[m.group(1)]


def hz_m(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def hz(note):
    return hz_m(midi(note))


def chord_voicing(name):
    """-> (low midi list, melody midi list). Bass placed in G1..F#2; melody pool [5th, root, 3rd, colour tone]."""
    m = re.match(r"^([A-G][#b]?)(.*)$", name)
    root, q = PC[m.group(1)], m.group(2)
    bass = 31 + (root - 7) % 12
    third = 3 if q.startswith("m") and not q.startswith("maj") else 4
    if q.startswith("sus2"):
        third = 2
    if q.startswith("sus4"):
        third = 5
    fifth = 6 if q == "dim" else 7
    low = [bass, bass + fifth, bass + 12, bass + 12 + third, bass + 12 + fifth]
    colour = 2
    if q in ("maj7",):
        low[4] = bass + 23; colour = 11
    elif q in ("7", "m7"):
        low[4] = bass + 22; colour = 10
    elif q == "add9":
        low[4] = bass + 26
    mel = [bass + 24 + fifth, bass + 36, bass + 36 + third, bass + 36 + colour]
    return low, mel


def piano_note(f, dur, sr, vel):
    n = int(dur * sr); t = np.arange(n) / sr
    y = np.zeros(n)
    for k in range(1, 8):
        fk = f * k * (1 + 0.0004 * k * k)
        if fk > sr / 2.2:
            break
        y += (1.0 / k ** 1.6) * np.sin(2 * np.pi * fk * t) * np.exp(-t / (1.6 / (k ** 0.8)))
    att = np.minimum(1, t / 0.008)
    b, a = signal.butter(2, min(0.99, 3200 / (sr / 2)))
    return vel * signal.lfilter(b, a, y * att)


def score(progression, T, accents=(), seed=7, sr=SR, reverb_s=2.6, fade_out=3.0):
    N = int(T * sr); tt = np.arange(N) / sr
    pad = np.zeros(N); pno = np.zeros(N)
    r = np.random.default_rng(seed)
    for i, row in enumerate(progression):
        s0, name, dens, vel = row[:4]
        opt = row[4] if len(row) > 4 else {}
        s1 = progression[i + 1][0] if i + 1 < len(progression) else T
        low, mel = chord_voicing(name)
        low = [midi(n) for n in opt["low"]] if "low" in opt else low
        mel = [midi(n) for n in opt["mel"]] if "mel" in opt else mel
        seg = (s1 - s0) + 2.2
        a, b = int(s0 * sr), min(N, int((s0 + seg) * sr))
        t = np.arange(b - a) / sr
        env = np.minimum(1, t / 1.4) * np.clip((seg - t) / 1.8, 0, 1)
        y = np.zeros(b - a)
        for m in low:
            f = hz_m(m)
            for det in (-0.0017, 0.0017):
                y += np.sin(2 * np.pi * f * (1 + det) * t + r.uniform(0, 6.28)) * (0.5 if f < 140 else 0.3)
        pad[a:b] += y * env * opt.get("pad_level", 1.0)
        if dens <= 0:
            continue
        k = 0
        for st in np.arange(s0 + 0.05, s1 - 0.05, 1.0 / dens):
            if st > T - 3:
                break
            m = mel[k % len(mel)] if dens < 2.5 else mel[[0, 1, 2, 1][k % 4]]
            k += 1
            place(pno, piano_note(hz_m(m), 3.2 if dens < 2.5 else 1.2, sr, vel * (0.85 + 0.15 * r.random())), st + r.uniform(-0.02, 0.02), sr=sr)
            if opt.get("octave_doubling") and r.random() < 0.5:
                place(pno, piano_note(hz_m(m) / 2, 3.2, sr, 0.22), st, sr=sr)
    for acc in accents:
        place(pno, piano_note(hz(acc[1]), acc[3] if len(acc) > 3 else 4.0, sr, acc[2]), acc[0], sr=sr)
    pad = lp(pad, 1700, sr=sr)
    dry = 0.5 * pad / (np.abs(pad).max() + 1e-9) + 0.9 * pno / (np.abs(pno).max() + 1e-9)
    irn = int(reverb_s * sr); ti = np.arange(irn) / sr
    L = signal.fftconvolve(dry, r.standard_normal(irn) * np.exp(-ti / 0.7), mode="full")[:N]
    R_ = signal.fftconvolve(dry, r.standard_normal(irn) * np.exp(-ti / 0.7), mode="full")[:N]
    L /= np.abs(L).max() + 1e-9; R_ /= np.abs(R_).max() + 1e-9
    st = np.stack([0.65 * dry + 0.5 * L, 0.65 * dry + 0.5 * R_], axis=1)
    fade = np.clip(tt / 1.2, 0, 1) * np.clip((T - tt) / fade_out, 0, 1) ** 1.5
    return st * fade[:, None]
