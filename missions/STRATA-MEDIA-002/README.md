# STRATA-MEDIA-002 — "The Second Cup" (BEYOND GRIEF series)

A 73.4 s **2D cartoon** about heartbreak: a young woman keeps making two cups of tea after the person she
made them for is gone. One morning she pours the second cup into her wilting plant, watches it grow, and then
carries a cup of tea across the hall to her elderly neighbour. A safety end card closes the film.

> The Colonel asked for a cartoon with **animated characters, not still pictures with zooms or camera pans**.
> Every frame of this film is drawn from vector shapes by code: a rigged character whose arms, head, eyes,
> brows, mouth and posture move; animated props; and changing light, weather and time of day.
> There is **no AI-generated video or imagery** in the film.

| Deliverable | Path |
|---|---|
| Final video (1920×1080, 30 fps, H.264 High + AAC 48 kHz, BT.709, faststart) | `07_final/final.mp4` |
| Captions (word-aligned) | `07_final/captions.srt` |
| Thumbnail (drawn by the same rig) | `07_final/thumbnail.png` |
| QA report (self-assessment) + raw results | `QA_REPORT.md`, `06_qa/qa_results.json`, `06_qa/contact_sheet.jpg` |
| Source | `tools/` (see below) |

## Story & beats

| Beat | Time (s) | What the audience sees | Narration |
|---|---|---|---|
| Habit | 0–14.5 | Rainy night, lamp on. She pours tea into **two** mugs: terracotta (hers) and blue (the second cup). Steam rises from both. She stops and her face falls. | — |
| Weight | 14.5–28.0 | She cradles her mug under her chin while the blue mug steams unused beside her. Then a time-lapse: nights and days flash by in the window, her pose changes with each one, the rain thins, and the plant wilts. | "Some habits outlive the love that made them." |
| Turn | 28.0–33.8 | The rain stops on a clear morning. She lifts her head, blinks slowly, notices the plant, and birdsong starts. | — |
| Small act | 33.8–41.5 | She walks over to the plant, picks up the cold blue mug and pours it into the soil. | "Maybe what we kept for them, can help something new to grow." |
| Change | 41.5–52.0 | The plant straightens, grows two new stems and blooms. Sunbeams and dust motes fill the room, and she smiles with her eyes. | — |
| Reaching out | 52.0–62.4 | Cut to the hallway. She rings the bell holding two mugs. The neighbour's door swings open with warm light, an older woman appears, and the blue mug is handed over. Both smile. | "Be patient with yourself. One small step at a time." |
| End card | 62.4–73.4 | The bloomed plant between the two mugs, with the support message (full opacity for 9.1 s). | on-screen only |

End card (verbatim): *If you feel hopeless or think about harming yourself, please reach out to a trusted person or a local crisis helpline. You deserve support.*

## How it was actually made (honest method statement)

| Element | Method | AI? |
|---|---|---|
| Picture | **Procedural 2D vector animation**: `tools/cartoon.py` (skia-python, CPU raster) draws every frame from shapes. Motion comes from eased keyframe channels in `tools/story.py`. | No |
| Character | A code rig in profile with: 2-bone IK arms reaching keyframed hand targets and holding props; head pivot (tilt and nod); breathing; deterministic blinks plus scripted slow blinks; brows (sad to lifted); mouth (frown to smile); eye-smile; slumped posture; hair sway; walk bob; full body in the hallway. | No |
| Props & world | Teapot pours with a liquid stream; the mugs' steam fades as the tea goes cold; the plant has growth, droop and bloom channels; rain on the glass and outside; a 2.6-day time-lapse sky with sun, city lights and bokeh; lamp light; sunbeams; dust; the door swings open with light spill; the neighbour has a blink and smile. | No |
| Camera | Gentle push-ins on the emotional beats (≤1.24×) and one cross-dissolve between sets. The camera moves *through a drawn scene*; it never pans or zooms over a picture. | No |
| Narration | 3 lines of TTS (platform `generate_speech`, `voice-00`, the same voice as STRATA-001). No real-person voice clone. | **Yes (synthetic voice)** |
| Music | Original procedural score (`tools/build_audio.py`): felt-piano model plus pad, going from B minor to D major. Chords change on the story beats, with an ostinato during the time-lapse, a single note when she lifts her head, and a resolution note on the hand-over. | No |
| Foley | All synthesised: teapot pours (with rising cavity resonance), ceramic clinks, footsteps, watering, two-tone doorbell, latch and creak, rain driven by the picture's rain channel, birds after the rain stops, bloom shimmer. | No |
| Captions | PocketSphinx forced alignment (offline). The first-word onset is refined with a leading-silence detector because the aligner pinned two first words to 0.00 s; the original aligner times are kept in `words.json` as `start_aligner`. Burned-in captions light up word by word, with key words in amber. | — |
| Watermark | "faiz agentic", white at 58% opacity, 23 px (2.1% of height), 3% right margin, on every frame. | — |

Cost: **$0**, with no paid APIs. Compute: about 0.45 s per frame per worker. The full rebuild takes about 10 minutes on 2 CPUs.

## Reproduce

```bash
bash missions/STRATA-MEDIA-002/tools/run_all.sh
```
`setup_env.sh` installs the STRATA-001 toolchain (static ffmpeg, DSP and alignment libraries, OFL fonts) and `skia-python`. It also builds no-op `libEGL`/`libGL` stubs, because the skia wheel links them even for CPU rendering and the sandbox has no system GL.

| File | Role |
|---|---|
| `tools/story.py` | Timeline: every animated quantity as a function of *t*, plus narration placement, cues and beats |
| `tools/cartoon.py` | Renderer: rig, props, sets, lighting, captions, watermark, end card → ffmpeg |
| `tools/build_audio.py` | Alignment → `words.json`, `cues.json`, `captions.srt`; score + foley + mix; −14 LUFS master |
| `tools/make_thumbnail.py` | 1280×720 thumbnail drawn from the hallway scene |
| `tools/qa.py` | Measures the rendered MP4 (see `QA_REPORT.md`) |

## Limitations (honest)
- This is limited animation in a flat "explainer" style. It is not hand-drawn feature animation: no squash and stretch, no lip-sync (she is not speaking on screen), and only a simple walk cycle with a body bob and no leg animation in the kitchen, where the counter hides her legs.
- The neighbour is a simplified half-figure. The hand-over is choreographed rather than physically simulated.
- The narration is synthetic TTS, and there has been no human listening test of the mix.
- QA is a self-assessment by the same agent. No independent verifier was available.
- The caption-sync check uses an energy-onset detector closely related to the one used to refine the first-word onsets (with different parameters), so it is not fully independent for those cues.
- The film contains no therapeutic claims. The narration only encourages patience and small steps, and the end card points to people and helplines.
