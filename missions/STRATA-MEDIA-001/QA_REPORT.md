# QA_REPORT — STRATA-MEDIA-001 pilot

> **Verification level: SELF-ASSESSMENT.** No independent Sentinel/QA agent exists in this environment. Checks were done by (a) the automated script `tools/qa.py`, which measures the **rendered** `07_final/final.mp4` (decoded frames and decoded audio, not the plan), and (b) my visual review of frames decoded from the MP4. Raw results: `06_qa/qa_results.json`, `06_qa/audio_balance.json`, frames in `06_qa/frames/`, `06_qa/contact_sheet.jpg`.

## 5-line summary
1. Playable 53.9 s MP4 (H.264 High, 1920×1080, 30 fps, BT.709, AAC 48 kHz stereo 300 kb/s, 9.4 Mb/s). It decodes cleanly, all 1617 frames.
2. Audio −13.9 LUFS (pyloudnorm −13.89), true peak −2.4 dBTP, 0 clipped samples. Voice is 19.9 dB above the music bed, ducking depth 10.9 dB.
3. Captions are within 66 ms (max) / 31 ms (mean) of an independent energy-onset detector. The SRT is valid with lines of 42 characters or fewer.
4. The watermark was detected on all 82 sampled frames, including the first and last, and never overlaps captions or the end card. The end card is readable for 8.92 s and its text is verbatim.
5. Automated checks: **25 PASS / 0 FAIL**. Open issues are creative, not technical: animated stills instead of real footage, slight hair drift in s2a, soft upscaled stills.

## Automated checks (final run)
| # | Check | Measured | Target | Result |
|---|---|---|---|---|
| 1 | Container / codec | MP4 / H.264 High | mp4 / h264 | PASS |
| 2 | Resolution | 1920×1080 | 1920×1080 | PASS |
| 3 | Frame rate | 30/1 | 30 | PASS |
| 4 | Pixel format / colour | yuv420p, BT.709 (primaries/transfer/matrix tagged) | yuv420p bt709 | PASS |
| 5 | Audio codec | AAC 48 kHz 2 ch 300 kb/s | AAC 48k stereo | PASS |
| 6 | Runtime | 53.90 s | 30–60 s | PASS |
| 7 | Full decode | no errors | clean | PASS |
| 8 | Frame count | 1617 | 1617 | PASS |
| 9 | Integrated loudness | −13.9 LUFS | −14 ± 1 | PASS |
| 10 | True peak | −2.4 dBTP | < −1 dBTP | PASS |
| 11 | Clipping | 0 samples ≥ 0.999 FS | 0 | PASS |
| 12 | Voice start (hook) | 1.11 s | ≤ 1.5 s | PASS |
| 13 | SRT validity | 16 cues, monotonic, no overlaps | valid | PASS |
| 14 | SRT line length | max 42 chars | ≤ 42 | PASS |
| 15 | Caption sync (independent) | 14 measurable cues, max 66 ms, mean 31 ms | ≤ 100 ms | PASS |
| 16 | Watermark on every sampled frame | 82/82, min contrast 83.7 levels | > 6 | PASS |
| 17 | Captions vs watermark | caption max x 1476 < watermark x0 1719 | no overlap | PASS |
| 18 | Caption safe margin | text zone ends y = 988 (8.5 %) | ≥ 8 % | PASS |
| 19 | End-card text vs watermark | text box y ≤ 710, watermark y ≥ 1024 | no overlap | PASS |
| 20 | End card readable | 8.92 s at full opacity (10.62 s visible) | ≥ 8 s | PASS |
| 21 | Support message intact | verbatim string match | verbatim | PASS |
| 22 | No dead air | min frame change 2.60 levels per second | > 0.3 | PASS |
| 23 | No freezes ≥ 2 s | none (freezedetect) | none | PASS |
| 24 | No unintended black | none (blackdetect) | only fades | PASS |
| 25 | Visual arc | warmth R/B 0.86 → 0.80 → 1.36 → 1.88; luma 59 → 93 → 137 → 108 | scene 4 warmer and brighter than scene 1 | PASS |

### How caption sync was verified independently
SRT cue starts come from PocketSphinx forced alignment. To avoid grading the aligner against itself, `qa.py` runs a separate detector on the voice stem: 10 ms RMS, threshold −38 dB relative to the maximum, at least 150 ms of silence before an onset. It compares the detected onsets with every cue that starts after a pause. All deltas are negative (−10 to −66 ms), so captions appear marginally *before* the voice. That is the preferred direction, and the lead comes from the aligner marking soft consonant onsets that the energy threshold misses. On screen, captions fade in over the 120 ms before the cue.

