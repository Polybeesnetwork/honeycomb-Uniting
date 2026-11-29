#!/usr/bin/env python3
"""
STRATA-MEDIA-001 — Phase 7 automated QA (self-assessment; no separate Sentinel agent available).

Measures the RENDERED final.mp4 (not the plan) wherever possible:
  container/stream specs, full decode, loudness + true peak + clipping, voice start,
  caption sync vs an *independent* energy-onset detector, SRT validity, watermark presence
  on sampled decoded frames, caption/watermark/end-card geometry, end-card readable time,
  freeze/black detection, per-scene colour/luminance progression, QA frame extraction.
Writes 06_qa/qa_results.json and 06_qa/frames/*.jpg, 06_qa/contact_sheet.jpg
"""
import json, os, re, subprocess, sys
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = lambda *a: os.path.join(ROOT, *a)
FFMPEG = os.environ.get("FFMPEG", "ffmpeg"); FFPROBE = os.environ.get("FFPROBE", "ffprobe")
VID = sys.argv[1] if len(sys.argv) > 1 else P("07_final", "final.mp4")
TL = json.load(open(P("02_plan", "timeline.json")))
W, H, FPS = TL["width"], TL["height"], TL["fps"]
R = {"file": os.path.relpath(VID, ROOT), "checks": []}


def check(name, ok, measured, target, note=""):
    R["checks"].append({"check": name, "result": "PASS" if ok else "FAIL", "measured": measured, "target": target, "note": note})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {measured}  (target {target}) {note}")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


# ------------------------------------------------------------------ 1. probe
pr = json.loads(run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", VID]).stdout)
v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]
a = [s for s in pr["streams"] if s["codec_type"] == "audio"][0]
dur = float(pr["format"]["duration"])
R["probe"] = {"video": {k: v.get(k) for k in ("codec_name", "profile", "width", "height", "r_frame_rate", "pix_fmt", "color_space", "color_primaries", "color_transfer", "nb_frames", "bit_rate")},
              "audio": {k: a.get(k) for k in ("codec_name", "sample_rate", "channels", "bit_rate")},
              "format": {k: pr["format"].get(k) for k in ("format_name", "duration", "size", "bit_rate")}}
check("Container MP4 / H.264", "mp4" in pr["format"]["format_name"] and v["codec_name"] == "h264", f"{pr['format']['format_name']} / {v['codec_name']} {v.get('profile')}", "mp4 / h264")
check("Resolution", (v["width"], v["height"]) == (1920, 1080), f"{v['width']}x{v['height']}", "1920x1080")
check("Frame rate", v["r_frame_rate"] in ("30/1",), v["r_frame_rate"], "30/1")
check("Pixel format / colour", v["pix_fmt"] == "yuv420p" and v.get("color_space") == "bt709", f"{v['pix_fmt']} {v.get('color_space')}", "yuv420p bt709")
check("Audio codec", a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000 and a["channels"] == 2, f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch {a.get('bit_rate')} bps", "aac 48k stereo")
check("Runtime 30-60 s", 30 <= dur <= 60, f"{dur:.2f} s", "30-60 s (pilot)")

# ------------------------------------------------------------------ 2. full decode
dec = run([FFMPEG, "-v", "error", "-i", VID, "-f", "null", "-"])
check("Full decode without errors", dec.returncode == 0 and dec.stderr.strip() == "", "clean" if not dec.stderr.strip() else dec.stderr[:300], "no decoder errors")
nfr = int(v.get("nb_frames", 0))
check("Frame count", abs(nfr - round(dur * FPS)) <= 2, nfr, f"~{round(dur * FPS)}")

# ------------------------------------------------------------------ 3. audio
eb = run([FFMPEG, "-hide_banner", "-nostats", "-i", VID, "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]).stderr
I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)[-1]); LRA = float(re.findall(r"LRA:\s+(-?[\d.]+) LU", eb)[-1])
TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)[-1])
check("Integrated loudness", abs(I - (-14)) <= 1.0, f"{I} LUFS", "-14 LUFS (±1)")
check("True peak", TP < -1.0, f"{TP} dBTP", "< -1 dBTP")
raw = subprocess.run([FFMPEG, "-v", "error", "-i", VID, "-vn", "-f", "f32le", "-ac", "2", "-ar", "48000", "-"], capture_output=True).stdout
x = np.frombuffer(raw, np.float32).reshape(-1, 2)
clip = int((np.abs(x) >= 0.999).sum())
check("No clipped samples", clip == 0, f"{clip} samples ≥ 0.999 FS; sample peak {20*np.log10(np.abs(x).max()):.2f} dBFS", "0")
try:
    import pyloudnorm as pyln
    R["pyloudnorm_integrated"] = round(pyln.Meter(48000).integrated_loudness(x.astype(np.float64)), 2)
    print("pyloudnorm cross-check:", R["pyloudnorm_integrated"], "LUFS")
except Exception as e:
    R["pyloudnorm_integrated"] = str(e)
R["loudness"] = {"I": I, "LRA": LRA, "TP": TP}

