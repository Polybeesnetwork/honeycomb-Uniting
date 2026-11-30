"""
Frame renderer + FFmpeg production pipeline.

Per frame: evaluate timeline state -> draw active scene(s) on a CPU skia surface (cross-dissolve where scenes
overlap) -> vignette + paper grain + fades (numpy) -> crisp screen overlays (title, captions, watermark, end card)
-> raw RGB24 piped to ffmpeg: libx264 High, yuv420p, BT.709 tagged, AAC 48 kHz, faststart.
Parallelism: multiprocessing Pool, batched pool.map (B=24) — imap caused OOM on 4 GB hosts (STRATA-MEDIA-001).
"""
import hashlib, json, math, os, subprocess, sys, time
import numpy as np
from multiprocessing import Pool
from ..gfx.backend import skia, BACKEND_INFO, stub_hits
from ..gfx.paint import paint, lin, R
from ..anim.keyframes import clamp, ease
from ..timeline.model import Production
from ..scene.compose import Scene
from ..text.overlay import Overlays, font
from ..props import library as props

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")


def out_dir(prod):
    return prod.p(prod.tl["output"].get("dir", "out"))


class Renderer:
    def __init__(self, timeline_path):
        od = out_dir(Production(timeline_path, strict_anchors=False))
        wpath = os.path.join(od, "words.json")
        words = json.load(open(wpath)) if os.path.exists(wpath) else None
        self.prod = P = Production(timeline_path, words=words, strict_anchors=words is not None)
        cpath = os.path.join(od, "cues.json")
        cues = json.load(open(cpath)) if os.path.exists(cpath) else []
        ov = P.tl.get("overlays", {})
        self.ov = Overlays(ov, P.W, P.H, cues, P.tl.get("captions", {}).get("key_words", []))
        if self.ov.end:
            self.ov.end["start"] = P.time(self.ov.end["start"])
        if self.ov.title:
            self.ov.title["start"], self.ov.title["end"] = P.time(self.ov.title["start"]), P.time(self.ov.title["end"])
        tile_font = font(ov.get("tile_font", "Andika-Bold"), 84)
        self.scenes = {s["id"]: Scene(s["spec"], P.chars, self._labels, {"tile": tile_font}) for s in P.scenes if s["spec"]}
        if P.mouth_env == {} and any(n.get("speaker") for n in P.narr.values()):
            from ..audio.dsp import load_audio
            P.load_mouth_envelopes(load_audio)
        post = P.tl.get("post", {})
        self.grain_amt, self.vig = post.get("grain", 4.0), post.get("vignette", 0.22)
        g = np.random.default_rng(3)
        H, W = P.H, P.W
        self.grain = [(g.standard_normal((H // 2, W // 2)).astype(np.float32)).repeat(2, 0).repeat(2, 1)[..., None] for _ in range(6)]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.vign = (1 - self.vig * np.clip(np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) - 0.55, 0, None) ** 1.5)[..., None]
        self.surf = {}
        self.fade_in, self.fade_out = post.get("fade_in", 1.0), post.get("fade_out", 0.9)

    def _labels(self, c, t, scene_id):
        self.ov.world_labels(c, t, self.prod.time, scene_id)

    def _s(self, k):
        if k not in self.surf:
            self.surf[k] = skia.Surface(self.prod.W, self.prod.H)
        return self.surf[k]

    def _snap(self, s):
        return s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[..., :3].astype(np.float32)

    def scene_img(self, sc, t):
        s = self._s(sc["id"]); c = s.getCanvas(); c.clear(skia.ColorBLACK)
        if sc.get("type") == "end_card" or sc["spec"] is None:
            self.draw_endcard_bg(c, t, sc)
        else:
            self.scenes[sc["id"]].draw(c, t, self.prod.state(t, sc))
        return self._snap(s)

    def draw_endcard_bg(self, c, t, sc):
        E = self.prod.tl.get("overlays", {}).get("end_card", {})
        top, bot = E.get("background", ["#2B2230", "#4B3530"])
        W, H = self.prod.W, self.prod.H
        c.drawRect(R(0, 0, W, H), paint("#000000", shader=lin((0, 0), (0, H), top, bot)))
        for k in range(14):
            bx = (k * 173 + 40 * math.sin(t * 0.2 + k)) % W; by = 150 + (k * 97) % 800
            c.drawCircle(bx, by, 30 + (k % 4) * 14, paint("#F3C783", 0.05 + 0.03 * math.sin(t + k), blur=20))
        ill = E.get("illustration")
        if ill:
            c.save(); c.translate(W / 2, 300); s_ = ill.get("scale", 0.62); c.scale(s_, s_); c.translate(-W / 2, -300)
            for p in ill["props"]:
                props.draw(c, p["type"], p["pos"][0], p["pos"][1], p.get("angle", 0), t, **p.get("params", {}))
            c.restore()

    def picture(self, t):
        act = [s for s in self.prod.scenes if s["start"] <= t < s["end"]]
        if not act:
            act = [min(self.prod.scenes, key=lambda s: abs(s["start"] - t))]
        if len(act) == 1:
            return self.scene_img(act[0], t)
        a, b = sorted(act, key=lambda s: s["start"])[:2]
        u = ease((t - b["start"]) / max(1e-6, a["end"] - b["start"]))
        return self.scene_img(a, t) * (1 - u) + self.scene_img(b, t) * u

    def frame(self, fi):
        P = self.prod
        t = fi / P.fps
        img = self.picture(t) * self.vign
        img += self.grain[fi % len(self.grain)] * self.grain_amt
        fade = min(1.0, t / self.fade_in if self.fade_in else 1.0, max(0.0, (P.duration - t) / self.fade_out) if self.fade_out else 1.0)
        img *= fade
        s = self._s("__overlay"); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
        self.ov.title_layer(c, t, fade)
        self.ov.captions(c, t)
        if self.ov.end:
            c.save()
            if fade < 1:
                c.saveLayerAlpha(None, int(255 * fade))
            self.ov.end_card_text(c, t)
            if fade < 1:
                c.restore()
            c.restore()
        self.ov.watermark(c)
        ov = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType).astype(np.float32)
        a = ov[..., 3:4] / 255.0
        img = ov[..., :3] + img * (1 - a)
        return np.clip(img, 0, 255).astype(np.uint8).tobytes()


_R = None


def _init(path):
    global _R
    _R = Renderer(path)


def _frame(fi):
    return _R.frame(fi)


def _hits(_):
    return stub_hits()


def stills(timeline_path, times, outdir):
    from PIL import Image
    r = Renderer(timeline_path)
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for ts in times:
        fi = int(round(float(ts) * r.prod.fps))
        p = os.path.join(outdir, f"t{float(ts):06.2f}.png")
        Image.frombytes("RGB", (r.prod.W, r.prod.H), r.frame(fi)).save(p); paths.append(p)
    return paths, stub_hits()


FRAME_HASH_EVERY = 15      # source-frame sha256 sample interval recorded in the manifest


def render(timeline_path, audio_path=None, workers=2, out=None, crf=18, maxrate="7M", log=print, deterministic=False):
    """deterministic=True: x264 threads=1 + bitexact container/codec flags -> byte-identical MP4 across runs
    (measured; slower encode). Default: multi-threaded x264, frames deterministic, MP4 bytes not."""
    prod = Production(timeline_path, strict_anchors=False)
    wpath = os.path.join(out_dir(prod), "words.json")
    if os.path.exists(wpath):                  # anchors (incl. an anchored duration) must use the SAME alignment as
        prod = Production(timeline_path, words=json.load(open(wpath)))   # the soundtrack, captions and QA
    nfr = int(round(prod.duration * prod.fps))
    od = out_dir(prod)
    out = out or os.path.join(od, prod.tl["output"].get("file", "final.mp4"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    meta = prod.tl.get("metadata", {})
    cmd = [FFMPEG, "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{prod.W}x{prod.H}", "-r", str(prod.fps), "-i", "-"]
    if audio_path:
        cmd += ["-i", audio_path, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "320k", "-ar", "48000"]
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-tune", "animation", "-maxrate", maxrate, "-bufsize", str(int(maxrate[:-1]) * 2) + "M",
            "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709", "-profile:v", "high", "-level", "4.1", "-g", str(2 * prod.fps),
            "-t", f"{nfr / prod.fps:.3f}", "-movflags", "+faststart",
            "-metadata", f"title={meta.get('title', prod.tl.get('title', ''))}",
            "-metadata", f"comment={meta.get('comment', 'Rendered with STRATA Procedural Animation Engine (SPAE)')}"]
    if deterministic:
        cmd += ["-threads", "1", "-fflags", "+bitexact", "-flags:v", "+bitexact", "-flags:a", "+bitexact"]
    cmd += [out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time(); B = 24; fhash = {}
    with Pool(workers, initializer=_init, initargs=(timeline_path,)) as pool:
        for s0 in range(0, nfr, B):
            for k, buf in enumerate(pool.map(_frame, range(s0, min(nfr, s0 + B)), chunksize=4)):
                if (s0 + k) % FRAME_HASH_EVERY == 0:
                    fhash[str(s0 + k)] = hashlib.sha256(buf).hexdigest()
                ff.stdin.write(buf)
            if (s0 // B) % 10 == 0:
                log(f"frame {s0}/{nfr} {time.time() - t0:.0f}s")
        hits = pool.map(_hits, range(workers * 4), chunksize=1)
    ff.stdin.close(); rc = ff.wait()
    info = dict(frames=nfr, seconds=round(time.time() - t0, 1), rc=rc, out=out, gl_mode=BACKEND_INFO["gl_mode"],
                stub_calls_per_worker_sample=hits)
    json.dump(info, open(os.path.join(od, "render_report.json"), "w"), indent=1)
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed rc={rc}")
    from .manifest import write_manifest
    from ..svg import registry
    registry.register_from_timeline(prod.tl, prod.base)          # parent process: populate RECORDS for the manifest
    settings = dict(encoder="libx264", preset="medium", crf=crf, maxrate=maxrate, tune="animation", profile="high",
                    level="4.1", gop=2 * prod.fps, pix_fmt="yuv420p", color="bt709", audio="aac 320k 48kHz" if audio_path else None,
                    workers=workers, deterministic=deterministic, frame_hash_every=FRAME_HASH_EVERY, ffmpeg_cmd=cmd)
    info["manifest"] = write_manifest(prod, od, settings, fhash, out, FFMPEG, BACKEND_INFO["gl_mode"])
    return info
