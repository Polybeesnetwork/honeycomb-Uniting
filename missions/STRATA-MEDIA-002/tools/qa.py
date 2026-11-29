#!/usr/bin/env python3
"""
THE SECOND CUP — automated QA on the RENDERED final.mp4 (self-assessment; no independent verifier agent).

Checks: container/stream specs, full decode, frame count, loudness / true peak / clipping,
narration placement in the final mix (cross-correlation of each source clip against the decoded audio),
caption sync vs an independent energy-onset detector, SRT validity, watermark presence on sampled
decoded frames (mask-based), caption / end-card geometry vs watermark, end-card readable time and
verbatim text, freeze / black detection, per-beat colour + luminance arc, contact sheet.
Writes 06_qa/qa_results.json, 06_qa/frames/*.jpg, 06_qa/contact_sheet.jpg
"""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import story as S
import cartoon as CT                     # same fonts / layout code as the renderer (needs skia stubs)
import skia

ROOT = os.path.abspath(os.path.join(HERE, ".."))
P = lambda *a: os.path.join(ROOT, *a)
FFMPEG = os.environ.get("FFMPEG", "ffmpeg"); FFPROBE = os.environ.get("FFPROBE", "ffprobe")
VID = sys.argv[1] if len(sys.argv) > 1 else P("07_final", "final.mp4")
W, H, FPS = S.W, S.H, S.FPS
R = {"file": os.path.relpath(VID, ROOT), "checks": []}


def check(name, ok, measured, target, note=""):
    R["checks"].append({"check": name, "result": "PASS" if ok else "FAIL", "measured": measured, "target": target, "note": note})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {measured}  (target {target}) {note}")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def pcm(path, sr, ch=1):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-vn", "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    return x.reshape(-1, ch) if ch > 1 else x


# ------------------------------------------------------------------ 1. probe + decode
pr = json.loads(run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", VID]).stdout)
v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]
a = [s for s in pr["streams"] if s["codec_type"] == "audio"][0]
dur = float(pr["format"]["duration"])
R["probe"] = {"video": {k: v.get(k) for k in ("codec_name", "profile", "width", "height", "r_frame_rate", "pix_fmt", "color_space", "color_primaries", "color_transfer", "nb_frames", "bit_rate")},
              "audio": {k: a.get(k) for k in ("codec_name", "sample_rate", "channels", "bit_rate")},
              "format": {k: pr["format"].get(k) for k in ("format_name", "duration", "size", "bit_rate")}}
check("Container MP4 / H.264", "mp4" in pr["format"]["format_name"] and v["codec_name"] == "h264", f"{pr['format']['format_name']} / {v['codec_name']} {v.get('profile')}", "mp4 / h264")
check("Resolution 16:9", (v["width"], v["height"]) == (1920, 1080), f"{v['width']}x{v['height']}", "1920x1080")
check("Frame rate", v["r_frame_rate"] == "30/1", v["r_frame_rate"], "30/1")
check("Pixel format / colour", v["pix_fmt"] == "yuv420p" and v.get("color_space") == "bt709" and v.get("color_primaries") == "bt709" and v.get("color_transfer") == "bt709",
      f"{v['pix_fmt']} {v.get('color_space')}/{v.get('color_primaries')}/{v.get('color_transfer')}", "yuv420p bt709 x3")
check("Audio codec", a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000 and a["channels"] == 2, f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch {a.get('bit_rate')} bps", "aac 48k stereo")
check("Runtime", abs(dur - S.T_END) < 0.1, f"{dur:.2f} s", f"{S.T_END} s (story {S.EC0:.1f} s + end card)")
dec = run([FFMPEG, "-v", "error", "-i", VID, "-f", "null", "-"])
check("Full decode without errors", dec.returncode == 0 and dec.stderr.strip() == "", "clean" if not dec.stderr.strip() else dec.stderr[:300], "no decoder errors")
nfr = int(v.get("nb_frames", 0))
check("Frame count", abs(nfr - round(S.T_END * FPS)) <= 1, nfr, round(S.T_END * FPS))

# ------------------------------------------------------------------ 2. audio
eb = run([FFMPEG, "-hide_banner", "-nostats", "-i", VID, "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]).stderr
I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)[-1]); LRA = float(re.findall(r"LRA:\s+(-?[\d.]+) LU", eb)[-1])
TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)[-1])
check("Integrated loudness", abs(I - (-14)) <= 1.0, f"{I} LUFS (LRA {LRA} LU)", "-14 LUFS (±1)")
check("True peak", TP < -1.0, f"{TP} dBTP", "< -1 dBTP")
x = pcm(VID, 48000, 2)
clip = int((np.abs(x) >= 0.999).sum())
check("No clipped samples", clip == 0, f"{clip} samples ≥ 0.999 FS; sample peak {20 * np.log10(np.abs(x).max()):.2f} dBFS", "0")
R["loudness"] = {"I": I, "LRA": LRA, "TP": TP}

