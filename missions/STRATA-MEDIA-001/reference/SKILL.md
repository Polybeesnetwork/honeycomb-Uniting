---
name: motivational-video-pipeline
description: Plan and assemble long-form emotional/motivational videos (5-10 min, YouTube 16:9) from a script. Use when the user gives a scene-by-scene script and wants a finished video with consistent character, voiceover, captions, music and QA. Plans first, locks character and style, builds audio before visuals, then assembles in Remotion.
---

# Motivational Video Pipeline

You do NOT generate raw video clips. External AI video tools (Veo, Runway, Kling, etc.) do that. Your job: plan, write prompts, build the timeline, assemble, and QA. Never skip the planning gates.

## Core rules
1. Plan before doing. Write each plan to a file and get user approval at the gates marked GATE.
2. Audio first, visuals second. The real voiceover duration drives the timeline, not the script timestamps.
3. Lock character and style once, reuse everywhere. Never improvise them per clip.
4. Every sentence of the voiceover must have a visual reason. No filler footage.
5. Safety and honesty rules (bottom section) are non-negotiable.

## Folder structure
```
project/
  00_brief/        brief.md, script.md
  01_bible/        character_bible.md, style_bible.md, master_still.png
  02_plan/         story_plan.md, shot_list.json, prompts.md
  03_audio/        vo/, music/, whisper_words.json
  04_clips/        scene01_shot01.mp4 ...
  05_remotion/     Remotion project
  06_qa/           frames/, qa_report.md
  07_final/        final.mp4, thumbnail.png, captions.srt
```

## Phase 1: Brief (ask only what is missing)
Confirm: format (default 16:9, 1920x1080, 30fps), target length, platform, voice tone, language, which clip tool will be used, and whether a reference video exists.
If a reference video is given: analyze pacing (avg shot length), cut types, caption style, color grade, and music mood. Write findings into style_bible.md.

## Phase 2: Story analysis and upgrade (GATE 1)
Write `story_plan.md` containing:
- **One-sentence promise**: what the viewer gets by the end.
- **Emotional arc**: list the target feeling per scene (e.g. seen -> understood -> hopeful -> empowered -> calm). Each scene must shift the feeling forward.
- **Hook audit** (first 30 seconds): the hook must (a) address the exact viewer state, (b) make a promise, (c) give a reason to stay. Open on the most emotionally direct line, not a preamble. Propose 2 alternative hook lines. Keep the original unless clearly weaker.
- **Retention beats**: place a small "open loop" or pattern break roughly every 60-90 seconds (a question, a "here's the part most people miss", a visual change). List where.
- **Script edits**: suggest tightening only. Short sentences. One idea per line. Remove clichés unless they carry a twist. Do not change meaning or add unverified claims. Show edits as a diff, never silently rewrite.
- **Pacing map**: slow and spacious on emotional lines, faster on the practical steps.
Wait for user approval.

## Phase 3: Bibles (GATE 2)
### character_bible.md
Fixed description string, used verbatim in every prompt, for example:
`young person, mid-20s, short dark hair, soft beige cardigan, gentle tired eyes`
Also record: face shape, skin tone, one signature item, what they never wear. Ask the user for gender/ethnicity if not specified, then lock it.
Generate 3-4 candidate stills (front, 3/4, side, full body). User picks one -> `master_still.png`. This is the identity anchor.

### style_bible.md
Fixed style suffix appended to every prompt, for example:
`cinematic, warm muted color grade, shallow depth of field, soft natural light, slow motion, 35mm film look, no text, no logos`
Also record: palette (hex), caption font and size, text animation easing, music mood, transition rules (default: slow cross-dissolve, no flashy effects), end card design, and the watermark spec ("faiz agentic", bottom-right, small, semi-transparent).

### Consistency control (mandatory)
- Every character shot uses image-to-video or reference-image mode with `master_still.png`. Text-only prompts for character shots are not allowed.
- Every character prompt begins with the exact character string and ends with the exact style string.
- Keep wardrobe, hair and lighting direction constant across a scene.
- Prefer shots that reduce face risk: over-the-shoulder, back view, hands, silhouette, profile, face partially in shadow. Use clear front-face close-ups sparingly (max 1 per scene).
- After clips come back, run a consistency check: compare faces across clips by viewing extracted frames. Flag any clip where hair, outfit or face drifts. Mark as REGENERATE with a revised prompt.
- Non-character shots (rain window, plant, tea, journal) need only the style string plus a consistent palette.

