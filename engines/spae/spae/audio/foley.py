"""
Procedural Foley library — every sound is synthesised (no samples, no licences needed).

Event list format (timeline audio.foley):  {"type": "clink", "t": 2.5 | "@n1:one", "gain": 0.4, "pan": -0.1, ...params}
Baseline types: clink, thud (footstep), pour, bell, creak, chirps (bird group)
New in v0.1:    pop (object appears), ding (correct answer), whoosh (transition), sparkle (bell arpeggio), tick
"""
import numpy as np
from .dsp import SR, place, pan, bp, lp


class Foley:
    def __init__(self, seed=2002, sr=SR):
        self.rng = np.random.default_rng(seed); self.sr = sr; self.seed = seed

    def _t(self, d):
        return np.arange(int(d * self.sr)) / self.sr

    def clink(self, f0=2300, d=0.22, **_):
        t = self._t(d)
        y = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t / (d * dd)) for m, a, dd in ((1, 1, 0.35), (1.47, 0.6, 0.25), (2.31, 0.35, 0.18), (3.1, 0.2, 0.12)))
        y = y + 0.3 * np.exp(-t / 0.004) * self.rng.standard_normal(len(t))
        return y / np.abs(y).max()

    def thud(self, **_):
        t = self._t(0.12)
        y = lp(self.rng.standard_normal(len(t)), 260, sr=self.sr) * np.exp(-t / 0.025) + 0.5 * np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.03)
        return y / np.abs(y).max()

    def pour(self, d=1.5, f_lo=650, f_hi=1250, **_):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        noise = bp(self.rng.standard_normal(n), 500, 4200, sr=self.sr)
        gurgle = 0.6 + 0.4 * np.sin(2 * np.pi * (9 + 3 * np.sin(2 * np.pi * 0.7 * t)) * t)
        f = f_lo + (f_hi - f_lo) * (t / d)
        tone = np.sin(2 * np.pi * np.cumsum(f) / self.sr) * (0.5 + 0.5 * self.rng.random(n)) * 0.35
        env = np.minimum(1, t / 0.12) * np.clip((d - t) / 0.25, 0, 1)
        y = (noise / np.abs(noise).max() * gurgle + bp(tone, 300, 3000, sr=self.sr)) * env
        return y / np.abs(y).max()

    def bell(self, f=659.3, d=2.2, **_):
        t = self._t(d)
        y = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t / (d * dd)) for m, a, dd in ((1, 1, 0.4), (2.76, 0.4, 0.2), (5.4, 0.2, 0.1), (2.0, 0.3, 0.3)))
        return y * np.minimum(1, t / 0.003) / np.abs(y).max()

    def creak(self, d=1.1, **_):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        f = 170 + 70 * np.sin(np.pi * t / d) + 15 * np.sin(2 * np.pi * 3.3 * t)
        saw = 2 * ((np.cumsum(f) / self.sr) % 1) - 1
        y = bp(saw * (0.6 + 0.4 * self.rng.random(n)), 300, 2400, sr=self.sr) * np.sin(np.pi * t / d) ** 2
        return y / np.abs(y).max()

    def chirps(self, **_):
        out = np.zeros(int(0.6 * self.sr)); tpos = 0
        for _ in range(int(self.rng.integers(2, 5))):
            d = self.rng.uniform(0.05, 0.1); n = int(d * self.sr); t = np.arange(n) / self.sr
            f = self.rng.uniform(3200, 4600) + self.rng.uniform(-1500, 1500) * t / d
            y = np.sin(2 * np.pi * np.cumsum(f) / self.sr) * np.sin(np.pi * t / d) ** 2
            a = int(tpos * self.sr); out[a:a + n] += y[: len(out) - a]
            tpos += d + self.rng.uniform(0.02, 0.08)
        return out

    # ---- new in v0.1 (education)
    def pop(self, f0=520, **_):
        t = self._t(0.16)
        f = f0 * (1 + 1.6 * np.exp(-t / 0.02))
        y = np.sin(2 * np.pi * np.cumsum(f) / self.sr) * np.exp(-t / 0.05)
        return y / np.abs(y).max()

    def ding(self, f=1046.5, **_):
        y = self.bell(f, 1.6)
        place(y, 0.6 * self.bell(f * 1.5, 1.4), 0.09, sr=self.sr)
        return y / np.abs(y).max()

    def whoosh(self, d=0.7, **_):
        n = int(d * self.sr); t = np.arange(n) / self.sr
        y = bp(self.rng.standard_normal(n), 300, 3000, sr=self.sr) * np.sin(np.pi * t / d) ** 2
        return y / np.abs(y).max()

    def sparkle(self, notes=(1174.7, 1480.0, 1760.0, 2349.3), step=0.45, **_):
        out = np.zeros(int((step * len(notes) + 2.6) * self.sr))
        for i, f in enumerate(notes):
            place(out, self.bell(f, 2.6), i * step, sr=self.sr)
        return out / np.abs(out).max()

    def tick(self, **_):
        t = self._t(0.03)
        y = bp(self.rng.standard_normal(len(t)), 2000, 6000, sr=self.sr) * np.exp(-t / 0.004)
        return y / np.abs(y).max()

    TYPES = ("clink", "thud", "pour", "bell", "creak", "chirps", "pop", "ding", "whoosh", "sparkle", "tick")

    def render(self, events, T, resolve_time=float, per_event_seed=False):
        """per_event_seed (v0.2): each event (and repeat) gets its own RNG seeded from (base seed, event content,
        repeat index), so adding or removing one event never changes the sound of the others. An explicit
        `"seed"` on an event overrides the content hash. v0.1 timelines keep the single shared stream."""
        import json as _json, zlib
        base = self.seed
        buf = np.zeros((int(T * self.sr), 2))
        for e in events:
            if e["type"] not in self.TYPES:
                raise KeyError(f"unknown foley type {e['type']} (have {self.TYPES})")
            params = {k: v for k, v in e.items() if k not in ("type", "t", "gain", "pan", "repeat", "seed")}
            reps = e.get("repeat", {"n": 1, "every": 0})
            ekey = e.get("seed", zlib.crc32(_json.dumps(e, sort_keys=True).encode()))
            for i in range(reps["n"]):
                if per_event_seed:
                    self.rng = np.random.default_rng([base, int(ekey), i])
                x = getattr(self, e["type"])(**params)
                place(buf, pan(x, e.get("pan", 0.0)), resolve_time(e["t"]) + i * reps.get("every", 0), e.get("gain", 0.4), sr=self.sr)
        return buf


