#!/usr/bin/env python3
"""
STRATA-MEDIA-001 — Phase 6 "Assembly" (Remotion substitute).

Animated-cinematic-still compositor. NOT generative video: every shot is an AI still
brought to life with:
  * virtual camera (sub-pixel bicubic push-in / pull-out / lateral drift, eased)
  * procedural, anchored FX: rain on glass, passing headlight sweep, phone glow breathing,
    rising steam, sun bloom + exposure ramp, floating dust, golden bokeh motes
  * shared film grade (per-scene temperature arc), vignette, animated 35 mm grain
  * cross-dissolves (0.6 s) and a warm "light" dissolve into the transformation scene
  * word-synchronised captions (PocketSphinx timings), persistent watermark, safety end card
Frames are piped as raw RGB into ffmpeg (libx264, BT.709, yuv420p) and muxed with the
loudness-normalised mix.

Usage: python3 tools/render_video.py [--preview-every N] [--frames t1,t2,...] [--out path]
"""
import argparse, json, math, os, subprocess, sys, time
from functools import lru_cache
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
TL = json.load(open(P("02_plan", "timeline.json")))
W, H, FPS = TL["width"], TL["height"], TL["fps"]
DUR = TL["duration"]
XF = TL["crossfade"]
EC0 = TL["endcard_start"]
EC = TL["endcard"]
SRC_SCALE = 1.25                     # stills are upscaled to 2400x1350 working res
SW, SH = int(W * SRC_SCALE), int(H * SRC_SCALE)
BASE_ZOOM = 1.04                     # safety margin so pans never reveal edges
FONT = lambda name, size: ImageFont.truetype(P("assets", "fonts", name), size)

ACCENT = (243, 199, 131)             # warm amber for key words / end-card emphasis
GRADES = {                           # per-scene look (temperature arc: cold night -> golden)
    "night":   dict(mul=(0.90, 0.96, 1.07), sat=0.82, exp=0.92, lift=(0.020, 0.024, 0.034)),
    "dusk":    dict(mul=(0.99, 0.98, 1.01), sat=0.90, exp=0.98, lift=(0.024, 0.022, 0.026)),
    "morning": dict(mul=(1.04, 1.00, 0.95), sat=0.94, exp=1.02, lift=(0.030, 0.026, 0.022)),
    "golden":  dict(mul=(1.06, 1.00, 0.91), sat=0.98, exp=1.00, lift=(0.032, 0.026, 0.020)),
}
ANCHORS = {"phone": (0.645, 0.645), "cup": (0.50, 0.565), "sun": (0.36, 0.16)}


# ----------------------------------------------------------------------------- helpers
def smooth(p):
    p = min(1.0, max(0.0, p))
    return 0.65 * p + 0.35 * (0.5 - 0.5 * math.cos(math.pi * p))


def film_curve():
    x = np.linspace(0, 1, 1024, dtype=np.float32)
    s = np.clip(x - 0.035 * np.sin(2 * np.pi * x), 0, 1)     # gentle S (contrast in mids)
    sh = (1 - np.exp(-2.2 * s)) / (1 - np.exp(-2.2))         # filmic highlight shoulder
    s = 0.78 * s + 0.22 * sh
    return s.astype(np.float32)


CURVE = film_curve()


def apply_curve(a):
    return CURVE[np.clip((a * 1023).astype(np.int32), 0, 1023)]


def grade_image(img, g):
    a = np.asarray(img, dtype=np.float32) / 255.0
    a = a * np.array(g["mul"], np.float32) * g["exp"]
    gray = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    a = gray[..., None] + g["sat"] * (a - gray[..., None])
    a = apply_curve(np.clip(a, 0, 1))
    lift = np.array(g["lift"], np.float32)
    a = lift + a * (1 - lift)
    return np.clip(a, 0, 1)


