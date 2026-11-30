"""
Render manifest (v0.2): everything needed to reproduce (or audit) a render.

Records: engine version and git commit (+ dirty flag), Python / numpy / skia-python / pocketsphinx / ffmpeg
versions, GL mode, the timeline + every referenced input file with SHA-256 (narration, character / scene specs,
SVG assets + rigs from the asset registry, fonts), seeds, render + encoder settings, alignment methods, a sample
of source-frame hashes (raw RGB, pre-encoder) and the output file hash.

Reproducibility classes (measured, see docs/v0.2/REPRODUCIBILITY.md):
  frames    raw RGB frames are bit-identical across runs (CPU raster, seeded noise)
  mp4       byte-identical MP4 ONLY with --deterministic (x264 threads=1 + bitexact muxing); the default
            multi-threaded encode is NOT byte-deterministic, even with x264 deterministic=1.
"""
import hashlib, json, os, platform, subprocess, sys

ENGINE_VERSION = "0.2.0-dev"
ENGINE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def _git():
    try:
        rev = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ENGINE_DIR, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "spae", "schemas"], cwd=ENGINE_DIR,
                               capture_output=True, text=True).stdout.strip() != ""
        return {"commit": rev or None, "engine_tree_dirty": dirty}
    except Exception:                                   # noqa: BLE001
        return {"commit": None, "engine_tree_dirty": None}


def versions(ffmpeg="ffmpeg"):
    v = {"python": platform.python_version(), "platform": platform.platform()}
    for mod in ("numpy", "scipy", "skia", "pocketsphinx"):
        try:
            m = __import__(mod)
            v[mod] = getattr(m, "__version__", None) or getattr(m, "VERSION", None) or "unknown"
        except Exception as e:                         # noqa: BLE001
            v[mod] = f"unavailable ({e.__class__.__name__})"
    try:
        v["ffmpeg"] = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
    except Exception:                                   # noqa: BLE001
        v["ffmpeg"] = None
    return v


def inputs(prod):
    """Every file the render depends on, with hashes."""
    files = {}

    def add(kind, path):
        if path and os.path.exists(path):
            files[os.path.relpath(path, prod.base)] = {"kind": kind, "sha256": sha256(path), "bytes": os.path.getsize(path)}
    add("timeline", prod.path)
    for n in prod.narr.values():
        add("narration", prod.p(n["file"]))
    raw = json.load(open(prod.path))
    for ref in (raw.get("characters") or {}).values():
        if isinstance(ref, str):
            add("character", prod.p(ref))
    for s in raw.get("scenes", []):
        if isinstance(s.get("spec"), str):
            add("scene", prod.p(s["spec"]))
    from ..svg import registry
    for name, rec in registry.RECORDS.items():
        add(f"svg_asset:{name}", rec["file"])
        if isinstance(rec.get("rig_file"), str):
            add(f"svg_rig:{name}", rec["rig_file"])
    fonts = os.path.join(ENGINE_DIR, "..", "..", "assets", "fonts")
    if not os.path.isdir(fonts):
        fonts = os.path.join(ENGINE_DIR, "assets", "fonts")
    if os.path.isdir(fonts):
        for f in sorted(os.listdir(fonts)):
            if f.endswith((".ttf", ".otf")):
                add("font", os.path.join(fonts, f))
    return files


def write_manifest(prod, od, settings, frame_hashes, out_path, ffmpeg="ffmpeg", gl_mode=None):
    from ..svg import registry
    A = prod.tl.get("audio", {})
    m = {
        "manifest_version": 1,
        "engine": {"name": "SPAE", "version": ENGINE_VERSION, **_git()},
        "versions": versions(ffmpeg),
        "gl_mode": gl_mode,
        "timeline": {"id": prod.tl.get("id"), "language": prod.lang, "spae_version": prod.tl.get("spae_version", "0.1"),
                     "duration_s": prod.duration, "fps": prod.fps, "size": [prod.W, prod.H]},
        "seeds": {"foley_seed": A.get("foley_seed", 2002), "foley_per_event": not prod.is_v01,
                  "music_seed": (A.get("music") or {}).get("seed", 7), "ambience_seed": 11, "grain_seed": 3},
        "settings": settings,
        "inputs": inputs(prod),
        "svg_assets": {k: {kk: vv for kk, vv in v.items() if kk not in ("file",)} for k, v in registry.RECORDS.items()},
        "alignment": {k: json.load(open(os.path.join(od, k + ".json"))) for k in ("align_methods", "align_report")
                      if os.path.exists(os.path.join(od, k + ".json"))},
        "source_frame_sha256": frame_hashes,
        "output": {"file": os.path.basename(out_path), "sha256": sha256(out_path), "bytes": os.path.getsize(out_path)},
        "reproducibility": {
            "frames": "bit-identical across runs on the same software stack (CPU raster, seeded noise)",
            "mp4": ("byte-identical across runs (deterministic mode: x264 threads=1, bitexact)" if settings.get("deterministic")
                    else "NOT byte-deterministic (multi-threaded x264); compare source_frame_sha256 instead"),
        },
    }
    p = os.path.join(od, "render_manifest.json")
    json.dump(m, open(p, "w"), indent=1, default=str)
    return p
