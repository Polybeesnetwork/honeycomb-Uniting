"""
SPAE command line.

  python -m spae validate  <timeline.json>
  python -m spae audio     <timeline.json>            alignment, cues, captions.srt, soundtrack (mix_final.wav)
  python -m spae stills    <timeline.json> --at 1,4.5  preview PNGs (needs `audio` first if anchors are used)
  python -m spae render    <timeline.json> [--workers 2]
  python -m spae qa        <timeline.json>
  python -m spae build     <timeline.json>             audio -> render -> qa
  python -m spae selftest  [--stub-audit]              engine smoke test (+ prove the GL stubs are never called)
  python -m spae verify-baseline <manifest.sha256>     check an immutable reference baseline
Run from engines/spae (or put engines/spae on PYTHONPATH).
"""
import argparse, hashlib, json, os, sys


def cmd_validate(a):
    from .timeline.model import Production
    p = Production(a.timeline, strict_anchors=False)
    print(f"OK: {p.tl['id']} — {len(p.scenes)} scenes, {len(p.chars)} characters, {len(p.tracks)} tracks, "
          f"{len(p.gestures)} gestures, {len(p.narr)} narration clips, {p.duration}s @ {p.fps} fps")


def cmd_audio(a):
    from .timeline.model import Production
    from .audio.align import align_production, build_cues, write_srt
    from .audio.mix import build_soundtrack
    from .pipeline.render import out_dir
    p = Production(a.timeline, strict_anchors=False)
    od = out_dir(p); os.makedirs(od, exist_ok=True)
    words, methods, infos = align_production(p)
    json.dump(words, open(os.path.join(od, "words.json"), "w"), indent=1)
    json.dump(methods, open(os.path.join(od, "align_methods.json"), "w"), indent=1)
    json.dump(infos, open(os.path.join(od, "align_report.json"), "w"), indent=1)
    p = Production(a.timeline, words=words)
    cues = build_cues(p, words)
    json.dump(cues, open(os.path.join(od, "cues.json"), "w"), indent=1)
    ec = p.tl.get("overlays", {}).get("end_card")
    write_srt(os.path.join(od, "captions.srt"), cues, dict(ec, start=p.time(ec["start"])) if ec and ec.get("in_srt", True) else None, p.duration)
    final, rep = build_soundtrack(p, od)
    print("alignment:", methods)
    print("audio:", {k: v for k, v in rep.items() if k != "master"}, rep["master"]["output"])


def cmd_stills(a):
    from .pipeline.render import stills, out_dir
    from .timeline.model import Production
    od = a.out or os.path.join(out_dir(Production(a.timeline, strict_anchors=False)), "stills")
    paths, hits = stills(a.timeline, a.at.split(","), od)
    print("\n".join(paths)); print("stub GL calls:", hits)


def cmd_render(a):
    from .pipeline.render import render, out_dir
    from .timeline.model import Production
    od = out_dir(Production(a.timeline, strict_anchors=False))
    wav = os.path.join(od, "mix_final.wav")
    info = render(a.timeline, wav if os.path.exists(wav) else None, workers=a.workers, log=lambda s: print(s, flush=True),
                  deterministic=getattr(a, "deterministic", False))
    print(json.dumps(info))


def cmd_qa(a):
    from .qa.checks import run_qa
    r = run_qa(a.timeline)
    if r["summary"]["fail"]:
        sys.exit(1)
    return r


def cmd_build(a):
    cmd_validate(a); cmd_audio(a); cmd_render(a); cmd_qa(a)


def cmd_build_all(a):
    """Bilingual workflow: one timeline, every declared language -> its own out dir, captions, MP4 and QA."""
    langs = json.load(open(a.timeline)).get("languages") or [None]
    failed = []
    for lang in langs:
        if lang:
            os.environ["SPAE_LANG"] = lang
        print(f"===== language: {lang}", flush=True)
        try:
            cmd_build(a)
        except SystemExit as e:                # QA failure in one language must not skip the others
            if e.code:
                failed.append(lang)
    print("build-all:", "all languages passed QA" if not failed else f"QA FAILED for {failed}")
    sys.exit(1 if failed else 0)


def cmd_selftest(a):
    from .tests_internal import selftest
    sys.exit(selftest(stub_audit=a.stub_audit))


def cmd_verify_baseline(a):
    base = os.path.dirname(os.path.abspath(a.manifest))
    bad, n = [], 0
    for line in open(a.manifest):
        if not line.strip() or line.startswith("#"):
            continue
        h, rel = line.split(None, 1); rel = rel.strip(); n += 1
        p = os.path.normpath(os.path.join(base, rel))
        if not os.path.exists(p) or hashlib.sha256(open(p, "rb").read()).hexdigest() != h:
            bad.append(rel)
    print(f"{n - len(bad)}/{n} files match" + (f"; MISMATCH: {bad}" if bad else " — baseline intact"))
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(prog="spae", description="STRATA Procedural Animation Engine v0.2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("validate", "audio", "render", "qa", "build"):
        s = sub.add_parser(name); s.add_argument("timeline")
        if name in ("render", "build"):
            s.add_argument("--workers", type=int, default=2)
            s.add_argument("--deterministic", action="store_true", help="byte-reproducible MP4 (x264 threads=1, bitexact)")
    s = sub.add_parser("stills"); s.add_argument("timeline"); s.add_argument("--at", required=True); s.add_argument("--out")
    s = sub.add_parser("selftest"); s.add_argument("--stub-audit", action="store_true")
    s = sub.add_parser("verify-baseline"); s.add_argument("manifest")
    for name in ("validate", "audio", "render", "qa", "build", "stills"):
        sub.choices[name].add_argument("--lang", help="language of a bilingual timeline (sets SPAE_LANG for all workers)")
    s = sub.add_parser("build-all", help="bilingual: run build for every declared language")
    s.add_argument("timeline"); s.add_argument("--workers", type=int, default=2); s.add_argument("--deterministic", action="store_true")
    a = ap.parse_args()
    if getattr(a, "lang", None):
        os.environ["SPAE_LANG"] = a.lang
    globals()["cmd_" + a.cmd.replace("-", "_")](a)


if __name__ == "__main__":
    main()
