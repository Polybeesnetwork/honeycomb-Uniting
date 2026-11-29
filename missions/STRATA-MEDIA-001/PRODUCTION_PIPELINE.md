# PRODUCTION_PIPELINE — reproducible instructions

## TL;DR
```bash
cd missions/STRATA-MEDIA-001
bash tools/run_all.sh        # setup → audio → thumbnail → render → QA   (~9 min on 2 vCPU)
```
Outputs: `07_final/final.mp4`, `07_final/captions.srt`, `07_final/thumbnail.png`, `06_qa/qa_results.json`.
The committed source assets (stills, master, VO clips) make the rebuild deterministic: the audio mix is byte-identical across runs (verified by md5), and the render uses fixed RNG seeds.

## Pipeline diagram
```
 brief/script ─► story_plan (GATE 1) ─► bibles + master still (GATE 2, A/B)
                                              │
            ┌─────────────────────────────────┴───────────────────────────┐
     AUDIO FIRST                                                    VISUALS
  add_voice (A/B) → generate_speech ×8 (one per sentence group)   generate_image ×8
            │                                                     (character shots in
  build_audio.py                                                   reference-image mode
   ├ PocketSphinx forced alignment → words.json                    with master_still)
   ├ timeline from REAL durations + pauses → timeline.json               │
   ├ cuts at pause midpoints / cue gaps → shots                          │
   ├ cues + SRT (≤42 chars, balanced)                                    │
   ├ procedural score + rain/wind, ducking −12 dB                        │
   └ pre-limit → loudnorm 2-pass linear → mix_final.wav                  │
            └────────────────────────┬────────────────────────────────────┘
                              render_video.py
   per frame: virtual camera (bicubic affine) → anchored FX → dissolves → light dissolve
   → vignette + caption shade → grain → word-synced captions → end card → fades → watermark
   → raw RGB pipe → ffmpeg libx264 (CRF 19, VBV 9M, BT.709) + AAC 320k
                                     │
                                  qa.py  (25 automated checks on the decoded MP4)
```

## Step by step

### 0. Environment (`tools/setup_env.sh`)
Uses only PyPI and npm (the only reachable registries):
- `imageio-ffmpeg` → static ffmpeg 9.0.2 (x264, libass, loudnorm, ebur128…)
- `@ffprobe-installer/ffprobe` → ffprobe
- `pocketsphinx` (bundled en-US model) → alignment
- `numpy scipy pillow pyloudnorm fonttools brotli`
- `@fontsource/inter`, `@fontsource/cormorant-garamond` → WOFF2 → TTF into `assets/fonts/`
Put the tools on PATH: `export PATH=/tmp/strata-tools/bin:$PATH`.

### 1. Bibles and master still
Lock `01_bible/character_bible.md` and `style_bible.md`. Generate the master with A/B options and keep the user's pick as `01_bible/master_still.png`.

### 2. Voice-over
- Audition the voice (`add_voice`, ~40-word excerpt of the real script) and let the user pick.
- Generate **one clip per sentence or sentence pair**. This makes the pauses yours to control (`pause_after` in `02_plan/timeline_config.json`) and keeps alignment robust.
- Place the clips in `03_audio/vo/voNN.wav`.

### 3. Audio build (`tools/build_audio.py`)
Edit `02_plan/timeline_config.json` (lines, cues, pauses, key words, shots, end card) and run. It produces `02_plan/timeline.json`, `03_audio/words.json`, `07_final/captions.srt`, `03_audio/mix_final.wav` and `03_audio/loudnorm_report.json`.
Shot cut rule: the middle of the pause after `cut_after`, or the word gap before `cut_at_cue`.

### 4. Shot stills
Prompts are in `02_plan/prompts.md`. For character shots: reference image = master, prompt = `"Same woman as the reference image…" + CHAR + action + STYLE`. Save the files to `assets/stills/<id>.png` and set FX anchors (normalised source coordinates) in `ANCHORS` in `render_video.py`.

### 5. Render (`tools/render_video.py`)
- Preview individual frames fast: `python3 tools/render_video.py --stills 3,13,25,47`. PNGs go to `06_qa/preview/`.
- Full render: `python3 tools/render_video.py [--workers 2 --crf 19 --maxrate 9M]`.
- Memory: about 1.2 GB peak with 2 workers (after the bbox-crop fix). Frames are submitted in batches of 24.

### 6. Thumbnail (`tools/make_thumbnail.py`)
Generate a reference-locked base image with negative space on the left. The title is typeset in code (Cormorant Garamond plus an Inter label). Output is 1280×720 PNG, < 2 MB (YouTube spec).

### 7. QA (`tools/qa.py [video]`)
Runs 25 checks on the decoded file and writes the JSON, frames and contact sheet. **Fix every FAIL and re-render** (3 loops maximum, per the skill).

## Key parameters (single source of truth)
| Parameter | Where | Value |
|---|---|---|
| Pauses | timeline_config `pause_after` | 0.6 s within a scene, 1.2–1.3 s at scene ends |
| Crossfade | timeline_config `crossfade` | 0.6 s |
| End card | timeline_config `end_card` | 10.6 s, text fade-in 0.8 s, fade-out 0.9 s |
| Camera | timeline_config `shots[].camera` | zoom pair + pan pair (fractions of frame) |
| Grade | render_video `GRADES` | night / dusk / morning / golden |
| Watermark | render_video `WM_*` | "faiz agentic", Inter 23 px, 58 %, 3 % margins |
| Loudness | build_audio `loudnorm_two_pass` | I −14, TP −1.5, LRA 11, linear |
| Ducking | build_audio | −12 dB music / −5 dB ambience, attack 80 ms, release 450 ms |

## Upload checklist (YouTube)
- Upload `final.mp4` and `captions.srt` (English) and set `thumbnail.png`.
- **Enable "Altered or synthetic content" disclosure.** Imagery is AI-generated and the voice is synthetic.
- Paste the description from `07_final/youtube_metadata.md`. It contains the support message, which must stay in the description as well as on screen.