# narration actually lands where the story says (cross-correlation in the decoded final audio)
mono16 = signal.resample_poly(x.mean(axis=1), 1, 3)
offs = {}
for k, t0 in S.VO_AT.items():
    clipw = pcm(P("03_audio", "vo", f"{k}.wav"), 16000)
    a0, a1 = int((t0 - 1.0) * 16000), int((t0 + 1.0) * 16000) + len(clipw)
    seg = mono16[a0:a1]
    cc = signal.fftconvolve(seg, clipw[::-1], mode="valid")
    lag = (np.argmax(cc) + a0) / 16000
    offs[k] = round((lag - t0) * 1000, 1)
mx_off = max(abs(o) for o in offs.values())
check("Narration placement in final mix", mx_off <= 20, f"offsets vs plan (ms): {offs}", "≤ 20 ms", "cross-correlation of each source clip against decoded final audio")

# ------------------------------------------------------------------ 3. captions
words = json.load(open(P("03_audio", "words.json")))
allw = [w for k in ("n1", "n2", "n3") for w in words[k]]
R["alignment_conf_min"] = min(w["conf"] for w in allw)
vo = np.zeros(int(S.T_END * 16000))
for k, t0 in S.VO_AT.items():
    c = pcm(P("03_audio", "vo", f"{k}.wav"), 16000); i0 = int(t0 * 16000); vo[i0:i0 + len(c)] += c[: len(vo) - i0]