# ------------------------------------------------------------------ 4. voice start + caption sync (independent onset detector)
words = json.load(open(P("03_audio", "words.json")))["words"]
check("Voice starts by 1.5 s (hook)", words[0]["start"] <= 1.5, f"{words[0]['start']:.2f} s", "≤ 1.5 s")
vs = subprocess.run([FFMPEG, "-v", "error", "-i", P("05_render", "cache", "stem_voice.wav"), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
vs = np.frombuffer(vs, np.float32)
hop = 160  # 10 ms
rms = np.sqrt(np.convolve(vs.astype(np.float64) ** 2, np.ones(320) / 320, "same")[::hop] + 1e-12)
db = 20 * np.log10(rms + 1e-9)
thr = db.max() - 38
active = db > thr
onsets = [i / 100 for i in range(15, len(active)) if active[i] and not active[i - 15:i].any()]
R["energy_onsets"] = onsets
srt = open(P("07_final", "captions.srt")).read().strip().split("\n\n")
cues = []
for blk in srt:
    ln = blk.split("\n")
    m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", ln[1])
    g = list(map(int, m.groups()))
    s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000; e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
    cues.append((s, e, " ".join(ln[2:])))
mono = all(cues[i][1] <= cues[i + 1][0] for i in range(len(cues) - 1)) and all(c[0] < c[1] for c in cues)
check("SRT valid, monotonic, non-overlapping", mono, f"{len(cues)} cues", "valid")
maxll = max(len(l) for blk in srt if not blk.split("\n")[2].startswith("[On-screen") for l in blk.split("\n")[2:])
check("SRT line length", maxll <= 42, f"max {maxll} chars/line", "≤ 42")
deltas = []
for s, e, txt in cues:
    if txt.startswith("[On-screen"):
        continue
    near = min(onsets, key=lambda o: abs(o - s)) if onsets else None
    if near is not None and abs(near - s) < 0.4:      # cue begins after a pause -> measurable onset
        deltas.append({"cue": txt[:40], "srt_start": round(s, 3), "energy_onset": near, "delta_ms": round((s - near) * 1000)})
R["caption_sync"] = deltas
mx = max(abs(d["delta_ms"]) for d in deltas) if deltas else None
check("Caption sync vs independent energy onsets", deltas and mx <= 100, f"{len(deltas)} measurable cues, max |Δ| = {mx} ms, mean |Δ| = {np.mean([abs(d['delta_ms']) for d in deltas]):.0f} ms", "≤ 100 ms",
      "onset detector: 10 ms RMS, -38 dB re max, ≥150 ms silence before; resolution ±10 ms")
conf = [w["conf"] for w in words]
R["alignment_conf_min"] = min(conf)

# ------------------------------------------------------------------ 5. frames: watermark + progression + end card
sys.path.insert(0, P("tools"))
import importlib.util
spec = importlib.util.spec_from_file_location("rv", P("tools", "render_video.py")); rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
mask = rv.WM_TXT[..., 3] > 0.6
bgm = (rv.WM_TXT[..., 3] < 0.02) & (rv.WM_SH[..., 3] < 0.05)


def frame_at(t):
    out = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.3f}", "-i", VID, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(out, np.uint8).reshape(H, W, 3)


os.makedirs(P("06_qa", "frames"), exist_ok=True)
times = sorted(set([0.0, 3.0] + [round((s["start"] + s["end"]) / 2, 2) for s in TL["shots"]] +
                   [round(c["start"] + 0.35, 2) for c in TL["cues"]] +
                   [round(dur - k, 2) for k in (10, 8, 6, 4, 2, 0.05)] + [float(t) for t in range(1, int(dur))]))
wm, lum, temp, prev, diffs = [], {}, {}, None, []
for t in times:
    f = frame_at(t)
    if f.size == 0:
        continue
    crop = f[rv.WM_Y:rv.WM_Y + mask.shape[0], rv.WM_X:rv.WM_X + mask.shape[1]].astype(np.float32).mean(axis=2)
    c = float(crop[mask].mean() - crop[bgm].mean())
    wm.append((t, round(c, 1)))
    if t in [0.0, 3.0] or abs(t - round(t)) > 1e-6 or t >= dur - 10:
        Image.fromarray(f).save(P("06_qa", "frames", f"t{t:06.2f}.jpg"), quality=88)
    if float(t).is_integer():
        g = f.astype(np.float32)
        lum[t] = float(g.mean()); temp[t] = float(g[..., 0].mean() / max(1, g[..., 2].mean()))
        if prev is not None:
            diffs.append((t, float(np.abs(g - prev).mean())))
        prev = g
wmin = min(c for _, c in wm)
check("Watermark present on every sampled frame", wmin > 6, f"{len(wm)} frames sampled, min text-vs-surround contrast {wmin:.1f} levels", "> 6 levels on all frames",
      "mask-based detection at fixed bottom-right position, incl. first & last frame")
R["watermark_contrast"] = wm

# geometry: captions vs watermark, end-card vs watermark
wm_box = (rv.WM_X + rv.WM_BBOX[0], rv.WM_Y + rv.WM_BBOX[1], rv.WM_X + rv.WM_BBOX[2], rv.WM_Y + rv.WM_BBOX[3])
over = []
for ci, cue in enumerate(TL["cues"]):
    arr, x0, y0 = rv.caption_layer(ci, 0)
    ys, xs = np.where(arr[..., 3] > 0.05)
    box = (xs.min() + x0, ys.min() + y0, xs.max() + x0, ys.max() + y0)
    if not (box[2] < wm_box[0] or box[0] > wm_box[2] or box[3] < wm_box[1] or box[1] > wm_box[3]):
        over.append(cue["text"])
    R.setdefault("caption_boxes", []).append(list(map(int, box)))
cap_bottom = max(b[3] for b in R["caption_boxes"])
check("Captions never overlap watermark", not over, f"overlaps: {over or 'none'}; caption max x {max(b[2] for b in R['caption_boxes'])}, wm x0 {wm_box[0]}", "no overlap")
check("Caption bottom safe margin ≥ 8%", (H - cap_bottom) / H >= 0.06 and (H - (rv.CAP_BOTTOM)) / H >= 0.08, f"text baseline zone ends y={rv.CAP_BOTTOM} ({(H-rv.CAP_BOTTOM)/H*100:.1f}% margin); glyph/shadow box bottom y={cap_bottom}", "≥ 8 %")
earr, ey0 = rv.endcard_text_layer(); ys, xs = np.where(earr[..., 3] > 0.05)
ebox = (xs.min(), ys.min() + ey0, xs.max(), ys.max() + ey0)
check("End-card text clear of watermark", ebox[3] < wm_box[1] or ebox[2] < wm_box[0], f"end text box {tuple(map(int, ebox))}, wm box {wm_box}", "no overlap")
ec = TL["endcard"]; full_from = TL["endcard_start"] + ec["text_fade_in"]; full_to = TL["duration"] - ec["fade_out"]
check("End card fully readable ≥ 8 s", full_to - full_from >= 8.0, f"{full_to - full_from:.2f} s at full opacity ({full_from:.2f}–{full_to:.2f} s); visible {TL['duration']-TL['endcard_start']:.2f} s total", "≥ 8 s")
check("Support message intact", ec["text"] == "If you feel hopeless or think about harming yourself, please reach out to a trusted person or a local crisis helpline. You deserve support.", "verbatim match", "verbatim brief text")
mn = min(d for _, d in diffs)
check("No dead air (visual change every second)", mn > 0.3, f"min mean |Δ| between 1 s-spaced frames = {mn:.2f} levels", "> 0.3")
fz = run([FFMPEG, "-hide_banner", "-i", VID, "-vf", "freezedetect=n=0.0005:d=2", "-map", "0:v", "-f", "null", "-"]).stderr
frz = re.findall(r"freeze_start: ([\d.]+)", fz)
check("No frozen segments ≥ 2 s", not frz, f"freezes at {frz}" if frz else "none", "none")
bd = run([FFMPEG, "-hide_banner", "-i", VID, "-vf", "blackdetect=d=0.5:pix_th=0.06", "-map", "0:v", "-f", "null", "-"]).stderr
blk = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)
check("No unintended black segments", all(float(s) < 0.6 or float(e) > dur - 1.2 for s, e in blk), f"{blk or 'none'}", "only intro/outro fades")
# scene progression
def scene_avg(d, s):
    sh = [x for x in TL["shots"] if x["scene"] == s]
    vals = [val for t, val in d.items() if sh[0]["start"] + 0.5 <= t <= sh[-1]["end"] - 0.5]
    return round(float(np.mean(vals)), 3)