@lru_cache(maxsize=None)
def still(name, grade):
    im = Image.open(P("assets", "stills", name)).convert("RGB")
    r = max(SW / im.width, SH / im.height)
    im = im.resize((math.ceil(im.width * r), math.ceil(im.height * r)), Image.LANCZOS)
    l, t = (im.width - SW) // 2, (im.height - SH) // 2
    im = im.crop((l, t, l + SW, t + SH)).filter(ImageFilter.UnsharpMask(radius=2.2, percent=55, threshold=2))
    return Image.fromarray((grade_image(im, GRADES[grade]) * 255 + 0.5).astype(np.uint8))


@lru_cache(maxsize=None)
def endcard_bg():
    im = still("s4b_hillside_wide.png", "golden").filter(ImageFilter.GaussianBlur(22))
    a = np.asarray(im, np.float32) / 255.0 * 0.42
    return Image.fromarray((a * 255).astype(np.uint8))


def camera(shot, t):
    s0, s1 = shot["start"] - XF / 2, shot["end"] + XF / 2
    p = smooth((t - s0) / (s1 - s0))
    cam = shot["camera"]
    z = (cam["zoom"][0] + (cam["zoom"][1] - cam["zoom"][0]) * p) * BASE_ZOOM
    px = cam["pan"][0][0] + (cam["pan"][1][0] - cam["pan"][0][0]) * p
    py = cam["pan"][0][1] + (cam["pan"][1][1] - cam["pan"][0][1]) * p
    vw, vh = SW / z, SH / z
    cx = min(max(SW / 2 + px * SW, vw / 2), SW - vw / 2)
    cy = min(max(SH / 2 + py * SH, vh / 2), SH - vh / 2)
    a, e = vw / W, vh / H
    c, f = cx - vw / 2, cy - vh / 2
    return (a, 0, c, 0, e, f), p


def to_screen(aff, u, v):
    a, _, c, _, e, f = aff
    return ((u * SW - c) / a, (v * SH - f) / e)


def render_shot(shot, t):
    aff, p = camera(shot, t)
    im = still(shot["still"], shot["grade"]).transform((W, H), Image.AFFINE, aff, resample=Image.BICUBIC)
    fr = np.asarray(im, np.float32) / 255.0
    lt = t - shot["start"]
    for fx in shot.get("fx", []):
        fr = FX[fx](fr, t, lt, aff, p, shot)
    return fr


# ----------------------------------------------------------------------------- sprites & FX
def gauss_sprite(r, sx=1.0, sy=1.0):
    n = int(r * 3)
    y, x = np.mgrid[-n:n + 1, -n:n + 1].astype(np.float32)
    return np.exp(-((x / (r * sx)) ** 2 + (y / (r * sy)) ** 2) / 2)


def add_sprite(fr, x, y, spr, color, alpha, mode="add"):
    h, w = spr.shape
    x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0][..., None] * alpha
    reg = fr[ya:yb, xa:xb]
    col = np.array(color, np.float32)
    if mode == "add":
        reg += s * col
    else:  # screen
        reg[:] = 1 - (1 - reg) * (1 - s * col)


def make_drop_sprite(r):
    """Water droplet on glass: bright refractive highlight + darker rim + faint trail."""
    n = int(r * 6)
    y, x = np.mgrid[-n:n + 1, -int(r * 2):int(r * 2) + 1].astype(np.float32)
    head = np.exp(-((x / r) ** 2 + ((y - r * 2) / (r * 1.2)) ** 2) * 1.6)
    trail = np.exp(-(x / (r * 0.35)) ** 2) * np.clip((r * 2 - y) / (r * 8), 0, 1) * (y < r * 2) * 0.35
    return head + trail


RNG = np.random.default_rng(1234)
DROPS = [dict(x=RNG.uniform(0, 1), y=RNG.uniform(-0.2, 1), v=RNG.uniform(0.02, 0.09), r=RNG.uniform(2.2, 5.0),
              ph=RNG.uniform(0, 6.28), stick=RNG.uniform(0.3, 0.9)) for _ in range(70)]
