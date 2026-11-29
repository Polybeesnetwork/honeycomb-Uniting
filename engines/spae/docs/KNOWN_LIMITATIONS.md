# SPAE v0.1: known limitations

Listed honestly so that nobody builds on assumptions this harvest did not verify.

## Verification and process
1. **All QA is single-agent self-assessment.** No independent verifier agent and no human reviewer checked the
   renders, the docs or the Malay audio. The "roles" in this mission were all performed by one agent.
2. **Real-GL operation is untested.** Everything ran with no-op EGL/GL stubs (audited: 0 calls). See
   `SKIA_GL_STUB_WORKAROUND.md`.
3. **The full Second Cup was not re-rendered through SPAE**, by design (the film is an immutable baseline). The
   claim that SPAE can reproduce it rests on:
   - 22 sampled frames from 0–54 s that are **bit-identical**;
   - word, cue and SRT outputs that are identical;
   - a loudness envelope matching at r = 0.983.

   The other 2,180 frames were not compared one by one. They are produced by the same code paths and keys.
4. **Re-expressed parts of the Second Cup are not pixel-identical:**
   - The neighbour: the baseline's bespoke half-figure is now a rigged character with an unclipped reaching arm.
   - The end card: text is a crisp screen overlay rather than part of the graded picture.
   - The soundtrack: same structure, levels and loudness, but different random streams for Foley, rain and birds.
     The sparkle arpeggio is normalised as a group. Sample correlation is 0.70.
5. Parity tests depend on the baseline `cartoon.py`/`story.py` being importable from
   `missions/STRATA-MEDIA-002/tools/`. Moving the mission folder breaks them.

## Animation
6. Profile (side) view only. There are no 3/4 or front views, no turnarounds and no squash and stretch.
7. **No phoneme lip-sync.** The mouth opens with the narration's RMS envelope (`speaker` field). That reads as
   "talking", not as articulated speech.
8. No leg walk cycle. Characters move by root translation with a vertical bob, so the feet slide. Fine for short
   moves; not for long walks.
9. Gestures are hand *targets* run through IK. There are no finger poses beyond the baseline mitten hand, and no
   elbow-direction control.
10. Scenes assume **1920×1080 world coordinates** (`compose.py`). Overlays and output size are configurable, but
    other scene resolutions need a camera scale that does not exist yet.
11. Set elements carry baseline-style hard-coded geometry (curtain heights, cabinet door spacing, door hinge side).
    They are good for this house style, but they are not a general vector-art importer. SVG import (for example the
    BIJAK FirstStep mascots) is **not implemented**.
12. Characters of different scales, or facing left, reuse the same body proportions. Only the hair, outfit and
    palette vocabulary is available. There are no props on the head, no animals and no mascots (TIGER BIJAK and
    lebah bijak would need new drawing code).

## Audio and captions
13. **Forced alignment is English-only** (PocketSphinx en-US). Malay and other languages use the pause-aware
    fallback:
    - phrase-initial words are within 20 ms;
    - mid-phrase words have a median error of 78 ms and a maximum of 344 ms (measured on English).

    QA prints a warning. See `examples/probes/EVALUATION.md`.
14. The caption-sync QA measures cue **starts** against energy onsets. Word highlight times inside a cue are not
    independently verified.
15. TTS narration quality, especially Malay pronunciation and prosody, has not been reviewed by a native speaker.
16. Procedural music is a simple felt-piano and pad model. It suits gentle underscore, not genre music.
17. Ambience rain needs a scene channel. Reverb is a fixed noise IR.

## Pipeline
18. CPU only: about 0.19–0.22 s per 1080p frame on 2 vCPU. A 5-minute lesson would take about 30 min to render.
19. No resumable rendering. A crashed render restarts from frame 0.
20. Rendered frames, words, SRT and audio are deterministic (verified by a rebuild). **MP4 bytes are not**: a
    same-machine rebuild gave a different sha256 because of x264 threading. Both encodes have equal PSNR against the
    source. Archive the delivered MP4 and its hash; do not expect a rebuild to reproduce it byte for byte.

## Carried over from STRATA-MEDIA-001 (still open, not fixed in this harvest)
21. The STRATA-001 thumbnail documentation describes a "user A/B choice" in wording that overstates what happened.
22. STRATA-001 `style_bible.md` lists some parameters that changed during the render.
23. STRATA-001 `run_all.sh` contains an untested `eval … grep` line.

The STRATA-001 folder is immutable, so these are recorded here rather than edited in place.