## Visual review (self-assessed from MP4 frames)
| Item | Finding | Status |
|---|---|---|
| Hook < 5 s | Rain window with caption "If you're watching this late at night…" from 1.1 s | OK |
| Text cut-off or low contrast | Initial preview: words not yet spoken (43 % alpha) were weak over the bright s3a curtains. **Fixed**: alpha raised to 65 %, plus a wide soft glow and a bottom gradient. Re-checked at 100 % crop (`06_qa/qa_crops_caption_and_light_dissolve.jpg`) | Fixed |
| End-card layout | Preview had an orphan line ("helpline."). **Fixed** with balanced wrapping: now 3 even lines plus an amber "You deserve support." | Fixed |
| Character drift | Face, cardigan and palette are consistent across s2a, s2b, s3a, s4a, s4b and the thumbnail. **s2a**: hair renders as a loose chin-length bob, while the master and other shots show it tied back (minor). Mug colour varies slightly (grey vs off-white) | Minor, flagged |
| Repeated clips | Each still is used exactly once. The s4b image is reused only as the heavily blurred end-card background (intentional) | OK |
| Colour grade | One shared curve with a per-scene temperature arc. Transitions read as intentional progression | OK |
| Compression | At 9.1 Mb/s video the grain stays organic, with no banding or blocking visible at 100 % on sampled frames | OK |
| Motion | Sub-pixel bicubic camera with no stair-stepping at 30 fps (frame differences are smooth). Procedural rain, steam, dust and motes add motion to every shot | OK |
| AI artefacts | No malformed hands in s2b or s3a. The phone screen is blank (no fake UI text) | OK |

## Audio (from stems, `06_qa/audio_balance.json`)
| Metric | Value |
|---|---|
| Voice loudness (active) | −15.8 LUFS (pre-normalisation) |
| Music + ambience under voice | −35.7 LUFS → **voice-to-bed +19.9 dB** |
| Music + ambience in gaps | −24.8 LUFS → **ducking depth 10.9 dB** (spec 10–14) |
| Loudnorm | 2-pass, **linear** mode (a pre-limiter at −2.7 dBFS prevents the dynamic-mode fallback seen in the first attempt) |

I cannot listen to audio in this environment, so intelligibility is inferred from these metrics, the TTS source quality and correct alignment of all 79 words. A human listening pass is recommended (see limitations).

## Refinement log (REFINEMENT phase: real issues found and fixed)
| # | Issue | Fix |
|---|---|---|
| R1 | Sandbox reset wiped installed tools | `tools/setup_env.sh` (idempotent) |
| R2 | Loudnorm fell back to *dynamic* mode (possible pumping) | Pre-gain plus brick-wall limiter, so pass 2 runs linear |
| R3 | Transformation shot s3a was only 3.1 s | Added `cut_at_cue`, which cuts inside a line at a word gap. s3a is now 5.7 s and s2a 6.9 s |
| R4 | First full render **OOM-killed** | Bounded batch submission instead of `imap` |
| R5 | First encode ran at ~40 Mb/s (128 MB for half the video) | VBV cap 9 M, CRF 19, aq-mode 3, grain 3 % → 2.5 % |
| R6 | Low-contrast upcoming caption words; end-card orphan | Alpha and glow changes; balanced wrap |
| R7 | Missing BT.709 primaries/transfer VUI tags | Lossless `h264_metadata` bitstream fix plus a render-script patch for future runs |
| R8 | Caption cache ~600 MB per worker | Crop layers to bbox (verified pixel-identical output, max diff 0) |
| R9 | SRT lines up to 48 chars | Balanced 2-line wrap at 42 chars or fewer |

## Swarm honesty
No specialist sub-agents were spawned. None can be spawned in this environment. One agent did creative direction, asset generation, consistency control, audio, composition, research and QA in sequence. The **human Colonel acted as gatekeeper** for three A/B decisions: master still, narrator voice and thumbnail base. QA is self-assessment backed by measurement.

## Remaining limitations (honest)
1. **Not generated video.** Motion is a simulated camera plus procedural overlays on stills. There is no real character motion (blinking, hand movement) and no parallax.
2. Stills are ~1376 px wide, upscaled ×1.75 with Lanczos, so fine detail is softer than native 1080p footage.
3. Minor hair-style drift in s2a. The master still itself shows tied-back hair instead of the brief's "short dark hair" (see character bible).
4. No human listening test. The music is procedurally synthesised: tasteful but simpler than a composed score.
5. Rain, steam and dust overlays are screen-space, so rain on glass is not masked to the window region in s1a.