DROP_SPR = {round(r, 1): make_drop_sprite(r) for r in np.arange(2.0, 5.2, 0.4)}
DUST = [dict(x=RNG.uniform(0, 1), y=RNG.uniform(0, 1), vx=RNG.uniform(-0.006, 0.006), vy=RNG.uniform(-0.012, -0.002),
             r=RNG.uniform(1.2, 3.2), ph=RNG.uniform(0, 6.28), f=RNG.uniform(0.4, 1.4)) for _ in range(90)]
MOTES = [dict(x=RNG.uniform(0, 1), y=RNG.uniform(0.0, 0.85), vx=RNG.uniform(0.002, 0.010), vy=RNG.uniform(-0.008, 0.002),
              r=RNG.uniform(6, 22), ph=RNG.uniform(0, 6.28), f=RNG.uniform(0.2, 0.6)) for _ in range(26)]
STEAM = [dict(off=RNG.uniform(0, 1), sway=RNG.uniform(0.6, 1.4), dx=RNG.uniform(-1, 1)) for _ in range(14)]
SPR_CACHE = {}


def spr(r, sx=1, sy=1):
    k = (round(r, 1), sx, sy)
    if k not in SPR_CACHE:
        SPR_CACHE[k] = gauss_sprite(r, sx, sy)
    return SPR_CACHE[k]


def fx_rain(fr, t, lt, aff, p, shot, xmin=0.0, xmax=1.0, strength=1.0):
    for d in DROPS:
        # stick-slip motion: drops pause then slide
        prog = d["v"] * (t + 0.6 * math.sin(t * d["stick"] * 2 + d["ph"]))
        y = ((d["y"] + prog) % 1.25 - 0.15) * H
        x = (xmin + d["x"] * (xmax - xmin)) * W + 3 * math.sin(t * 0.7 + d["ph"])
        s = DROP_SPR[min(DROP_SPR, key=lambda k: abs(k - d["r"]))]
        add_sprite(fr, x, y, s, (0.78, 0.86, 1.0), 0.20 * strength)
        add_sprite(fr, x + d["r"] * 0.8, y + d["r"] * 2.6, spr(d["r"] * 0.6), (-0.6, -0.6, -0.5), 0.10 * strength)
    return fr


def fx_rain_light(fr, t, lt, aff, p, shot):
    return fx_rain(fr, t, lt, aff, p, shot, xmin=0.0, xmax=0.62, strength=0.7)


def fx_rain_shadow(fr, t, lt, aff, p, shot):
    # a passing car's headlights sweep softly across the room (one pass, mid-shot)
    dur = shot["end"] - shot["start"]
    k = (lt - 0.15 * dur) / (0.75 * dur)
    if 0 <= k <= 1:
        sm = SWEEP_GRID
        pos = -0.4 + 1.8 * k
        band = np.exp(-((sm - pos) / 0.16) ** 2) * math.sin(math.pi * k) ** 1.5
        band = np.asarray(Image.fromarray(band.astype(np.float32)).resize((W, H), Image.BILINEAR))
        fr += band[..., None] * np.array([0.10, 0.075, 0.045], np.float32)
    return fr


