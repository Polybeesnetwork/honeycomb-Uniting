# HARVEST: STRATA-MEDIA-002 "The Second Cup" → SPAE v0.1

**Harvest ID:** `SPAE-HARVEST-001` · **Source:** `STRATA-MEDIA-002-C2-SECONDCUP` (legacy path
`missions/STRATA-MEDIA-002/`) · **Date:** 2026-11-29
**Performed by:** a single agent playing every role (architect, engineer, QA, documentation). No other agents were
spawned. All QA is self-assessment.
**Motto:** *Many Agents. One Vision. Verified Results.* In this harvest, "verified" means an automated test or
measurement exists in the repo. Anything else is labelled as unverified.

## 1. Goal
Turn the one-off cartoon renderer (`cartoon.py`, `story.py`, `build_audio.py`, `qa.py`) into a reusable,
story-independent engine with data formats. That way the next production, BIJAK first, needs specs, not engine
code. The original film and source must remain an untouched reference baseline.

## 2. Baseline preservation (immutable)
- Nothing under `missions/STRATA-MEDIA-002/` was modified. `git diff 128535f -- missions/` is empty.
- `docs/BASELINE_STRATA-MEDIA-002.sha256` records sha256 values for all 35 tracked baseline files.
  `python -m spae verify-baseline …` gives **35/35 match**.
- The film was **not re-rendered**. Its public download was verified byte-for-byte
  (`DOWNLOAD_VERIFICATION.md`).
- Engine code was produced by *copying and generalising*. The baseline modules are imported read-only by the parity
  tests and never patched.

## 3. What was harvested
| Capability | Baseline source | SPAE module |
|---|---|---|
| 2D rig (IK arms, head, face, legs) | `cartoon.py` draw_character / draw_arm / draw_head | `rig/character.py` (+ hair styles, outfits, palettes, facing, scale, unclipped arm) |
| Facial expressions | `story.py` k_face values | `rig/expressions.py` (13 presets) |
| Gestures | hand-written keyframes | `rig/gestures.py` (7 procedural gestures). New |
| Keyframes and easing | `story.py` K / ease / pulse / blink_track | `anim/keyframes.py` (`Track`, 8 eases, modifiers) |
| Scene composition | draw_kitchen / kitchen_room / draw_hallway | `scene/sets.py` (13 elements) + `scene/compose.py` |
| Animated props | draw_mug / teapot / plant / steam / stream | `props/library.py` (+ apple, star, block, number_tile, beaker) |
| Environment | sky / glass / lighting / dust | `env/effects.py` |
| Timeline orchestration | `story.py` functions | `timeline/model.py` + `schemas/TIMELINE_SCHEMA.json` |
| Procedural music | build_audio.py score | `audio/music.py` (chord-name progressions) |
| Procedural Foley | build_audio.py foley / ambience | `audio/foley.py` (+ pop, ding, whoosh, sparkle, tick) |
| Narration and caption sync | build_words_and_cues, master | `audio/align.py`, `audio/mix.py`, `audio/dsp.py` |
| CPU vector rendering | skia raster + GL stubs | `gfx/backend.py` (system GL first, audited stubs second) |
| FFmpeg pipeline | render_frame / main | `pipeline/render.py` |
| Automated QA | `qa.py` (28 checks, story-specific) | `qa/checks.py` (spec-driven thresholds) |
| Reproducible environment | setup_env.sh (001 + 002) | `tools/setup_env.sh`, `tools/build_gl_stubs.sh` |

## 4. Reusable formats (new)
- `schemas/CHARACTER_SCHEMA.json`: identity, hair, outfit, accessories, palette (14 colour roles), proportions,
  motion, facing, custom expressions.
- `schemas/SCENE_SCHEMA.json`: elements (registry types, layers, channel bindings), actors (root, face, legs,
  clipping), props, channels, camera, lighting.
- `schemas/TIMELINE_SCHEMA.json`: output, narration (language, speaker), characters, scenes (sets and end cards),
  tracks (target grammar, per-key ease, scene scope, modifiers), gestures, streams, slow blinks, captions,
  overlays, post, audio (music, Foley, ambience, levels, master), QA thresholds.
- Time anywhere can be seconds or a **narration word anchor**: `@clip:word#n:end±offset` or `@clip.start|end`.
- Both examples validate. `test_schema_rejects_bad_specs` proves the schemas reject invalid documents.

## 5. Verification results (all measured this session)
| Test | Result |
|---|---|
| `pytest tests/`: total | **74 passed** |
| Character rig vs baseline (4 faces × 3 poses × 3 times, with props, legs and warm light) | **36/36 bit-identical** |
| Props (mug + steam, teapot, plant growth/droop/bloom) | bit-identical. Found and fixed one porting bug: per-stem droop in the leaf angle |
| Whole frames, Second Cup via JSON specs vs baseline `scene_rgb` (night, rain, time-lapse, pour, plant, walk, day, crossfade, hallway) | **22/22 bit-identical** (frames 15…1620) |
| Re-expressed segment (neighbour, 55–60 s) | differs by design; bounded test (< 6 % of pixels) |
| Audio port, Second Cup: alignment | words.json identical to baseline (max 0 ms) |
| Audio port, Second Cup: captions | cues identical; SRT **byte-identical** |
| Audio port, Second Cup: master | −14.0 LUFS / −3.6 dBTP, same as baseline |
| Audio port, Second Cup: waveform | not sample-identical (r = 0.70); loudness envelope r = 0.983, median 0.22 dB |
| `selftest --stub-audit` | PASS, 0 GL stub calls |
| BIJAK demo, end to end | QA **20/20** (self-assessment); 330 frames in 61.9 s; 0 stub calls in all workers |
| Malay probe | English aligner fails (unknown word); pause-aware fallback puts counting words on voice onsets; English cross-check: mid-phrase median 78 ms, max 344 ms |
| Public download of both films | HTTP 200, sizes and sha256 match exactly |

## 6. Mission ID collision
Resolved by canonical IDs: `STRATA-MEDIA-002-C2-SECONDCUP`, with the legacy path kept. A collision search across
branches and the org found no other STRATA-MEDIA-002. See `MISSION_ID_REGISTRY.md`.

## 7. Deliverables index
`docs/` contains:
- HARVEST.md (this file)
- ENGINE_ARCHITECTURE.md
- CAPABILITY_MATRIX.md
- LICENSE_REGISTER.md
- REPRODUCTION_GUIDE.md
- KNOWN_LIMITATIONS.md
- SKIA_GL_STUB_WORKAROUND.md
- MISSION_ID_REGISTRY.md
- BIJAK_ADAPTATION.md
- DOWNLOAD_VERIFICATION.md
- BASELINE_STRATA-MEDIA-002.sha256

`schemas/` contains the three schemas.

`examples/` contains:
- `second_cup/` (port script + specs)
- `bijak_count_apples/` (specs, VO, `render/` with MP4, SRT and QA)
- `probes/` (Malay probe + evaluation)

`tests/` holds the parity and unit tests.

## 8. Honest summary
SPAE v0.1 is a working, tested engine for **profile-view 2D vector cartoons with synchronised narration**. It is
proven bit-exact against the baseline wherever that was measured. It was demonstrated on a new BIJAK-style lesson
without any lesson-specific engine code.

Not done or not proven:
- real-GL hosts;
- full-film re-render parity;
- non-English alignment accuracy;
- lip-sync, walk cycles, SVG import and mascot rigs;
- any independent (non-self) review.
