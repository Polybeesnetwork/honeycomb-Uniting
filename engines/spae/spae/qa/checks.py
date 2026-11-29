"""
Automated QA on a RENDERED SPAE production (self-assessment unless run by an independent agent).
Generalised from STRATA-MEDIA-002 tools/qa.py: every threshold comes from timeline['qa'] (with defaults).
"""
import json, os, re, subprocess
import numpy as np
from scipy import signal
from ..gfx.backend import skia, BACKEND_INFO
from ..pipeline.render import Renderer, out_dir

FFMPEG = os.environ.get("FFMPEG", "ffmpeg"); FFPROBE = os.environ.get("FFPROBE", "ffprobe")


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _pcm(path, sr, ch=1):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-vn", "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    return x.reshape(-1, ch) if ch > 1 else x


def run_qa(timeline_path, video=None, log=print):
    rnd = Renderer(timeline_path)
    P, ov = rnd.prod, rnd.ov
    Q = dict(dict(lufs=-14.0, lufs_tol=1.0, tp_max=-1.0, caption_sync_ms=100, endcard_min_s=8.0, srt_max_chars=42,
                  wm_opacity=[0.55, 0.60], wm_size_pct=[1.8, 2.4]), **P.tl.get("qa", {}))
    od = out_dir(P)
    VID = video or os.path.join(od, P.tl["output"].get("file", "final.mp4"))
    R = {"file": VID, "checks": [], "gl_mode": BACKEND_INFO["gl_mode"]}

    def check(name, ok, measured, target, note=""):
        R["checks"].append({"check": name, "result": "PASS" if ok else "FAIL", "measured": measured, "target": target, "note": note})
        log(f"[{'PASS' if ok else 'FAIL'}] {name}: {measured}  (target {target}) {note}")

    pr = json.loads(_run([FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", VID]).stdout)
    v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]
    aud = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    dur = float(pr["format"]["duration"])
    check("Container MP4 / H.264", "mp4" in pr["format"]["format_name"] and v["codec_name"] == "h264", f"{v['codec_name']} {v.get('profile')}", "mp4 / h264")
    check("Resolution", (v["width"], v["height"]) == (P.W, P.H), f"{v['width']}x{v['height']}", f"{P.W}x{P.H}")
    check("Frame rate", v["r_frame_rate"] == f"{P.fps}/1", v["r_frame_rate"], f"{P.fps}/1")
    check("Pixel format / colour", v["pix_fmt"] == "yuv420p" and v.get("color_space") == v.get("color_primaries") == v.get("color_transfer") == "bt709",
          f"{v['pix_fmt']} {v.get('color_space')}/{v.get('color_primaries')}/{v.get('color_transfer')}", "yuv420p bt709")
    check("Runtime", abs(dur - P.duration) < 0.1, f"{dur:.2f} s", f"{P.duration} s")
    dec = _run([FFMPEG, "-v", "error", "-i", VID, "-f", "null", "-"])
    check("Full decode", dec.returncode == 0 and not dec.stderr.strip(), "clean" if not dec.stderr.strip() else dec.stderr[:200], "no errors")
    nfr = int(v.get("nb_frames", 0))
    check("Frame count", abs(nfr - round(P.duration * P.fps)) <= 1, nfr, round(P.duration * P.fps))
    if aud:
        a = aud[0]
        check("Audio codec", a["codec_name"] == "aac" and int(a["sample_rate"]) == 48000 and a["channels"] == 2, f"{a['codec_name']} {a['sample_rate']} {a['channels']}ch", "aac 48k stereo")
        eb = _run([FFMPEG, "-hide_banner", "-nostats", "-i", VID, "-vn", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"]).stderr
        I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)[-1]); TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)[-1])
        check("Integrated loudness", abs(I - Q["lufs"]) <= Q["lufs_tol"], f"{I} LUFS", f"{Q['lufs']} ±{Q['lufs_tol']}")
        check("True peak", TP < Q["tp_max"], f"{TP} dBTP", f"< {Q['tp_max']} dBTP")
        x = _pcm(VID, 48000, 2)
        clip = int((np.abs(x) >= 0.999).sum())
        check("No clipped samples", clip == 0, clip, 0)
        mono16 = signal.resample_poly(x.mean(axis=1), 1, 3)
        offs = {}
        for nid, n in P.narr.items():
            cw = _pcm(P.p(n["file"]), 16000)
            t0 = float(n["at"]); a0 = max(0, int((t0 - 1.0) * 16000)); a1 = int((t0 + 1.0) * 16000) + len(cw)
            cc = signal.fftconvolve(mono16[a0:a1], cw[::-1], mode="valid")
            offs[nid] = round(float(((np.argmax(cc) + a0) / 16000 - t0) * 1000), 1)
        if offs:
            check("Narration placement (x-corr in decoded audio)", max(abs(o) for o in offs.values()) <= 20, f"{offs} ms", "≤ 20 ms")
    # captions
    wpath, cpath, srt = os.path.join(od, "words.json"), os.path.join(od, "cues.json"), os.path.join(od, "captions.srt")
    methods = json.load(open(os.path.join(od, "align_methods.json"))) if os.path.exists(os.path.join(od, "align_methods.json")) else {}
    if os.path.exists(srt) and P.narr:
        vo = np.zeros(int(P.duration * 16000))
        for nid, n in P.narr.items():
            c_ = _pcm(P.p(n["file"]), 16000); i0 = int(float(n["at"]) * 16000); vo[i0:i0 + len(c_)] += c_[: len(vo) - i0]
        rms = np.sqrt(np.convolve(vo ** 2, np.ones(320) / 320, "same")[::160] + 1e-12)
        db = 20 * np.log10(rms + 1e-9); act = db > db.max() - 38
        onsets = [i / 100 for i in range(15, len(act)) if act[i] and not act[i - 15:i].any()]
        blocks = open(srt).read().strip().split("\n\n")
        cues = []
        for b in blocks:
            ln = b.split("\n")
            g = list(map(int, re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", ln[1]).groups()))
            cues.append((g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, " ".join(ln[2:]), ln[2:]))
        check("SRT valid / monotonic", all(cues[i][1] <= cues[i + 1][0] for i in range(len(cues) - 1)) and all(c[0] < c[1] for c in cues), f"{len(cues)} cues", "valid")
        endc = ov.end["start"] if ov.end else 1e9
        nar = [c for c in cues if c[0] < endc]
        check("SRT line length", max(len(l) for c in nar for l in c[3]) <= Q["srt_max_chars"], f"max {max(len(l) for c in nar for l in c[3])}", f"≤ {Q['srt_max_chars']}")
        deltas = []
        for s, e, txt, _ in nar:
            near = min(onsets, key=lambda o: abs(o - s))
            if abs(near - s) < 0.4:
                deltas.append(round((s - near) * 1000))
        approx = [k for k, m in methods.items() if not m.startswith("pocketsphinx")]
        check("Caption sync vs energy onsets", len(deltas) == len(nar) and max(abs(d) for d in deltas) <= Q["caption_sync_ms"],
              f"{len(deltas)}/{len(nar)} measurable, max |Δ| {max(abs(d) for d in deltas) if deltas else None} ms", f"≤ {Q['caption_sync_ms']} ms",
              ("WARNING approximate alignment for " + ",".join(approx)) if approx else "cue starts only; word times inside cues not independently verified")
    # watermark geometry + presence
    if ov.wm:
        ws = skia.Surface(P.W, P.H); c = ws.getCanvas(); c.clear(skia.ColorTRANSPARENT); ov.watermark(c)
        wa = ws.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., 3].astype(np.float32) / 255
        ys, xs = np.where(wa > 0.02); box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        sz = ov.wm["font"].getSize() / P.H * 100
        check("Watermark spec", Q["wm_opacity"][0] <= ov.wm["opacity"] <= Q["wm_opacity"][1] and Q["wm_size_pct"][0] <= sz <= Q["wm_size_pct"][1],
              f"'{ov.wm['text']}' {ov.wm['opacity']:.0%}, {sz:.1f}% H, box {box}", f"opacity {Q['wm_opacity']}, size {Q['wm_size_pct']} % H")
        over = [cu["text"] for cu in ov.cues if not (ov.caption_box(cu)[0][2] < box[0] or ov.caption_box(cu)[0][3] < box[1])]
        check("Captions clear of watermark", not over, over or "no overlap", "no overlap")
        if ov.end:
            eb_ = ov.end_text_box()
            check("End-card text clear of watermark", eb_[3] < box[1] or eb_[2] < box[0], f"text box {tuple(int(v) for v in eb_)}", "no overlap")
        mask = wa > 0.6; ring = np.zeros_like(mask); ring[box[1] - 10:box[3] + 10, box[0] - 10:box[2] + 10] = True; bgm = ring & (wa < 0.01)
        proc = subprocess.Popen([FFMPEG, "-v", "error", "-i", VID, "-vf", "fps=5", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        con, diffs, prev, i = [], [], None, 0
        frames_dir = os.path.join(od, "qa_frames"); os.makedirs(frames_dir, exist_ok=True)
        from PIL import Image
        keep = set(round(x, 1) for x in np.linspace(0.6, P.duration - 0.6, 8))
        while True:
            buf = proc.stdout.read(P.W * P.H * 3)
            if len(buf) < P.W * P.H * 3:
                break
            t = round(i / 5, 1); i += 1
            f = np.frombuffer(buf, np.uint8).reshape(P.H, P.W, 3); g = f.astype(np.float32).mean(axis=2)
            if 0.6 <= t <= P.duration - 0.6:
                con.append(float(g[mask].mean() - g[bgm].mean()))
            if any(abs(t - k) < 0.11 for k in keep):
                Image.fromarray(f).save(os.path.join(frames_dir, f"t{t:05.1f}.jpg"), quality=86)
            if float(t).is_integer():
                if prev is not None and t < (ov.end["start"] if ov.end else 1e9):
                    diffs.append(float(np.abs(f.astype(np.float32) - prev).mean()))
                prev = f.astype(np.float32)
        proc.wait()
        check("Watermark on every sampled frame", min(con) > 6, f"{len(con)} frames, min contrast {min(con):.1f}", "> 6 levels")
        if diffs:
            check("Continuous animation", min(diffs) > 0.3, f"min 1 s Δ {min(diffs):.2f}", "> 0.3")
        fr = sorted(os.listdir(frames_dir))
        ims = [Image.open(os.path.join(frames_dir, f_)).resize((480, 270)) for f_ in fr]
        sheet = Image.new("RGB", (480 * 4, 270 * ((len(ims) + 3) // 4)))
        for k, im in enumerate(ims):
            sheet.paste(im, ((k % 4) * 480, (k // 4) * 270))
        sheet.save(os.path.join(od, "contact_sheet.jpg"), quality=85)
    if ov.end:
        full = (P.duration - rnd.fade_out) - (ov.end["start"] + ov.end.get("fade_in", 1.0))
        check("End card readable", full >= Q["endcard_min_s"], f"{full:.2f} s", f"≥ {Q['endcard_min_s']} s")
        if Q.get("end_text"):
            check("End-card text verbatim", ov.end["text"] == Q["end_text"], "verbatim" if ov.end["text"] == Q["end_text"] else ov.end["text"], "qa.end_text")
    fz = _run([FFMPEG, "-hide_banner", "-i", VID, "-vf", "freezedetect=n=0.0008:d=2", "-map", "0:v", "-f", "null", "-"]).stderr
    frz = [float(s) for s in re.findall(r"freeze_start: ([\d.]+)", fz)]
    check("No frozen segments ≥ 2 s (before end card)", not [s for s in frz if s < (ov.end["start"] if ov.end else 1e9)], frz or "none", "none")
    R["summary"] = {"pass": sum(c["result"] == "PASS" for c in R["checks"]), "fail": sum(c["result"] == "FAIL" for c in R["checks"])}
    json.dump(R, open(os.path.join(od, "qa_results.json"), "w"), indent=1, default=float)
    log(str(R["summary"]))
    return R