def ambience(T, rain_fn=None, birds=(), room=0.004, seed=11, sr=SR):
    """rain_fn(t)->0..1 envelope sampled at 100 Hz; birds = [[t0, t1], ...] windows."""
    rng = np.random.default_rng(seed)
    N = int(T * sr); tt = np.arange(N) / sr
    out = {}
    if rain_fn is not None:
        rain = bp(rng.standard_normal((N, 2)), 400, 5200, sr=sr); rain /= np.abs(rain).max()
        drops = np.zeros((N, 2))
        for i in rng.integers(0, N - 2000, size=int(T * 30)):
            drops[i:i + 500, rng.integers(0, 2)] += rng.uniform(0.2, 1) * np.exp(-np.arange(500) / 80) * rng.standard_normal(500)
        drops = bp(drops, 1500, 7000, sr=sr); drops /= np.abs(drops).max() + 1e-9
        env = np.array([rain_fn(x) for x in np.arange(0, T, 0.01)])
        env = np.interp(tt, np.arange(len(env)) * 0.01, env) * np.clip(tt / 1.0, 0, 1)
        out["rain"] = (rain + 0.6 * drops) * env[:, None]
    if birds:
        f = Foley(seed + 1, sr); b = np.zeros((N, 2))
        for t0, t1 in birds:
            t = t0
            while t < t1:
                place(b, pan(f.chirps(), rng.uniform(0.3, 0.9)), t, rng.uniform(0.3, 1.0), sr=sr)
                t += rng.uniform(1.2, 3.2)
        out["birds"] = bp(b, 2000, 8000, sr=sr)
    r = lp(rng.standard_normal((N, 2)), 400, sr=sr); out["room"] = room * r / np.abs(r).max()
    return out
