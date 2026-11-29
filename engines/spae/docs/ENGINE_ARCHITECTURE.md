# SPAE v0.1: engine architecture

SPAE is the **STRATA Procedural Animation Engine**. It is a story-independent 2D animation and soundtrack engine,
harvested from STRATA-MEDIA-002 "The Second Cup". A production is described entirely by **data**: one TIMELINE
JSON file that references CHARACTER and SCENE JSON files. Creating a new film should need no engine code.

```
                      timeline.json ──┬── characters/*.json   (CHARACTER_SCHEMA)
                                      └── scenes/*.json       (SCENE_SCHEMA)
                                              │  jsonschema validation (Draft-07)
                                              ▼
 narration WAVs ──► audio.align ──► words.json ──► timeline.model.Production
   (TTS / VO)     (PocketSphinx or               │  time anchors "@n2:three#2+0.1" resolved to seconds
                   pause-aware fallback)          │  tracks · gestures · streams · blinks · mouth envelopes
                                                  ▼
                 ┌──────────── per frame t ── Production.state(t, scene) ────────────┐
                 │   channels · camera · actors (root, face, hands, props) · props    │
                 ▼                                                                    │
  scene.compose.Scene.draw ── env.effects (sky, glass, rain, light, dust)             │
        │                  ── scene.sets   (wall, window, door, board, table, …)      │
        │                  ── rig.character (IK arms, head, face, hair, outfit)       │
        │                  ── props.library (mug, teapot, plant, apple, star, …)      │
        ▼                                                                             │
  pipeline.render.Renderer ── crossfades · vignette · grain · fades (numpy)            │
        │                  ── text.overlay  (title, word-lit captions, watermark,     │
        │                                    end card, world labels)                 │
        ▼                                                                             │
   raw RGB24 ──► ffmpeg libx264 High / yuv420p / BT.709 + AAC 48 kHz ──► MP4          │
                                                                                      │
  audio.mix ── audio.music (procedural piano + pad + reverb)                           │
            ── audio.foley (11 synthesised Foley types) + ambience (rain, birds, room) │
            ── voice-keyed ducking ──► audio.dsp.master (limiter + linear make-up) ──► mix_final.wav
                                                                                      │
  qa.checks ── format · loudness · true peak · clipping · narration x-corr ·           │
               SRT · caption sync · watermark geometry/presence · motion · freezes ◄──┘
```

