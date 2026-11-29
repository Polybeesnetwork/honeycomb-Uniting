"""Audio I/O + DSP primitives (ffmpeg-backed decode, numpy/scipy processing). Harvested from STRATA-MEDIA-001/002."""
import os, re, subprocess, wave
import numpy as np
from scipy import signal

SR = 48000
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")


def load_audio(path, sr=SR):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def load_audio_st(path, sr=SR):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64).reshape(-1, 2)


def write_wav(path, x, sr=SR):
    x = np.clip(x, -1, 1)
    if x.ndim == 1:
        x = x[:, None]
    pcm = (x * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(pcm.shape[1]); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())


def place(buf, x, t0, gain=1.0, sr=SR):
    a = int(t0 * sr)
    if a >= len(buf) or a + len(x) <= 0:
        return
    s = max(0, -a); a = max(0, a)
    b = min(len(buf), a + len(x) - s)
    buf[a:b] += gain * x[s: s + b - a]


def pan(x, p):
    return np.stack([x * np.sqrt((1 - p) / 2), x * np.sqrt((1 + p) / 2)], axis=1)


def bp(x, lo, hi, order=2, sr=SR):
    b, a = signal.butter(order, [lo / (sr / 2), hi / (sr / 2)], btype="band")
    return signal.lfilter(b, a, x, axis=0)


def lp(x, f, order=2, sr=SR):
    b, a = signal.butter(order, f / (sr / 2))
    return signal.lfilter(b, a, x, axis=0)


def onepole(x, sr, att, rel):
    """Asymmetric envelope follower (attack/release seconds)."""
    y = np.zeros_like(x); ga = np.exp(-1 / (att * sr)); gr = np.exp(-1 / (rel * sr)); v = 0.0
    for i in range(len(x)):
        g = ga if x[i] > v else gr
        v = g * v + (1 - g) * x[i]; y[i] = v
    return y


def measure(path):
    """Integrated LUFS, LRA and true peak (dBTP) via ffmpeg ebur128."""
    r = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    s = r[r.rfind("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"LRA:\s+(-?[\d.]+) LU", s).group(1)),
            float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1)))


def master(src, dst, I_t=-14.0, tp_max=-1.5, sr=SR):
    """Pre-gain + brick-wall limiter, then ONE exact linear make-up gain to the target loudness.
    Ceiling lowered until make-up keeps true peak <= tp_max - 0.3 dB. (No dynamic loudnorm.)"""
    import pyloudnorm as pyln
    x = load_audio_st(src, sr)
    g0 = I_t - pyln.Meter(sr).integrated_loudness(x)
    tmp = src.replace(".wav", "_lim.wav")
    for ceil_db in (-3.0, -3.5, -4.0, -4.5, -5.0, -6.0):
        subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", src, "-af",
                        f"volume={g0 + 1.0:.2f}dB,alimiter=limit={10 ** (ceil_db / 20):.4f}:attack=3:release=80:level=false:asc=1",
                        "-c:a", "pcm_f32le", tmp], check=True)
        I1, _, tp1 = measure(tmp)
        g1 = I_t - I1
        if tp1 + g1 <= tp_max - 0.3:
            break
    subprocess.run([FFMPEG, "-hide_banner", "-v", "error", "-y", "-i", tmp, "-af", f"volume={g1:.3f}dB", "-ar", str(sr), "-c:a", "pcm_s24le", dst], check=True)
    I2, lra, tp2 = measure(dst)
    return dict(limiter_ceiling_db=ceil_db, pre_gain_db=round(float(g0) + 1.0, 2), makeup_gain_db=round(float(g1), 3),
                output=dict(I=I2, LRA=lra, TP=tp2), mode="linear make-up after limiter")