rms = np.sqrt(np.convolve(vo ** 2, np.ones(320) / 320, "same")[::160] + 1e-12)
db = 20 * np.log10(rms + 1e-9); active = db > db.max() - 38
onsets = [i / 100 for i in range(15, len(active)) if active[i] and not active[i - 15:i].any()]
R["energy_onsets"] = onsets
srt = open(P("07_final", "captions.srt")).read().strip().split("\n\n")
cues = []
for blk in srt:
    ln = blk.split("\n")
    g = list(map(int, re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", ln[1]).groups()))
    cues.append((g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, " ".join(ln[2:]), ln[2:]))
mono = all(cues[i][1] <= cues[i + 1][0] for i in range(len(cues) - 1)) and all(c[0] < c[1] for c in cues)
check("SRT valid, monotonic, non-overlapping", mono, f"{len(cues)} cues", "valid")
nar = [c for c in cues if c[0] < S.EC0]
maxll = max(len(l) for c in nar for l in c[3])
check("SRT line length (narration cues)", maxll <= 42, f"max {maxll} chars/line", "≤ 42")
check("SRT end-card cue verbatim", cues[-1][2] == S.END_TEXT, "verbatim" if cues[-1][2] == S.END_TEXT else cues[-1][2], "brief text")
deltas = []
for s, e, txt, _ in nar:
    near = min(onsets, key=lambda o: abs(o - s))
    if abs(near - s) < 0.4:
        deltas.append({"cue": txt[:40], "srt_start": round(s, 3), "energy_onset": near, "delta_ms": round((s - near) * 1000)})
R["caption_sync"] = deltas
mxd = max(abs(d["delta_ms"]) for d in deltas)
check("Caption sync vs independent energy onsets", len(deltas) == len(nar) and mxd <= 100,
      f"{len(deltas)}/{len(nar)} cues measurable, max |Δ| = {mxd} ms, mean {np.mean([abs(d['delta_ms']) for d in deltas]):.0f} ms", "≤ 100 ms",
      "10 ms RMS, -38 dB re max, ≥150 ms silence before; ±10 ms resolution")
cj = json.load(open(P("02_plan", "cues.json")))
wdelta = max(abs(cw["start"] - w["start"]) for c in cj for cw in c["words"] for w in allw if w["text"] == cw["text"] and abs(w["start"] - cw["start"]) < 0.5)
check("On-screen word highlight = aligned word time", wdelta <= 0.034, f"max {wdelta * 1000:.0f} ms", "≤ 1 frame")

# ------------------------------------------------------------------ 4. watermark / layout geometry (same code as renderer)
ws = skia.Surface(W, H); c = ws.getCanvas(); c.clear(skia.ColorTRANSPARENT); CT.watermark(c)
wa = ws.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., 3].astype(np.float32) / 255
ys, xs = np.where(wa > 0.02); wm_box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
x0, y0, _, _, tw = CT.wm_layout()
fh = CT.F_WM.getMetrics().fCapHeight
R["watermark"] = {"box": wm_box, "text": CT.WM_TEXT, "opacity": CT.WM_OPACITY, "font_px": CT.F_WM.getSize(),
                  "right_margin_pct": round((W - (x0 + tw)) / W * 100, 2), "bottom_margin_pct": round((H - y0) / H * 100, 2)}
check("Watermark spec", CT.WM_TEXT == "faiz agentic" and 0.55 <= CT.WM_OPACITY <= 0.60 and 0.018 <= CT.F_WM.getSize() / H <= 0.024,
      f"'{CT.WM_TEXT}', white @ {CT.WM_OPACITY:.0%}, {CT.F_WM.getSize():.0f}px ({CT.F_WM.getSize() / H * 100:.1f}% H), margins R {R['watermark']['right_margin_pct']}% / B {R['watermark']['bottom_margin_pct']}%",
      "white, 55-60 %, ~2 % H, ~3 % margins")
boxes = []
for cue in cj:
    sp = CT.F_CAP.measureText(" ")
    tw_ = sum(CT.F_CAP.measureText(w["text"]) for w in cue["words"]) + sp * (len(cue["words"]) - 1)
    bx0, by = (W - tw_) / 2, H - 0.085 * H - 8
    boxes.append((bx0 - 30, by - 50, bx0 + tw_ + 30, by + 18))
over = [b for b in boxes if not (b[2] < wm_box[0] or b[3] < wm_box[1])]
check("Captions (incl. backing glow) never overlap watermark", not over, f"max caption x {max(b[2] for b in boxes):.0f}, bottom {max(b[3] for b in boxes):.0f}; wm box {wm_box}", "no overlap")
check("Caption bottom safe margin", (H - max(b[3] for b in boxes) + 18) / H >= 0.08, f"baseline at {H - 0.085 * H - 8:.0f}px ({(0.085 * H + 8) / H * 100:.1f}% from bottom)", "≥ 8 %")
es = skia.Surface(W, H); c = es.getCanvas(); c.clear(skia.ColorTRANSPARENT)
lines = CT.wrap(S.END_TEXT.rsplit(". ", 1)[0].split() + [], CT.F_EC, 1240)
ey_last = 560 + 84 * len(lines) + 30
eb_x = max(max((W + CT.F_EC.measureText(l)) / 2 for l in lines), (W + CT.F_EC_EM.measureText("You deserve support.")) / 2)
check("End-card text clear of watermark", ey_last + 20 < wm_box[1] or eb_x < wm_box[0], f"text right edge {eb_x:.0f}, last baseline {ey_last}; wm box {wm_box}", "no overlap")
full_from, full_to = S.EC0 + S.EC_FADE_IN, S.T_END - S.EC_FADE_OUT
check("End card fully readable ≥ 8 s", full_to - full_from >= 8.0, f"{full_to - full_from:.2f} s at full opacity ({full_from:.2f}-{full_to:.2f} s)", "≥ 8 s")
check("Support message verbatim", S.END_TEXT == "If you feel hopeless or think about harming yourself, please reach out to a trusted person or a local crisis helpline. You deserve support.", "verbatim match", "brief text")

# ------------------------------------------------------------------ 5. decoded frames
mask = wa > 0.6
ring = np.zeros_like(mask); ring[wm_box[1] - 10:wm_box[3] + 10, wm_box[0] - 10:wm_box[2] + 10] = True
bgm = ring & (wa < 0.01)
wm_c, lum, warm, diffs, prev = [], {}, {}, [], None
os.makedirs(P("06_qa", "frames"), exist_ok=True)
proc = subprocess.Popen([FFMPEG, "-v", "error", "-i", VID, "-vf", "fps=5", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
keep = {1.0, 6.0, 12.4, 17.6, 25.0, 31.0, 38.4, 45.0, 49.8, 54.6, 57.4, 60.0, 66.0, 72.0}
i = 0
while True:
    buf = proc.stdout.read(W * H * 3)
    if len(buf) < W * H * 3:
        break
    t = round(i / 5, 2); i += 1
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    g = f.astype(np.float32).mean(axis=2)
    wm_c.append((t, round(float(g[mask].mean() - g[bgm].mean()), 1)))
    if t in keep:
        Image.fromarray(f).save(P("06_qa", "frames", f"t{t:05.1f}.jpg"), quality=88)
    if float(t).is_integer():
        ff = f.astype(np.float32)
        lum[t] = float(ff.mean()); warm[t] = float(ff[..., 0].mean() / max(1, ff[..., 2].mean()))
        if prev is not None:
            diffs.append((t, float(np.abs(ff - prev).mean())))
        prev = ff
proc.wait()
vis = [c for t, c in wm_c if 0.6 <= t <= S.T_END - 0.6]
check("Watermark present on every sampled frame", min(vis) > 6, f"{len(wm_c)} frames @5 fps, min contrast {min(vis):.1f} levels (excl. 0.6 s fade in/out); first {wm_c[0][1]}, last {wm_c[-1][1]}", "> 6 levels",
      "mask-based detection at the fixed bottom-right position")
R["watermark_contrast_min"] = min(vis)
story_d = [d for t, d in diffs if t < S.EC0]
check("Continuous animation (no dead air)", min(story_d) > 0.3, f"min mean |Δ| between 1 s-spaced story frames = {min(story_d):.2f} levels", "> 0.3")
fz = run([FFMPEG, "-hide_banner", "-i", VID, "-vf", "freezedetect=n=0.0008:d=2", "-map", "0:v", "-f", "null", "-"]).stderr
frz = [float(s) for s in re.findall(r"freeze_start: ([\d.]+)", fz)]
check("No frozen story segments ≥ 2 s", not [s for s in frz if s < S.EC0], f"freezes at {frz}" if frz else "none", "none before end card", "end card is intentionally near-static")
bd = run([FFMPEG, "-hide_banner", "-i", VID, "-vf", "blackdetect=d=0.5:pix_th=0.06", "-map", "0:v", "-f", "null", "-"]).stderr
blk = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)
check("No unintended black segments", all(float(s) < 0.6 or float(e) > dur - 1.2 for s, e in blk), f"{blk or 'none'}", "only intro/outro fades")


def avg(d, t0, t1):
    return round(float(np.mean([v_ for t, v_ in d.items() if t0 + 0.5 <= t <= t1 - 0.5])), 3)


arc = {b: {"luma": avg(lum, s, e), "R/B": avg(warm, s, e)} for b, s, e in S.BEATS if b != "End card"}
R["beat_progression"] = arc
check("Visual arc: rainy night → warm day → warm hallway", arc["Change"]["luma"] > arc["Habit"]["luma"] and arc["Reaching out"]["R/B"] > arc["Habit"]["R/B"],
      "; ".join(f"{k} L{v_['luma']:.0f} W{v_['R/B']:.2f}" for k, v_ in arc.items()), "later beats brighter & warmer than 'Habit'")

# contact sheet
fr = sorted(f for f in os.listdir(P("06_qa", "frames")) if f.endswith(".jpg"))
ims = [Image.open(P("06_qa", "frames", f)).resize((480, 270)) for f in fr]
sheet = Image.new("RGB", (480 * 4, 270 * ((len(ims) + 3) // 4)))
for k, im in enumerate(ims):
    sheet.paste(im, ((k % 4) * 480, (k // 4) * 270))
sheet.save(P("06_qa", "contact_sheet.jpg"), quality=85)
R["summary"] = {"pass": sum(c["result"] == "PASS" for c in R["checks"]), "fail": sum(c["result"] == "FAIL" for c in R["checks"])}
json.dump(R, open(P("06_qa", "qa_results.json"), "w"), indent=1, default=float)
print(R["summary"])