## Packages (`engines/spae/spae/`)
| Package | Module | Responsibility | Harvested from (baseline, read-only) |
|---|---|---|---|
| `gfx` | `backend.py` | Loads skia (CPU raster). Chooses real GL or audited stubs; exposes `BACKEND_INFO` and `stub_hits()` | cartoon.py preamble + setup_env.sh |
| | `paint.py` | Colour helpers, `paint()`, gradients, path, oval and rrect primitives | cartoon.py |
| `anim` | `keyframes.py` | `Track` (eased keyframes over numbers, vectors, dicts and stepped types), 8 easing curves, `walk_bob`/`wobble` modifiers, `pulse`, `blink_track` | story.py (`K`, `ease`, `blink_track`) |
| `rig` | `character.py` | 2D profile rig: root → shoulders (breath, slump) → neck → head pivot (tilt); 2-bone IK arms with held props; legs; palettes; 4 hair styles; 3 outfits; glasses; facing; scale; world-space hand tracking | cartoon.py `draw_character/arm/head` |
| | `expressions.py` | Face parameter model + 13 presets (8 tuned on STRATA-002, 5 for education) + blending | story.py `k_face` values |
| | `gestures.py` | Procedural hand targets: rest, point, wave, present, raise_hand, count_beat, hold; eased weights | new |
| `props` | `library.py` | `@prop` registry with named anchors (`spout_tip`, `rim_right`, …). mug, teapot, plant (growth/droop/bloom); education props apple, star, block, number_tile, beaker with pop-in overshoot | cartoon.py `draw_mug/teapot/plant/steam/stream` |
| `env` | `effects.py` | Time-of-day sky, sun, seeded skyline and bokeh, rain inside and outside, glass drops, SrcATop lighting (night tint, lamp pool, daylight, sun beams), dust | cartoon.py `sky/glass/kitchen_room` lighting |
| `scene` | `sets.py` | `@element` registry: wall (window holes), window (frame, curtain, rod), shelf, lamp, counter, counter_front, hallway, picture, sconce, door (bound to a channel), board, table, floor | cartoon.py `kitchen_room/draw_hallway` |
| | `compose.py` | Draw order, camera, room layer, actor clipping (`below_y`, door opening, unclipped arm), pour streams with droplets, lighting, labels, screen dim | cartoon.py `draw_kitchen/draw_hallway` |
| `timeline` | `model.py` | Loads and validates specs, resolves word anchors, builds tracks (scene-scoped, per-component face and camera), gestures, streams, mouth envelopes; evaluates `state(t, scene)` | story.py (generalised) |
| `text` | `overlay.py` | Fonts (vendored OFL TTFs), word-lit captions with accent key words, tracked watermark, title, wrapped end card, world-space labels | cartoon.py overlays |
| `audio` | `dsp.py` | ffmpeg decode, WAV write, filters, envelope follower, EBU R128 measurement, mastering | STRATA-001/002 build_audio.py |
| | `music.py` | Chord-progression score → felt-piano model, detuned pad, noise-IR stereo reverb, accents | build_audio.py `score` |
| | `foley.py` | clink, thud, pour, bell, creak, chirps + pop, ding, whoosh, sparkle, tick; event renderer with repeat; ambience | build_audio.py `foley/ambience` |
| | `align.py` | PocketSphinx forced alignment with first-word onset refinement; pause-aware multilingual fallback; cue building; SRT writing | build_audio.py `build_words_and_cues` |
| | `mix.py` | Places narration; ducking; level balance; master; report | build_audio.py `main` |
| `pipeline` | `render.py` | `Renderer` (per process), crossfades, post-processing, overlay compositing, batched `Pool.map` (B=24) → ffmpeg pipe, stills | cartoon.py `scene_rgb/render_frame/main` |
| `qa` | `checks.py` | 20+ automated checks with thresholds from `timeline.qa`; contact sheet | STRATA-002 qa.py (generalised) |
| — | `__main__.py` | CLI: `validate`, `audio`, `stills`, `render`, `qa`, `build`, `selftest [--stub-audit]`, `verify-baseline` | new |

## Key design decisions
1. **Everything is a function of t.** There is no simulation state, so any frame renders independently. That makes
   multiprocessing trivial, reruns deterministic, and `stills` cheap. Randomness is seeded and cached (scenery,
   grain, Foley).
2. **Narration drives timing.** Tracks, gestures, labels, Foley and music accents can be anchored to *words*.
   Re-voicing a lesson re-times its animation automatically. This is what BIJAK needs.
3. **Registries instead of ifs.** Props (`@prop`), set elements (`@element`), gestures (`GESTURES`), expressions
   (`PRESETS` plus per-character `expressions`) and easing curves (`EASES`) are dictionaries. Adding a new apple-like
   prop is one decorated function plus a schema enum entry.
4. **Baseline parity is a test, not a claim.** `tests/test_parity.py` imports the untouched baseline `cartoon.py` and
   asserts bit-identical pixels for the character (36 cases), props, and 22 whole frames of the ported film.
5. **Prefer honest failure.** Unknown prop, element, gesture or Foley types raise errors. Word anchors without
   alignment raise errors (`strict_anchors`). QA prints warnings when captions were timed approximately.

## Performance (measured on this sandbox: 2 vCPU, 3.9 GB RAM, no GPU)
- BIJAK smoke test: 330 frames 1080p30 in 61.9 s with 2 workers (**0.19 s/frame**), plus about 4 s of audio work and
  about 8 s of QA.
- STRATA-002 (baseline code): 2,202 frames in 479 s (0.22 s/frame).
- Memory: each worker holds about 6 grain buffers plus a few 1080p surfaces (roughly 250 MB). B=24 batching keeps
  the pipe bounded. `imap` with no batching ran out of memory in STRATA-001.
