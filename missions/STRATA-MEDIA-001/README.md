# STRATA-MEDIA-001 — BEYOND GRIEF pilot: "If Your Heart Is Broken, Watch This"

**Result:** ✅ A playable 53.9 s cinematic MP4 was rendered. It is 1920×1080, 30 fps, H.264 High with AAC, at −13.9 LUFS. The automated QA scored 25/25 PASS (self-assessment).
**Method (disclosed):** **animated cinematic stills, not generated video.** The stills are AI-generated and reference-locked to one master character image. They are animated with a sub-pixel virtual camera and procedural effects (rain, headlight sweep, phone glow, steam, sun bloom, dust, golden motes). Narration is synthetic TTS with PocketSphinx word alignment. The score is original and procedural. Everything is composed by a Python/NumPy frame compositor and encoded with ffmpeg/x264. No AI video generator was available or purchased.

## Deliverables
| # | File | |
|---|---|---|
| 1 | `07_final/final.mp4` | the pilot video (63 MB, 9.4 Mb/s) |
| 2 | `07_final/captions.srt` | 16 cues, word-aligned, lines of 42 characters or fewer |
| 3 | `07_final/thumbnail.png` | 1280×720, 1.2 MB |
| 4 | `CAPABILITY_REPORT.md` | what was tested, and what is available vs. unavailable |
| 5 | `QA_REPORT.md` | 25 measured checks, visual review, refinement log, limitations |
| 6 | `PRODUCTION_PIPELINE.md` | reproducible instructions (`tools/run_all.sh`) |
| 7 | `HARVEST.md` | reusable technologies, code, prompts, gotchas |
| 8 | `SKILL_COMPATIBILITY_REPORT.md` | the reference skill, requirement by requirement |
| 9 | `SKILL_IMPROVEMENTS.md` | proposed skill adaptations |
| — | `07_final/youtube_metadata.md` | title, description with the support message, upload settings |
| — | `reference/SKILL.md` | original skill, read-only, sha256-verified |

## Layout
```
00_brief/   brief.md, script.md
01_bible/   character_bible.md, style_bible.md, master_still.png
02_plan/    story_plan.md, timeline_config.json (input), timeline.json (computed), shot_list.json, prompts.md
03_audio/   vo/vo01-08.wav, words.json (alignment), loudnorm_report.json   [mix_final.wav regenerated]
assets/     stills/*.png (8 shots + thumbnail base), fonts/*.ttf (OFL)
tools/      setup_env.sh, build_audio.py, render_video.py, make_thumbnail.py, qa.py, run_all.sh
05_render/  render_log.txt                                                 [cache/ regenerated]
06_qa/      qa_results.json, audio_balance.json, contact_sheet.jpg, frames/
07_final/   final.mp4, captions.srt, thumbnail.png, youtube_metadata.md
```

## Timeline
| Time | Scene | Shot |
|---|---|---|
| 0:00–0:06.6 | 1 Loneliness | rain on window, city bokeh (push-in, animated droplets) |
| 0:06.6–0:10.9 | 1 | phone glowing on bed (drift, headlight sweep) |
| 0:10.9–0:17.8 | 2 Understanding | character by window with tea (push-in, rain) |
| 0:17.8–0:21.4 | 2 | hands holding tea (pull-back, rising steam) |
| 0:21.4–0:27.1 | 3 Transformation | warm light dissolve → she opens the window (exposure ramp, sun bloom, dust) |
| 0:27.1–0:30.7 | 3 | seedling through concrete (push-in, dust) |
| 0:30.7–0:35.7 | 4 Hope | hillside profile, faint smile (drift, golden motes) |
| 0:35.7–0:43.3 | 4 | wide back view toward horizon (pull-back) |
| 0:43.3–0:53.9 | End card | support message, verbatim (8.9 s at full opacity) |

## Delivery copies (Google Drive, private, owner-only)
Folder: https://drive.google.com/drive/folders/1FW3_YXy_JfioOhy0UW9g3Gsyc7SaOiyd containing `final.mp4` (63,440,430 bytes, same as the repo), `captions.srt` and `thumbnail.png`. Nothing was made public.