_gy, _gx = np.mgrid[0:H // 8, 0:W // 8].astype(np.float32)
SWEEP_GRID = (_gx / (W / 8)) * 0.8 + (_gy / (H / 8)) * 0.35


def fx_phone_glow(fr, t, lt, aff, p, shot):
    x, y = to_screen(aff, *ANCHORS["phone"])
    a = 0.055 + 0.03 * math.sin(t * 1.3)
    add_sprite(fr, x, y, spr(70, 2.0, 0.9), (0.85, 0.80, 0.72), a)
    return fr


def fx_steam(fr, t, lt, aff, p, shot):
    x0, y0 = to_screen(aff, *ANCHORS["cup"])
    for i, s in enumerate(STEAM):
        k = (lt * 0.22 + s["off"]) % 1.0              # life 0..1
        y = y0 - k * 330
        x = x0 + s["dx"] * 30 + 26 * math.sin(k * 5 * s["sway"] + t * 0.8 + i) * k
        r = 12 + 34 * k
        a = 0.075 * math.sin(math.pi * k) ** 1.2
        add_sprite(fr, x, y, spr(r, 0.8, 1.4), (1.0, 0.97, 0.92), a, mode="screen")
    return fr


def fx_dust(fr, t, lt, aff, p, shot):
    for d in DUST:
        x = ((d["x"] + d["vx"] * t + 0.01 * math.sin(t * d["f"] + d["ph"])) % 1.0) * W
        y = ((d["y"] + d["vy"] * t) % 1.0) * H
        tw = 0.5 + 0.5 * math.sin(t * d["f"] * 3 + d["ph"])
        add_sprite(fr, x, y, spr(d["r"]), (1.0, 0.92, 0.75), 0.35 * tw)
    return fr


def fx_sun_bloom(fr, t, lt, aff, p, shot):
    # exposure ramp (room "fills with light") + growing warm bloom from the window
    ramp = 0.86 + 0.18 * smooth(p * 1.4)
    fr *= ramp
    x, y = to_screen(aff, *ANCHORS["sun"])
    add_sprite(fr, x, y, spr(260, 1.3, 1.0), (1.0, 0.86, 0.62), 0.10 + 0.16 * smooth(p * 1.3), mode="screen")
    return fr


def fx_motes(fr, t, lt, aff, p, shot):
    for d in MOTES:
        x = ((d["x"] + d["vx"] * t) % 1.0) * W
        y = ((d["y"] + d["vy"] * t + 0.01 * math.sin(t * d["f"] + d["ph"])) % 1.0) * H * 0.8
        tw = 0.6 + 0.4 * math.sin(t * d["f"] * 2 + d["ph"])
        add_sprite(fr, x, y, spr(d["r"]), (1.0, 0.85, 0.6), 0.07 * tw, mode="screen")
    return fr


FX = dict(rain=fx_rain, rain_light=fx_rain_light, rain_shadow=fx_rain_shadow, phone_glow=fx_phone_glow,
          steam=fx_steam, dust=fx_dust, sun_bloom=fx_sun_bloom, motes=fx_motes)

# ----------------------------------------------------------------------------- film layer
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
VIGNETTE = (1 - 0.32 * np.clip(rr - 0.45, 0, None) ** 1.6)[..., None].astype(np.float32)
CAP_SHADE = (1 - 0.42 * np.clip((yy - H * 0.70) / (H * 0.30), 0, 1) ** 1.4)[..., None].astype(np.float32)
del yy, xx, rr
_g = np.random.default_rng(99)
GRAIN = []
for _ in range(8):   # luminance grain, slightly clumped (blurred) like film
    n = _g.standard_normal((H // 2, W // 2)).astype(np.float32)
    im = Image.fromarray(n).resize((W, H), Image.BICUBIC)
    GRAIN.append(np.asarray(im, np.float32)[..., None])
GRAIN_AMT = 0.025


# ----------------------------------------------------------------------------- text layers
CAP_FONT = FONT("Inter-Medium.ttf", 46)
CAP_MAXW = 1180
CAP_BOTTOM = int(H - 0.085 * H)      # >= 8 % safe margin
KEY = set(TL["key_words"])


def norm(w):
    return "".join(ch for ch in w.lower() if ch.isalpha() or ch == "'")


def layout_words(words, font, maxw):
    sp = font.getlength(" ")
    lines, cur, cw = [], [], 0
    for w in words:
        wl = font.getlength(w)
        if cur and cw + sp + wl > maxw:
            lines.append(cur); cur, cw = [], 0
        cw = cw + (sp if cur else 0) + wl; cur.append(w)
    lines.append(cur)
    if len(lines) == 2 and len(lines[1]) == 1 and len(lines[0]) > 2:   # avoid orphan
        lines = [lines[0][:-1], [lines[0][-1]] + lines[1]]
    return lines


def balanced_lines(words, font, maxw):
    """Fewest lines that fit maxw, then the narrowest width keeping that line count (no orphans)."""
    n = len(layout_words(words, font, maxw))
    lo, hi = 200, maxw
    while hi - lo > 4:
        mid = (lo + hi) / 2
        if len(layout_words(words, font, mid)) <= n:
            hi = mid
        else:
            lo = mid
    return layout_words(words, font, hi)


@lru_cache(maxsize=None)
def caption_layer(ci, n_spoken):
    """RGBA caption image for cue ci with the first n_spoken words lit."""
    cue = TL["cues"][ci]
    words = cue["text"].split()
    lines = balanced_lines(words, CAP_FONT, CAP_MAXW)
    lh = 62
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(sh)
    sp = CAP_FONT.getlength(" ")
    k = 0
    for li, line in enumerate(lines):
        lw = sum(CAP_FONT.getlength(w) for w in line) + sp * (len(line) - 1)
        x = (W - lw) / 2; y = 20 + li * lh
        for w in line:
            lit = k < n_spoken
            col = ACCENT if (norm(w) in KEY and lit) else (255, 255, 255)
            alpha = 255 if lit else 165
            ds.text((x, y + 2), w, font=CAP_FONT, fill=(0, 0, 0, 200))
            d.text((x, y), w, font=CAP_FONT, fill=col + (alpha,))
            x += CAP_FONT.getlength(w) + sp; k += 1
    glow = sh.filter(ImageFilter.GaussianBlur(16))
    ga = np.asarray(glow, np.float32); ga[..., 3] = np.clip(ga[..., 3] * 2.2, 0, 150)
    glow = Image.fromarray(ga.astype(np.uint8))
    sh = Image.alpha_composite(glow, sh.filter(ImageFilter.GaussianBlur(4)))
    out = Image.alpha_composite(sh, img)
    bx = out.getbbox() or (0, 0, 1, 1)          # crop to content: ~10x less RAM per cached state
    arr = np.asarray(out.crop(bx), np.float32) / 255.0
    return arr, bx[0], CAP_BOTTOM - out.height + 20 + bx[1]


WM_FONT = FONT("Inter-Regular.ttf", 23)
WM_TEXT = "faiz agentic"
WM_OPACITY = 0.58


def make_watermark():
    track = 1.6   # letter spacing (px)
    widths = [WM_FONT.getlength(c) for c in WM_TEXT]
    tw = int(sum(widths) + track * (len(WM_TEXT) - 1)) + 12
    img = Image.new("RGBA", (tw + 16, 48), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(sh)
    x = 8
    for c, w in zip(WM_TEXT, widths):
        ds.text((x, 11), c, font=WM_FONT, fill=(0, 0, 0, 150))
        d.text((x, 10), c, font=WM_FONT, fill=(255, 255, 255, 255))
        x += w + track
    sh = sh.filter(ImageFilter.GaussianBlur(3))
    a_txt = np.asarray(img, np.float32) / 255.0
    a_sh = np.asarray(sh, np.float32) / 255.0
    bbox = img.getbbox()
    return a_txt, a_sh, bbox


WM_TXT, WM_SH, WM_BBOX = make_watermark()
WM_X = int(W - 0.03 * W - WM_BBOX[2])
WM_Y = int(H - 0.03 * H - WM_BBOX[3])


def composite_rgba(fr, rgba, x0, y0, opacity=1.0):
    h, w = rgba.shape[:2]
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    s = rgba[ya - y0:yb - y0, xa - x0:xb - x0]
    a = s[..., 3:4] * opacity
    fr[ya:yb, xa:xb] = fr[ya:yb, xa:xb] * (1 - a) + s[..., :3] * a


def apply_watermark(fr):
    composite_rgba(fr, WM_SH, WM_X, WM_Y, WM_OPACITY * 0.9)
    composite_rgba(fr, WM_TXT, WM_X, WM_Y, WM_OPACITY)


EC_FONT = FONT("CormorantGaramond-SemiBold.ttf", 60)
EC_FONT_EM = FONT("CormorantGaramond-MediumItalic.ttf", 64)


@lru_cache(maxsize=1)
def endcard_text_layer():
    full = EC["text"]
    main, last = full.rsplit(". ", 1)[0] + ".", full.rsplit(". ", 1)[1]
    assert (main + " " + last) == full, "end card text must stay intact"
    words = main.split()
    lines = balanced_lines(words, EC_FONT, 1240)
    lh = 84
    total_h = lh * len(lines) + 40 + 90
    img = Image.new("RGBA", (W, total_h + 60), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(img), ImageDraw.Draw(sh)
    for i, line in enumerate(lines):
        s = " ".join(line); lw = EC_FONT.getlength(s)
        ds.text(((W - lw) / 2, 30 + i * lh + 3), s, font=EC_FONT, fill=(0, 0, 0, 210))
        d.text(((W - lw) / 2, 30 + i * lh), s, font=EC_FONT, fill=(250, 246, 238, 255))
    y = 30 + len(lines) * lh + 40
    # thin divider
    d.line([(W / 2 - 60, y - 14), (W / 2 + 60, y - 14)], fill=(243, 199, 131, 170), width=2)
    lw = EC_FONT_EM.getlength(last)
    ds.text(((W - lw) / 2, y + 14 + 3), last, font=EC_FONT_EM, fill=(0, 0, 0, 210))
    d.text(((W - lw) / 2, y + 14), last, font=EC_FONT_EM, fill=ACCENT + (255,))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    arr = np.asarray(Image.alpha_composite(sh, img), np.float32) / 255.0
    return arr, (H - arr.shape[0]) // 2 - 30


# ----------------------------------------------------------------------------- frame
def shot_weight(i, t):
    s = TL["shots"][i]
    a = s["start"] - XF / 2 if i > 0 else -1
    b = s["end"] + XF / 2
    if t < a or t > b:
        return 0.0
    w_in = 1.0 if i == 0 else min(1.0, (t - a) / XF)
    w_out = min(1.0, (b - t) / XF)
    return max(0.0, min(w_in, w_out))


def render_frame(fi):
    t = fi / FPS
    fr = np.zeros((H, W, 3), np.float32)
    # --- picture layers (shots + end-card background) with dissolves
    layers = []
    for i, s in enumerate(TL["shots"]):
        w = shot_weight(i, t)
        if w > 0:
            layers.append((w, i))
    ec_w = 0.0 if t < EC0 - XF else min(1.0, (t - (EC0 - XF)) / (XF * 1.6))
    tot = 0.0
    for w, i in layers:
        w = 0.5 - 0.5 * math.cos(math.pi * w)          # equal-feel dissolve curve
        fr += render_shot(TL["shots"][i], t) * w; tot += w
    if tot > 0:
        fr /= tot
    if ec_w > 0:
        z = 1.0 + 0.04 * (t - EC0) / EC["duration"]
        bg = endcard_bg()
        vw, vh = SW / (z * BASE_ZOOM), SH / (z * BASE_ZOOM)
        im = bg.transform((W, H), Image.AFFINE, (vw / W, 0, (SW - vw) / 2, 0, vh / H, (SH - vh) / 2), resample=Image.BICUBIC)
        bga = np.asarray(im, np.float32) / 255.0
        bga = fx_motes(bga, t, 0, None, 0, None)
        e = 0.5 - 0.5 * math.cos(math.pi * ec_w)
        fr = fr * (1 - e) + bga * e if tot > 0 else bga
    # --- warm light dissolve into the transformation scene (s2b -> s3a)
    for s in TL["shots"]:
        if s.get("transition_in") == "light":
            k = (t - (s["start"] - 0.9)) / 1.8
            if 0 <= k <= 1:
                fl = math.sin(math.pi * k) ** 2 * 0.38
                fr = fr * (1 - fl) + np.array([1.0, 0.93, 0.80], np.float32) * fl
    # --- film finish
    fr *= VIGNETTE
    cue_on = any(c["start"] - 0.3 <= t <= c["end"] + 0.3 for c in TL["cues"])
    if t < EC0:
        fr *= CAP_SHADE if cue_on else (1 - (1 - CAP_SHADE) * 0.5)
    lum_mask = 1.0 - np.abs(fr.mean(axis=2, keepdims=True) - 0.45)        # grain strongest in mids
    fr += GRAIN[fi % len(GRAIN)] * GRAIN_AMT * lum_mask
    # --- captions (word-synced)
    for ci, c in enumerate(TL["cues"]):
        if c["start"] - 0.12 <= t <= c["end"] + 0.12:
            n = sum(1 for w in c["words"] if w["start"] <= t + 1e-6)
            op = min(1.0, (t - (c["start"] - 0.12)) / 0.12, ((c["end"] + 0.12) - t) / 0.12)
            arr, x0, y0 = caption_layer(ci, max(n, 0))
            composite_rgba(fr, arr, x0, y0, max(0.0, op))
    # --- end card text
    if t >= EC0:
        ta = min(1.0, max(0.0, (t - EC0) / EC["text_fade_in"]))
        arr, y0 = endcard_text_layer()
        composite_rgba(fr, arr, 0, y0, ta)
    # --- global fades (picture), watermark stays constant on top for the whole runtime
    fade = min(1.0, t / 0.8, max(0.0, (DUR - t) / EC["fade_out"]))
    fr *= fade
    np.clip(fr, 0, 1, out=fr)
    apply_watermark(fr)
    return (fr * 255 + 0.5).astype(np.uint8).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=P("07_final", "final.mp4"))
    ap.add_argument("--stills", default="", help="comma list of times (s) to dump PNG previews instead of video")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--crf", type=int, default=19)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--maxrate", default="9M")
    ap.add_argument("--bufsize", default="18M")
    args = ap.parse_args()
    if args.stills:
        os.makedirs(P("06_qa", "preview"), exist_ok=True)
        for ts in args.stills.split(","):
            fi = int(round(float(ts) * FPS))
            Image.frombytes("RGB", (W, H), render_frame(fi)).save(P("06_qa", "preview", f"t{float(ts):06.2f}.png"))
            print("preview", ts)
        return
    nfr = int(round(DUR * FPS))
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    cmd = [FFMPEG, "-hide_banner", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", P("03_audio", "mix_final.wav"),
           "-map", "0:v", "-map", "1:a",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf), "-tune", "film",
           "-maxrate", args.maxrate, "-bufsize", args.bufsize, "-x264-params", "aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709",
           "-profile:v", "high", "-level", "4.1", "-g", "60", "-bf", "2",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
           "-t", f"{nfr / FPS:.3f}", "-movflags", "+faststart",
           "-metadata", "title=If Your Heart Is Broken, Watch This",
           "-metadata", "comment=BEYOND GRIEF pilot. AI-generated imagery and synthetic voice. Watermark: faiz agentic",
           args.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    # Bounded batches: imap() let rendered frames pile up in RAM faster than x264 consumed
    # them (OOM at 3.9 GB in the first attempt). A batch barrier caps memory at ~B*6 MB.
    B = 24
    with Pool(args.workers) as pool:
        for s0 in range(0, nfr, B):
            for buf in pool.map(render_frame, range(s0, min(nfr, s0 + B)), chunksize=4):
                ff.stdin.write(buf)
            if (s0 // B) % 6 == 0:
                print(f"frame {s0}/{nfr}  {time.time() - t0:.0f}s", flush=True)
    ff.stdin.close(); rc = ff.wait()
    print(f"done rc={rc} frames={nfr} elapsed={time.time() - t0:.0f}s -> {args.out}")
    sys.exit(rc)


if __name__ == "__main__":
    main()
