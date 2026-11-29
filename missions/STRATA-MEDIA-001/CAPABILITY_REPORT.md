# CAPABILITY_REPORT — STRATA-MEDIA-001 (FORAGE phase)

Environment: Arena Agent Mode sandbox · Debian 12 · **2 vCPU, 3.9 GB RAM, no swap, no GPU** · 20 GB disk · Python 3.11.2 · Node 22.22.3.
Network allow-list: `github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org`.
Every row below was **tested in this session**, not inferred from documentation. Note: the sandbox was reset once between turns (pip/npm installs lost) → `tools/setup_env.sh` makes setup idempotent.

## Summary
| Capability | Status | How it was tested / evidence |
|---|---|---|
| **Native AI video generation** (Veo, Runway, Kling, Sora, Luma…) | ❌ **Unavailable** | No video tool in the agent toolset; no provider API keys in env (only `GH_TOKEN`/`GITHUB_TOKEN`); provider hosts not on allow-list. No paid service was purchased. |
| AI image generation | ✅ Available | Arena `generate_image` tool — 11 images produced (master, 8 shots, thumbnail + options). Supports **reference-image mode** (used for identity lock) and A/B option selection. Output ≈ 1376×768 (master 2560×1440). |
| Text-to-speech | ✅ Available | Arena `add_voice` (A/B audition, user picked) + `generate_speech` → 8 WAV clips, 44.1 kHz mono PCM. Max 10 clips/turn. No voice cloning used. |
| Local/offline TTS (Piper, Kokoro, Coqui, espeak-ng) | ❌ | Piper/Kokoro voice models live on Hugging Face (blocked, curl → 000); `espeak-ng` not installed and `deb.debian.org` blocked. |
| FFmpeg | ✅ (installed by us) | Not preinstalled. Static **ffmpeg n9.0.2** from PyPI wheel `imageio-ffmpeg==0.8.2`: libx264, libass, libfreetype, libharfbuzz, loudnorm, ebur128, xfade, zoompan, sidechaincompress, h264_metadata bsf all confirmed via `-buildconf` / `-filters`. |
| FFprobe | ✅ (installed by us) | npm `@ffprobe-installer/ffprobe` (static build, 2023). |
| Whisper (openai-whisper / faster-whisper / whisper.cpp) | ❌ weights | Package installable from PyPI, but weights host `openaipublic.azureedge.net` and Hugging Face are blocked (curl → 000). |
| **Word-level forced alignment** | ✅ **Substitute found** | PyPI `pocketsphinx==5.1.1` ships the en-US acoustic model + CMUdict **inside the wheel** → offline alignment at 10 ms resolution. All 79 words aligned, min posterior 0.87. Cross-checked against an independent energy-onset detector: max 66 ms, mean 31 ms (see QA). |
| Remotion | ❌ render blocked | `npm i remotion @remotion/renderer @remotion/cli` ✅ (v4.0.547), but `npx remotion browser ensure` → `ECONNRESET host: remotion.media` (Chrome Headless Shell download blocked). Puppeteer/Playwright Chrome hosts also blocked. |
| Python imaging / DSP | ✅ | numpy 2.4, Pillow 13, scipy 1.17, pyloudnorm 0.2, fonttools (WOFF2→TTF). |
| ImageMagick | ✅ preinstalled | `convert` 6.9.11 (used for QA contact sheets only). |
| Fonts | ✅ via npm | System has only DejaVu. Fetched OFL fonts **Inter** + **Cormorant Garamond** from `@fontsource/*` npm packages, converted WOFF2 → TTF. |
| Music generation models (MusicGen, Stable Audio) | ❌ | Weights on Hugging Face (blocked); no GPU. → **Original procedural score** synthesised in numpy/scipy (rights-clear). |
| AI upscaling (Real-ESRGAN etc.) | ❌ | Weights on GitHub *release assets* (`objects.githubusercontent.com` → blocked). → Lanczos ×1.75 + unsharp mask. |
| Depth estimation (for 2.5D parallax) | ❌ | MiDaS/Depth-Anything weights blocked; no torch. → no true parallax; camera moves are 2D. |
| Subtitle generation | ✅ | Own SRT writer from alignment timings; libass available (not needed — captions composited in Python for word highlighting). |
| GPU / CUDA | ❌ | No `/dev/nvidia*`, no `/dev/dri`. |
| Existing agent skills in the HIVE | ⚠️ none applicable | Repo contained only a synthetic inheritance fixture (`BOOTSTRAP.md`, `DNA/colony-03-test.json`, `hive/HL001`). No `~/.claude`, `~/skills` dirs. The supplied `SKILL.md` is the only video skill (preserved read-only at `reference/SKILL.md`, sha256 `0c5ebec4…7294`). |
| Google Drive connector | ✅ enabled by user | `upload_file` (≤ 100 MB workspace files) — used for private delivery of final assets. |
| Sub-agent spawning | ❌ | No multi-agent execution tool exists in this environment. All specialist roles were executed **sequentially by one agent** (see QA_REPORT §Swarm honesty). |

## What was actually used to make the video
**Genuine generated video footage: 0 seconds.** The film is **53.9 s of animated cinematic stills**:
AI stills (Arena image models) → Python/NumPy compositor (sub-pixel virtual camera, procedural rain/steam/dust/bokeh/light FX, grade, grain, dissolves, word-synced captions, watermark, end card) → raw RGB pipe → ffmpeg libx264. Audio: Arena TTS → PocketSphinx alignment → numpy procedural score + ambience → sidechain-style ducking → ffmpeg two-pass loudnorm (linear).

## Costs
$0 in purchases. No subscriptions, API credits or paid assets. Image and speech generation were Arena-provided tools within the session. All packages are open-source (ffmpeg LGPL/GPL build, PocketSphinx BSD, fonts OFL).

## Compute profile (measured)
| Step | Time |
|---|---|
| Audio build (alignment + score + mix + 2-pass loudnorm) | ~12 s |
| Full render 1617 frames @ 1080p (2 workers + x264 medium) | 443 s (~3.6 fps) |
| Automated QA | ~53 s |
| First render attempt | **OOM-killed** at frame ~750 (imap backlog) → fixed with bounded batches |
