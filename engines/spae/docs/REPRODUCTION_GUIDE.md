# SPAE v0.1: reproduction guide

All commands run from the repository root unless stated otherwise. These steps were tested on this sandbox
(Debian 12, Python 3.11, x86_64, 2 vCPU, no GPU, only PyPI and npm reachable).

## 1. Environment (about 1–2 min; re-run after any sandbox reset)
```bash
bash engines/spae/tools/setup_env.sh
eval "$(bash engines/spae/tools/setup_env.sh --print-env)"     # PATH (ffmpeg/ffprobe) + SPAE_LIB
cd engines/spae
python3 -m spae selftest --stub-audit                            # expect: stub_calls=0 … SELFTEST PASS
```
If system libEGL/libGL are present, setup skips the stubs and `selftest` reports `gl_mode=system`.

## 2. Verify the immutable baseline (STRATA-MEDIA-002)
```bash
python3 -m spae verify-baseline docs/BASELINE_STRATA-MEDIA-002.sha256    # expect 35/35 files match
```

## 3. Tests
```bash
python3 -m pytest -q tests/        # 74 tests: 61 baseline-parity + 13 unit (about 10 s)
```
`tests/test_parity.py` imports `missions/STRATA-MEDIA-002/tools/cartoon.py` read-only. It needs the repository
layout intact.

## 4. Build the BIJAK demo end to end (about 75 s)
```bash
python3 -m spae build examples/bijak_count_apples/timeline.json
# = validate → audio (align, cues, SRT, soundtrack) → render (330 frames) → qa (expect 20/20)
# outputs: examples/bijak_count_apples/out/{bijak_count_apples.mp4, captions.srt, words.json, cues.json,
#          mix_final.wav, audio_report.json, render_report.json, qa_results.json, contact_sheet.jpg}
```
A committed copy of the delivered render is in `examples/bijak_count_apples/render/` (sha256 `283069d3…a0b2`).
**Measured rebuild (2026-11-29, same toolchain):**
- `words.json`, `captions.srt` and `audio_report.json` were **identical**; the decoded audio stream md5 was
  identical; QA was 20/20 again.
- Rendered RGB frames are deterministic: the same sha256 across separate processes.
- The **MP4 bytes differed** (sha256 `e57fbf9d…` vs `283069d3…`). Decoded frames 0–104 were identical. From frame
  105, the two encodes differ slightly; both are equally close to the source frames (PSNR 40.09/40.09, 37.87/37.87,
  37.43/37.44 dB at frames 100/150/240). This is x264 multithreaded encoding non-determinism, not a content change.
- Compare renders by decoded-frame PSNR against `spae stills`, not by MP4 hash.

## 5. Re-derive the Second Cup spec from the baseline (no film render)
```bash
python3 examples/second_cup/port_from_baseline.py      # rewrites characters/neighbour.json, scenes/*.json, timeline.json
python3 -m spae validate examples/second_cup/timeline.json
python3 -m spae audio examples/second_cup/timeline.json   # words.json = baseline (0 ms), SRT byte-identical, −14.0 LUFS
python3 -m spae stills examples/second_cup/timeline.json --at 5,25,45,57
```
`python3 -m spae render examples/second_cup/timeline.json` would re-render the whole film through SPAE (about
8 min). Per the mission constraint this was **not** done. The original `final.mp4` stays the deliverable.

## 6. Make a new production
1. Copy `examples/bijak_count_apples/` as a template.
2. Edit `characters/*.json` (CHARACTER_SCHEMA), `scenes/*.json` (SCENE_SCHEMA) and `timeline.json` (TIMELINE_SCHEMA).
   Put narration WAVs in `vo/`.
3. Run `python3 -m spae validate …`. Schema errors print the JSON path.
4. Run `python3 -m spae audio …`, then `stills --at …` to preview (word anchors need the audio step first), then
   `render`, then `qa`.
5. Register the production ID in `docs/MISSION_ID_REGISTRY.md`.

## 7. Verify public download of a delivered artifact
```bash
curl -sSL -H "Accept: application/vnd.github.raw" -o /tmp/f.mp4 \
  "https://api.github.com/repos/Polybeesnetwork/honeycomb-Uniting/contents/<path>?ref=<branch>"
sha256sum /tmp/f.mp4
```
Results from this session are in `DOWNLOAD_VERIFICATION.md`.

## Known environment pitfalls
- Sandbox resets wipe `/tmp`. Re-run step 1, which is idempotent.
- `Fontconfig warning … reset-dirs` lines are harmless noise from the host fontconfig.
- Do not use `pool.imap` for rendering (OOM on 4 GB). The pipeline uses batched `map` with B=24.
- ffmpeg two-pass `loudnorm` can fall back to dynamic mode. SPAE uses limiter + linear make-up instead
  (`audio/dsp.py: master`).
