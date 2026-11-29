# SKILL_IMPROVEMENTS — proposed adaptations to `motivational-video-pipeline`

The original `reference/SKILL.md` is preserved unchanged. These are **proposals** for Sentinel review and Colonel approval.

## P1. Add a "Phase 0: Capability probe" before the brief
The skill assumes Remotion, Whisper and a clip tool exist. Add a mandatory probe that tests each one: run the binary, download a model, render one frame. It writes `CAPABILITY_REPORT.md` and selects a **tier**:
- **Tier A:** external image-to-video available → skill as written.
- **Tier B (this mission):** stills only → animated-still compositor plus procedural FX, disclosed.
- **Tier C:** no image generation → typographic or motion-graphic video.

## P2. Whisper fallback chain
`whisper → faster-whisper → PocketSphinx forced alignment (pip, model bundled) → per-sentence clip boundaries`.
Since the script is known, **forced alignment is the better fit than transcription**: it cannot mis-hear words. Add an **independent sync check** (energy onsets) so that QA doesn't grade the aligner against itself.

## P3. Generate the VO per sentence (or sentence pair)
This gives exact control over the 0.6–1.2 s pauses without editing audio, and it makes alignment trivially robust. Keep emotionally linked pairs ("You're not weak. And you're not alone.") in one clip for natural intonation.

## P4. Remotion fallback: a "frame-function compositor"
When Chromium can't be installed, a pure Python/NumPy `render_frame(i) → RGB` piped to ffmpeg reproduces the Remotion model: deterministic, frame-addressable, previewable per frame. Mandatory engineering notes:
- Bounded batch submission (an `imap` backlog OOM-killed the first render on 3.9 GB).
- Crop cached text layers to their bounding box.
- Convert RGB to YUV with `scale=out_color_matrix=bt709` and write VUI tags. Otherwise players assume BT.601 and the colours shift.
- Cap the bitrate with VBV (`-maxrate 9M -bufsize 18M`). Per-frame random grain otherwise drives CRF 18 to about 40 Mb/s.

## P5. Loudnorm: force linear mode
Two-pass loudnorm silently falls back to *dynamic* mode when the target gain would breach the TP ceiling. Pre-gain to the target and brick-wall limit at about −2.7 dBFS before pass 2. Then assert `normalization_type == "linear"` in QA.

## P6. Cut-point rule extension
Allow cuts **inside** a VO line at caption-cue boundaries (`cut_at_cue`). Otherwise short lines force sub-4 s shots on the most important visual (the transformation shot was 3.1 s before this change).

## P7. Gender/ethnicity lock as an explicit gate question with a default
The skill says "ask the user". In execution-first missions, lock a documented default, surface it in the character bible as overridable, and let the A/B master pick act as confirmation.

## P8. Spec-vs-master reconciliation step
After the master is picked, diff it against the character string (here the brief said "short hair" and the master showed tied-back hair). Either regenerate or update the string *before* generating shots, so that the reference image and the text never conflict.

## P9. QA additions (all implemented in `tools/qa.py`)
- Decode-level watermark detection (mask contrast) instead of visual inspection.
- Geometric overlap test (caption, end card and watermark bounding boxes).
- Visual-arc metric: per-scene luma and R/B warmth must progress with the emotional arc.
- freezedetect and blackdetect for dead air.
- Voice-to-bed ratio and measured ducking depth from stems.
- SRT line length ≤ 42 and monotonic, non-overlapping cues.

## P10. Thumbnail
Generate the thumbnail base with negative space in the prompt, and **typeset the title in code**. AI-rendered text is unreliable, and code-typeset text guarantees spelling and brand fonts.

## P11. Grain spec
Change "3–5 %" to "2–5 %, subject to bitrate budget". At 1080p30 / 9 Mb/s, 2.5 % luminance grain weighted toward mid-tones looked organic without blocking.

## P12. Untested leads for a future Colony (not validated: do not inherit as capabilities)
- `@sparticuz/chromium` (npm) ships a compressed Chromium binary *inside the npm package*. It could serve as Remotion's `browserExecutable` behind the npm-only allow-list. **Untested.**
- PyPI-hosted ONNX TTS or depth models could enable local TTS or parallax if any wheel bundles weights. **Not investigated.**
