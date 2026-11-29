# QA REPORT — STRATA-MEDIA-002 "The Second Cup"

**Status: SELF-ASSESSMENT.** The checks were run by the same agent that made the film, using `tools/qa.py`. No independent verifier agent was available. Every value below was **measured on the rendered `07_final/final.mp4`**, not on the plan. Raw data: `06_qa/qa_results.json`.

File: `07_final/final.mp4` · 67,201,046 bytes · sha256 `010b052d2441461baf7b71162dd4b634d4d373e6a29aa30ad1a8bdb1a7388daa`

**Result: 28 / 28 PASS**

| # | Check | Measured | Target |
|---|---|---|---|
| 1 | Container / codec | MP4, H.264 High | mp4 / h264 |
| 2 | Resolution | 1920×1080 | 1920×1080 (16:9) |
| 3 | Frame rate | 30/1 | 30 fps |
| 4 | Pixel format / colour | yuv420p, BT.709 matrix/primaries/transfer | BT.709 |
| 5 | Audio | AAC 48 kHz stereo, 311 kb/s | AAC 48k stereo |
| 6 | Runtime | 73.40 s (62.4 s story + 11 s end card) | 73.4 s |
| 7 | Full decode | clean | no errors |
| 8 | Frame count | 2202 | 2202 |
| 9 | Integrated loudness | **−14.0 LUFS** (LRA 5.3 LU) | −14 ±1 |
| 10 | True peak | **−3.6 dBTP** | < −1 dBTP |
| 11 | Clipping | 0 samples; sample peak −3.60 dBFS | 0 |
| 12 | Narration placement (cross-correlation in decoded audio) | +3 ms for n1, n2 and n3 | ≤ 20 ms |
| 13 | SRT valid / monotonic | 6 cues | valid |
| 14 | SRT line length | max 31 chars | ≤ 42 |
| 15 | SRT end-card cue | verbatim | verbatim |
| 16 | Caption sync vs energy onsets | **max 30 ms, mean 20 ms** (5/5 cues) | ≤ 100 ms |
| 17 | Burned-in word highlight vs aligned word time | 0 ms | ≤ 1 frame |
| 18 | Watermark spec | "faiz agentic", white at 58%, 23 px (2.1% of height), margins R 3.0% / B 3.4% | white, 55–60%, ~2%, ~3% |
| 19 | Captions vs watermark | no overlap (caption max x 1481 px; watermark starts at x 1717 px) | none |
| 20 | Caption safe margin | baseline 9.2% from bottom | ≥ 8% |
| 21 | End-card text vs watermark | no overlap | none |
| 22 | End card readable | **9.10 s** at full opacity | ≥ 8 s |
| 23 | Support message | verbatim | verbatim |
| 24 | Watermark on decoded frames | 367/367 frames at 5 fps; min contrast 118.8 levels | > 6 levels |
| 25 | Continuous animation | min mean change between 1 s frames: 2.28 levels | > 0.3 |
| 26 | Frozen segments ≥ 2 s (story) | none | none |
| 27 | Black segments | none | intro/outro fades only |
| 28 | Visual arc | luma 105 (Habit) → 179 (Change); warmth R/B 1.04 → 1.45 (Reaching out) | later beats brighter and warmer |

## Mix balance (from `03_audio/loudnorm_report.json`)

- Voice level during speech: −16.7 LUFS. The bed under the voice: −30.6 LUFS. **Voice is 13.9 dB above the bed.**
- Ducking depth: 14 dB.
- Mastering: pre-gain, then a brick-wall limiter with a −3 dBFS ceiling (≤ 5.1 dB of gain reduction, on transients only), then a single *linear* make-up gain. No dynamic loudnorm was used.

## Fix made during QA

The first render failed check 16 (max 130 ms). PocketSphinx had pinned the first word of n2 and n3 to 0.00 s, inside the TTS leading silence. I made two changes:

- The first-word onset is now refined with a leading-silence detector (5 ms RMS, −45 dB). The original aligner time is kept as `start_aligner` in `words.json`.
- The video was re-rendered so the burned-in captions use the corrected timing.

The audio was bit-identical before and after (same md5).

**Caveat:** the QA onset detector (10 ms RMS, −38 dB) is related to the refinement method. For those two cues the sync check is therefore not fully independent.

## Not verified
- No human listening or viewing test, and no test on phone speakers.
- No YouTube upload test.
- No check of emotional effect beyond the author's own review of the contact sheet and preview frames.