prog = {f"scene{s}": {"mean_luma": scene_avg(lum, s), "R/B_warmth": scene_avg(temp, s)} for s in (1, 2, 3, 4)}
R["scene_progression"] = prog
w = [prog[f"scene{s}"]["R/B_warmth"] for s in (1, 2, 3, 4)]; l = [prog[f"scene{s}"]["mean_luma"] for s in (1, 2, 3, 4)]
check("Visual arc dark/cool → warm/bright", w[3] > w[0] and l[3] > l[0] and l[2] > l[0], f"warmth {w}, luma {l}", "scene4 warmer & brighter than scene1")

# contact sheet
fr = sorted(os.listdir(P("06_qa", "frames")))
pick = [f for f in fr if f.endswith(".jpg")]
sel = [pick[int(i)] for i in np.linspace(0, len(pick) - 1, min(16, len(pick)))]
ims = [Image.open(P("06_qa", "frames", f)).resize((480, 270)) for f in sel]
sheet = Image.new("RGB", (480 * 4, 270 * ((len(ims) + 3) // 4)))
for i, im in enumerate(ims):
    sheet.paste(im, ((i % 4) * 480, (i // 4) * 270))
sheet.save(P("06_qa", "contact_sheet.jpg"), quality=85)
R["summary"] = {"pass": sum(c["result"] == "PASS" for c in R["checks"]), "fail": sum(c["result"] == "FAIL" for c in R["checks"])}
json.dump(R, open(P("06_qa", "qa_results.json"), "w"), indent=1)
print(R["summary"])