## Phase 4: Audio first
1. Generate voiceover per scene (warm, slightly low voice, slightly slower speed). Insert explicit pauses after emotional lines (e.g. "You're not alone.", "You're going to be okay.") of 0.6-1.2s.
2. Run Whisper for word-level timestamps -> `whisper_words.json`.
3. Compute real scene durations from audio. Update the plan. Report the final runtime.
4. Music: soft piano/ambient, properly licensed or AI-generated with clear rights. Duck 10-14 dB under voice with smooth attack/release. Gentle swell in the closing scene.
5. Loudness: voice+music mix at -14 LUFS integrated, true peak below -1 dBTP (ffmpeg loudnorm, two-pass).

## Phase 5: Shot expansion (GATE 3)
Long narration needs many shots. Do the math: runtime / avg shot length (4-7s) = shot count. Expect roughly 60-90 shots for 7:30.
For each scene produce shots in `shot_list.json`:
```
{ "scene": 3, "shot": 4, "start": "01:52.4", "end": "01:58.0",
  "vo_line": "...", "type": "insert|wide|close|OTS|silhouette|motion_graphic",
  "has_character": true, "prompt": "...", "mode": "image-to-video",
  "camera": "slow push-in", "reason": "illustrates pendulum between sad and rebuilding" }
```
Rules:
- Vary shot type: never use the same framing twice in a row.
- Each shot maps to a specific line or phrase of voiceover.
- Do not loop or slow-stretch the same clip more than once in the whole video. Generate new variations instead.
- Cut on pauses and sentence ends. Hold longer on the emotional lines.
- Motion graphics (pendulum/two shores, step numbers 1-5, labels) are built in Remotion, not by the AI video tool.
Write `prompts.md` with copy-paste prompts per shot, grouped by scene, and mark the character shots. Wait for approval, then the user generates clips into `04_clips/` (or you do, if a tool is connected).

## Phase 6: Assembly in Remotion
- Project: 1920x1080, 30fps. Timeline built from `shot_list.json` plus actual audio durations.
- Clips: slow zoom or drift of 3-6% over the shot for life, color-matched with one shared LUT/grade. Cross-dissolve 12-20 frames. Fade from black at start, fade to black at end.
- Captions: word-by-word from Whisper, max 2 lines, about 36 characters per line, bottom safe zone (at least 8% margin), white text with soft shadow or semi-transparent backing for contrast, highlight key emotional words in one accent color.
- Overlays: motion graphics, step numbers for the five steps, soft lower-third text where needed.
- Film grain overlay at low opacity (3-5%) to unify AI clips.
- Watermark (mandatory on every video): small text "faiz agentic" in the bottom-right corner, built as a persistent Remotion overlay for the full duration. Style: white at about 55-60% opacity, subtle soft shadow, font size about 2% of frame height (small, not distracting), margin about 3% from the right and bottom edges. Keep it clear of the caption zone (captions are centered at the bottom, so the watermark must never overlap them). Fade in with the first frame and fade out with the last. Keep it visible during the end card too. Do not animate or enlarge it.
- End card: displays the support message for at least 8 seconds, readable, never cropped or shortened.
- Export: H.264, high bitrate, AAC 320k. Also export `captions.srt`.

## Phase 7: QA loop (must pass before delivery)
1. Render a draft. Extract frames with ffmpeg at: first frame, 3s, mid-point of each scene, each caption change sample, and the last 10s.
2. Check and record in `qa_report.md`:
   - Hook lands in under 5s with voice starting by 1.5s
   - Text cut off, overlaps, or low contrast
   - Caption sync within 100 ms of voice
   - Character drift between clips (list shot IDs)
   - Repeated clips or dead air with no visual change over 8s
   - Audio: ducking works, no clipping, -14 LUFS, no music over key lines
   - Color grade consistency across scenes
   - End card duration and legibility
   - Watermark "faiz agentic" present on every sampled frame, correct spelling, bottom-right, small, legible, not overlapping captions or the end card text
   - Total runtime vs plan
3. Fix every FAIL and re-render. Maximum 3 loops, then report remaining issues honestly.
4. Deliver: final.mp4, captions.srt, a thumbnail suggestion (3 options), title and description draft, and the qa_report summary in 5 lines or fewer.

## Safety and honesty rules
- Always keep the support/helpline end card (on screen and in the description). Do not remove or shorten it.
- Do not present psychology claims as stronger than they are. Use "research suggests" or "many people find". Quote only what can be verified. Viktor Frankl's idea must stay a paraphrase unless an exact quote is verified from a source.
- No promises of cure or guaranteed outcomes. No medical advice beyond general self-care.
- Do not use real people's faces, voices or copyrighted music. Use licensed or original assets only.
- Remind the user to enable the AI/synthetic content disclosure when uploading to YouTube.
- Never start generating or rendering heavy jobs before the relevant GATE is approved.

## Definition of done
Video matches the approved plan, character is visually consistent, hook is strong, pacing follows the emotional arc, audio is clean at -14 LUFS, captions are accurate and readable, end card is intact, the "faiz agentic" watermark is on the whole video, and the QA report shows no open FAIL items.
