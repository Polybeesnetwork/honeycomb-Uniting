# SPAE v0.1: capability matrix

The evidence column says how each claim was verified. **Tested** means an automated test or measured run exists in
this repo. **Demonstrated** means it was used in a delivered render and inspected visually. **Untested** means the
code exists but nothing has exercised it beyond the selftest smoke render. All QA is single-agent self-assessment.

| # | Capability | SPAE v0.1 implementation | Evidence | Maturity |
|---|---|---|---|---|
| 1 | **2D character rigging** | Profile rig, 2-bone IK arms with held props, head pivot, breathing, slump, legs; 4 hair styles, 3 outfits, glasses, palettes, proportions, facing L/R, scale | `test_parity.py`: 36 bit-identical character cases vs baseline · `test_units.py::test_ik_*` · BIJAK render (hijab/blazer) | **Production-proven** for the baseline style. New styles are demonstrated only |
| 2 | **Procedural facial expressions** | 8 continuous parameters, 13 presets, per-character presets, per-component tracks, procedural + slow blinks, audio-driven mouth opening | Parity (faces) · BIJAK mouth flap from narration RMS (visual) | Proven (baseline params). Mouth is amplitude-driven, **not phoneme lip-sync** |
| 3 | **Gestures and movement** | point, wave, present, raise_hand, count_beat, hold, rest; eased blending; walk bob; additive modifiers | BIJAK render: wave → word-timed points → present (visual) | Demonstrated. No walk cycle for legs (they slide) |
| 4 | **Keyframe animation** | `Track`: numbers, vectors, dicts, stepped strings/bools/None; 8 easing curves; per-key ease; scene-scoped tracks | `test_units.py` (equality with baseline `K`, step semantics) · whole-frame parity | **Production-proven** |
| 5 | **Scene composition** | 13 set elements, back/front layers, room saveLayer, actor clipping (counter, door opening, unclipped arm), camera zoom/pan, crossfades | 22 frames bit-identical to baseline, kitchen and hallway (`test_scene_parity_exact`) | **Production-proven** |
| 6 | **Animated props** | Registry with anchors; mug (steam), teapot, plant (growth/droop/bloom), apple, star, block, number_tile, beaker; pop-in overshoot; pour streams + droplets | Parity (mug, teapot, plant, streams) · BIJAK apples and star (visual) | Proven / demonstrated. `block`, `number_tile` and `beaker` were rendered only in selftest |
| 7 | **Environmental effects** | Time-of-day sky, sun, skyline, bokeh, rain inside and outside, glass drops, night tint, lamp pool, sun beams, dust, screen dim | Bit-identical across the 0–54 s range (night, rain, time-lapse, day) | **Production-proven** (window-based sets only) |
| 8 | **Timeline orchestration** | JSON timeline, schemas, word anchors `@clip:word#n:end±off`, scenes, tracks, gestures, streams, labels, Foley and music accents | `test_units.py::test_word_anchors` · both examples validate · BIJAK render driven fully by anchors | Proven |
| 9 | **Procedural music** | Chord-name progression → piano, pad and reverb; arpeggio mode; accents; octave doubling; seeded | Selftest determinism · second_cup and BIJAK mixes | Demonstrated. Not sample-identical to the baseline score (RNG streams differ) |
| 10 | **Procedural Foley** | 11 synthesised types + ambience (rain envelope from a scene channel, birds, room tone) | `test_foley_deterministic` · used in both examples | Demonstrated |
| 11 | **Narration integration** | Placement, voice-keyed ducking, levels, linear-make-up mastering; mouth envelopes | QA x-corr placement 3 ms (BIJAK) · second_cup port: −14.0 LUFS / −3.6 dBTP, identical to baseline · loudness envelope r = 0.983 vs. the film's audio | Proven |
| 12 | **Caption sync** | PocketSphinx forced alignment (en-US), first-word refinement, cue building, word-lit captions, SRT | second_cup port: words.json **identical (0 ms)** to baseline · SRT **byte-identical** · BIJAK caption sync max 20 ms | Proven for English. **Approximate for other languages** (see 12b) |
| 12b | Non-English captions (e.g. Malay) | Pause-aware fallback (phrase → speech-island DP) | `examples/probes/EVALUATION.md`: phrase-initial words ≤ 20 ms; mid-phrase median 78 ms, max 344 ms (vs PocketSphinx, English) | **Approximate**. QA warns |
| 13 | **CPU vector rendering** | skia-python 144.1 raster; antialiased paths, blur mask filters, gradients, SrcATop | All renders · 0 GL stub calls | Proven on x86_64 Debian. Real-GL hosts untested |
| 14 | **FFmpeg pipeline** | Raw RGB pipe → libx264 High 4.1, CRF 18, maxrate 7M, BT.709 tags, AAC 320k, faststart; batched pool | BIJAK QA: format, colour, frame count, decode all PASS | Proven |
| 15 | **Automated QA** | 20 to 22 checks (format, loudness, TP, clipping, placement, SRT, sync, watermark geometry and presence, overlap, motion, freezes, end card) with spec-driven thresholds | BIJAK **20/20 PASS** (self-assessment) | Proven, self-assessed. Checks only what can be measured, not story quality |
| 16 | **Reproducible environment** | `tools/setup_env.sh` (PyPI + npm only, pinned), vendored fonts, GL stubs with audit, baseline sha256 manifest | Setup re-run after a sandbox reset this session · `verify-baseline` 35/35 | Proven in this sandbox family. Other OS untested |

## Not available in v0.1
- AI-generated footage. This engine is procedural vector animation, not generative video.
- Phoneme lip-sync, squash and stretch, leg walk cycles, 3/4 or front views, multi-character dialogue staging tools.
- Resolutions other than 1920×1080 for scenes: `compose.py` assumes 1920×1080 world coordinates. Overlays scale.
- Non-English forced alignment (approximate fallback only). Malay TTS pronunciation has not been reviewed by a
  native speaker.
- Real-GL operation (expected to work, unverified).
