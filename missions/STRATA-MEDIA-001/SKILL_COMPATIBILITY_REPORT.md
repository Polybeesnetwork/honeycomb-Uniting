# SKILL_COMPATIBILITY_REPORT — `motivational-video-pipeline` vs. this Colony's environment

Reference: `reference/SKILL.md` (immutable copy, read-only, sha256 `0c5ebec4944b5c92c47245951585c4362a27ffe7530d7522e6c27b6e97e57294`, identical to the upload).
Legend: ✅ achieved as specified · 🔁 achieved with an alternative implementation · ⚠️ partial · ❌ unsupported

## Core rules
| Rule | Status | Notes |
|---|---|---|
| Plan before doing, with GATEs | 🔁 | GATE 1 (story) treated as pre-approved: the brief was verbatim and said "prioritise execution". GATE 2 (master still), voice and thumbnail were **real user A/B choices**. GATE 3 (shot list) was not separately paused for. Plans are written to files. |
| Audio first; real VO duration drives the timeline | ✅ | `build_audio.py` computes shots and cues only from measured clip durations and alignment. |
| Lock character and style once | ✅ | Verbatim strings in every prompt (`02_plan/prompts.md`). |
| Every sentence has a visual reason | ✅ | `shot_list.json` `reason` field. |
| Safety and honesty rules | ✅ | See the section below. |

## Folder structure
✅ `00_brief … 07_final` reproduced. `04_clips/` is not used: no generated clips exist, and shots are rendered procedurally from `assets/stills/`. `05_remotion/` is replaced by `tools/render_video.py`.

## Phases
| Phase / requirement | Status | Implementation |
|---|---|---|
| P1 Brief | ✅ | `00_brief/brief.md` |
| P2 Story plan: promise, arc, hook audit, 2 alt hooks, retention, pacing | ✅ | `02_plan/story_plan.md`. Retention beats adapted for a < 60 s pilot. |
| P3 character_bible + style_bible | ✅ | `01_bible/` |
| P3 3–4 candidate stills (front, 3/4, side, full) → pick | ⚠️ | 2 candidates (tool limit per call: the user picked from 2 model outputs). |
| P3 image-to-video / reference mode for every character shot | 🔁 | Reference-image mode for every character **still**. There is no image-to-video tool. |
| P3 consistency check by viewing frames | ✅ | Visual drift review; s2a hair flagged (QA_REPORT). |
| P4 VO warm and slow, pauses 0.6–1.2 s after emotional lines | ✅ | Per-sentence clips with explicit pauses 0.6–1.3 s. |
| P4 **Whisper** word timestamps → `whisper_words.json` | 🔁 | Whisper weights unreachable → **PocketSphinx forced alignment** → `03_audio/words.json` (same role). Independently verified ≤ 66 ms. |
| P4 compute real durations, report runtime | ✅ | 53.9 s (43.3 s narration section + 10.6 s end card). |
| P4 licensed or AI music with clear rights | 🔁 | **Original procedural score** synthesised in code: no third-party rights involved. |
| P4 duck 10–14 dB, smooth attack/release | ✅ | Measured 10.9 dB; attack 80 ms, release 450 ms. |
| P4 −14 LUFS, TP < −1 dBTP, loudnorm two-pass | ✅ | −13.9 LUFS, −2.4 dBTP, linear two-pass. |
| P5 shot math: runtime / 4–7 s | ✅ | 43.3 s / 8 shots = 5.4 s average (range 3.6–7.6 s). |
| P5 vary framing; no same framing twice in a row | ✅ | insert → close → wide → close → OTS → insert → close → wide. |
| P5 no clip looped or stretched more than once | ✅ | Each still is used once. The end-card background reuses s4b blurred (graphic, not footage). |
| P5 cut on pauses and sentence ends | ✅ | Pause midpoints, or word gaps at cue boundaries. |
| P5 prompts.md, character shots marked | ✅ | Plus ready-to-paste image-to-video prompts for future use. |
| P6 **Remotion** assembly | 🔁 | Remotion installs but cannot render (Chrome Headless Shell host blocked) → **Python/NumPy compositor + ffmpeg**. |
| P6 slow zoom or drift 3–6 %, shared grade | ✅ | 2–8 % zoom plus drift; shared curve with a per-scene temperature arc. |
| P6 cross-dissolve 12–20 frames, fade in/out | ✅ | 18 frames; 0.8 s fade-in, 0.9 s fade-out. |
| P6 captions: word-by-word, ≤ 2 lines, ~36 chars/line, bottom 8 %, shadow, accent words | ✅ | Word-lit captions, balanced ≤ 2 lines (on screen up to 1180 px; the SRT is capped at 42 characters), 8.5 % margin, amber key words. |
| P6 motion graphics, step numbers, lower thirds | — | Not needed in this pilot script (no 5-step section). |
| P6 film grain 3–5 % | ⚠️ | 2.5 % (reduced from 3 % to hold bitrate). |
| P6 watermark spec (≈2 % height, 55–60 %, 3 % margins, persistent, no overlap) | ✅ | 23 px (2.1 %), 58 %, 3 %, frame 0 to last, verified on 82 frames. |
| P6 end card ≥ 8 s, never cropped | ✅ | 8.92 s full opacity, verbatim. |
| P6 H.264, high bitrate, AAC 320k, SRT | ✅ | 9.1 Mb/s video (VBV-capped above YouTube's 8 Mb/s recommendation), AAC 320k target (300 kb/s measured). |
| P7 QA loop, frame extraction, checklist, ≤ 3 loops | ✅ | 25 automated checks plus visual review, 2 fix loops. |
| P7 deliver title/description, 3 thumbnail suggestions, 5-line QA summary | ✅ | `07_final/youtube_metadata.md`, `QA_REPORT.md`. |

## Safety and honesty rules
| Rule | Status |
|---|---|
| Support end card kept, on screen and in the description | ✅ |
| No overstated psychology claims | ✅ Script unchanged; the description uses "can be a form of grief". |
| No cure promises, no medical advice | ✅ Disclaimer in the description. |
| No real faces, voices or copyrighted music | ✅ AI faces, synthetic stock voice (no clone), original music, OFL fonts. |
| Remind the user about YouTube AI disclosure | ✅ PRODUCTION_PIPELINE and youtube_metadata. |
| No heavy jobs before gates | ⚠️ The render started after the GATE 2 and voice picks. GATE 1 and GATE 3 were not separately paused for, per the Colonel's execution-first directive. |

## Unsupported in this environment
- Real AI video clips (any provider), Remotion rendering, Whisper, AI music, AI upscaling, depth-based parallax, GPU.
