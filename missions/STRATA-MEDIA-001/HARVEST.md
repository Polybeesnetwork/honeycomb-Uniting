# HARVEST — reusable knowledge for future Colonies

Status of every item: **candidate**. It is validated in this Colony's sandbox and is subject to Sentinel verification and Colonel approval before Honeycomb inheritance. Nothing here is a claim of general capability improvement.

## 1. Validated technologies (tested end to end in this mission)
| Asset | Validated for | Evidence |
|---|---|---|
| `imageio-ffmpeg` wheel → static ffmpeg 9.0.2 | ffmpeg with no apt or internet beyond PyPI (x264, libass, loudnorm, ebur128, xfade, bsf) | rendered final.mp4 |
| `@ffprobe-installer/ffprobe` (npm) | ffprobe binary via npm | QA probe |
| `pocketsphinx==5.1.1` (PyPI, model bundled) | **offline word-level forced alignment** | 79/79 words, ≤ 66 ms vs an independent detector |
| `@fontsource/*` + fontTools | premium OFL fonts as TTF without a font CDN | captions, end card, thumbnail |
| Arena `generate_image` reference mode | character-consistent stills from one master | 6 character shots + thumbnail, one minor drift |
| Arena `add_voice` / `generate_speech` | user-selected synthetic narration, sentence-level clips | 8 clips, intelligible alignment |
| Google Drive connector `upload_file` | private delivery of deliverables ≤ 100 MB | see mission README |

## 2. Reusable code (`tools/`)
| File | Purpose | Reuse notes |
|---|---|---|
| `setup_env.sh` | Idempotent bootstrap from PyPI and npm only | Survives sandbox resets; prints the PATH export |
| `build_audio.py` | Alignment → timeline → cues/SRT → procedural score + ambience → ducking → linear 2-pass loudnorm | Driven entirely by `02_plan/timeline_config.json`; swap the script and VO clips for a new video |
| `render_video.py` | Frame-function compositor: virtual camera, 8 procedural FX, grade, grain, dissolves, word-lit captions, watermark, end card, x264 BT.709 | `--stills t1,t2` for instant previews; FX registry `FX = {...}` is extensible |
| `make_thumbnail.py` | AI base + code-typeset title, YouTube 1280×720 < 2 MB | Change the strings and the base image |
| `qa.py` | 25 measured checks on the decoded MP4 + frames + contact sheet | Exit criteria for any future video mission |
| `run_all.sh` | One-command rebuild | ~9 min on 2 vCPU |

## 3. Production patterns (prompts and process)
- **Character string + style suffix + "Same woman as the reference image, identical face, hair and outfit:"** prefix with a reference image. This held identity across 6 shots and a thumbnail.
- **Face-risk framing:** hands insert, back view, three-quarter back, profile. No artefacts were visible.
- **Phone screens:** say "plain blank light (no readable text, no icons)" to avoid fake UI.
- **Thumbnail:** prompt for "clean dark negative space on the left two-thirds", then typeset the title in code.
- **Emotional arc as measurable data:** per-scene grade presets plus a music intensity curve sharing one timeline. QA verifies luma and warmth progression.
- **Voice audition text = the real hook line**, so the A/B audition doubles as a preview.

## 4. Technical discoveries (gotchas)
1. Sandbox resets between turns wipe pip and npm installs. Keep the bootstrap idempotent and keep tool caches in `/tmp`.
2. Empty directories are not persisted (git). Scripts must `makedirs` their outputs.
3. `multiprocessing.Pool.imap` plus a slower consumer (x264) causes unbounded RAM growth and an OOM kill. Use bounded batches.
4. Per-frame random grain is the dominant bitrate cost. Cap it with VBV.
5. rawvideo RGB → yuv420p defaults to the BT.601 matrix. Set `out_color_matrix=bt709` and tag VUI (`colorprim/transfer/colormatrix`). `h264_metadata` can fix tags losslessly afterwards.
6. ffmpeg loudnorm silently switches to dynamic mode. Pre-limit, then check `normalization_type`.
7. Remotion's npm install works but rendering needs a Chrome download from `remotion.media` or `storage.googleapis.com` (blocked here).
8. GitHub *release assets* (`objects.githubusercontent.com`) are blocked even though `github.com` is allowed. Most model weights (Real-ESRGAN, whisper.cpp ggml) are therefore unreachable.
9. Arena TTS is limited to 10 clips per turn. Budget sentence-level clips (8 used plus 2 spare for retakes).

## 5. Media assets (licensing)
| Asset | Origin | Rights note |
|---|---|---|
| `assets/stills/*.png`, `01_bible/master_still.png` | AI-generated in-session (Arena image models) | Original AI imagery; no real-person likeness intended. Disclose as synthetic. |
| `03_audio/vo/*.wav` | Arena TTS stock voice chosen by A/B | Synthetic voice, no clone. Disclose as synthetic. |
| Score and ambience | Procedurally synthesised by `build_audio.py` | Original, no third-party samples |
| Fonts | Inter, Cormorant Garamond | SIL Open Font License 1.1 |

## 6. Honeycomb inheritance package (proposed)
```
capability: animated-still cinematic video pipeline (Tier B)
status: candidate (self-verified, awaiting Sentinel)
inputs: script lines + VO clips + stills (+ master still)
outputs: final.mp4 (1080p30 H.264/AAC), captions.srt, thumbnail.png, qa_results.json
validated_env: 2 vCPU / 3.9 GB / no GPU / PyPI+npm-only network
known_limits: no generated motion of subjects; 2D camera only; procedural music
evidence: missions/STRATA-MEDIA-001/06_qa/qa_results.json (25/25 PASS)
```

## 7. Next upgrades, ranked by impact
1. **Image-to-video** (Veo, Kling, Runway; needs Colonel authorisation for credits). Paste-ready prompts are in `02_plan/prompts.md`. The compositor already handles grade, captions, watermark and end card, so swap in clips for stills.
2. Depth-based 2.5D parallax (needs depth model weights).
3. AI upscaling of the stills to 2–4K.
4. A composed or licensed score, or a human-reviewed AI music track.
5. A Remotion path via an npm-bundled Chromium (untested lead, see SKILL_IMPROVEMENTS P12).
