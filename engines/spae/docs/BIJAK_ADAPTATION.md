# Adapting SPAE for BIJAK Production (Maths and Science, kindergarten → secondary)

## 1. What BIJAK already has (inspected 2026-11-29; inputs only, nothing executed)
- **Polybeesnetwork/bijak**: a PWA for *BIJAK MATEMATIK*, Malay-language maths. Its flagship is "RAHSIA KUASAI
  SIFIR 1–12" (multiplication tables, ages 7–12).
- **Branch `arena/70663e3b…` (COL-11-BIJAK-FIRSTSTEP-001)**: `bijak_firststep/` contains:
  - `design_system.json`: palette blue `#1768AD`, orange `#D97119`, emerald `#087D63`, purple `#7051A3`, yellow
    `#F2C94C`, navy `#17324B`; DejaVu Sans;
  - `lesson_template.json`: sifir, strategi_utama, rajah dot-array, contoh_kerja, salah_faham,
    ulang_sela_hari [1, 3, 7, 14];
  - SVGs for epal, pensel, bola, buku, lebah_bijak and tiger_bijak.
- Pedagogy: FAHAM → KIRA → INGAT → KUASAI. BIJAK makes **no 30-day guarantee**, and SPAE content must not add one.

## 2. Proof of concept delivered: `examples/bijak_count_apples/`
- An 11 s 1080p30 lesson clip in the BIJAK palette.
- Presenter: "Cikgu Aina", an original demo character with a navy hijab and an emerald blazer. **She is not an
  official BIJAK mascot.**
- Green chalkboard, yellow table, 3 apples.
- Every beat is **anchored to narration words**: apples pop in on "One / Two / Three", the teacher points at each
  apple, the board writes 1 2 3, and a star plus "3 apples" appear on "apples".
- Pop, pop, pop, ding and sparkle Foley; C–F–G–C underscore; mouth movement driven by the narration; Andika captions
  with the count words highlighted.
- Result: `render/bijak_count_apples.mp4`, 10.35 MB.
  - QA **20/20** (self-assessment): −14.0 LUFS, −3.3 dBTP, caption sync max 20 ms, watermark present on every
    sampled frame.
  - Render time 62 s for 330 frames.
- Spec size: 3 JSON files of about 150 lines in total. **No engine code was written for this lesson.** The only
  engine changes made along the way were generic: the hijab chin wrap, label offsets and new props.

## 3. Why this fits BIJAK
| BIJAK need | SPAE feature |
|---|---|
| Counting and arithmetic visuals synchronised with speech | Word anchors (`@n2:three#2`), `count_beat` gesture, pop-in props, world labels |
| Re-voicing in Malay and English without re-animating | Anchors re-resolve from the new `words.json`. Only the narration files change |
| Kid-readable typography | Andika (SIL, designed for beginning readers, OFL) is vendored; captions and labels can use it |
| Consistent brand | Palette and fonts live in JSON. Character `expressions` and palettes are reusable across a series |
| Many lessons from one template | `lesson_template.json` fields map naturally to timeline sections (see §5) |
| Low cost, offline, no GPU | CPU only, about 0.2 s/frame. No paid APIs |
| Safe, licence-clean output | All procedural or OFL; synthetic TTS; no copyrighted music |

## 4. Gaps to close, in priority order
1. **Malay forced alignment.** It is approximate today (phrase starts are good, mid-phrase words ±350 ms; see
   `examples/probes/EVALUATION.md`). Workaround: anchor to post-pause words, which suits counting naturally.
   Proper fix: a multilingual CTC aligner (wav2vec2 / MMS) or MFA with a Malay lexicon. Both need downloads that are
   blocked here.
2. **SVG asset import.** BIJAK already has epal, pensel, bola, buku and mascot SVGs. A `svg` prop type that turns
   paths into skia paths (`skia.SVGDOM` or a small path parser) would let designers supply art without code.
   **Not implemented.**
3. **Maths primitives**: dot arrays (rajah dot-array for sifir), number lines, ten-frames, fraction bars, equation
   layout with step reveal, base-ten blocks. The `block` and `number_tile` props are a start.
4. **Science primitives**: beaker (exists), thermometer, plant growth (exists, from the baseline), circuits, the
   water cycle, simple graph plotting.
5. **Mascots**: TIGER BIJAK and lebah bijak as rigged characters (front view, wings or tail). This needs a second rig
   type beyond the profile human.
6. **Age-band presets**:
   - Kindergarten: slow pacing, big props, Andika at 52+ px, high contrast.
   - Primary: dot arrays and sifir.
   - Secondary: equation layout and graphs, faster cuts.
7. Spaced-review packaging (`ulang_sela_hari` [1, 3, 7, 14]): render short recap clips from the same timeline by
   time-range (`--from/--to`, not implemented).
8. Malay native-speaker review of the TTS voice. Prefer a licensed human voice-over for flagship titles (no clones).

## 5. Proposed lesson-to-timeline mapping (design; not yet automated)
| lesson_template.json | Timeline section |
|---|---|
| `sifir` (e.g. 3) | title subtitle; `overlays.labels` for the table |
| `strategi_utama` | narration clip n1 plus a teacher `present` gesture |
| `rajah dot-array` | a future `dot_array` prop with `rows`/`cols` channels popping row by row on word anchors |
| `contoh_kerja` | narration n2…nk with `number_tile` props anchored to the spoken numbers |
| `salah_faham` (common mistake) | `thinking` expression, red-cross label, then the correct label (`encouraging`) |
| `ulang_sela_hari` | recap renders (see gap 7) |

## 6. Recommendation
SPAE v0.1 can already produce **short, narration-synchronised, kindergarten and early-primary counting clips**
offline at broadcast format, and this was demonstrated. Before scaling to a BIJAK series:
1. Add SVG import and the dot-array / number-line props.
2. Get Malay alignment, or adopt a "pause before every anchored word" scripting convention.
3. Run an independent review covering pedagogy, Malay language and child-safety content.
4. Keep claims modest: no learning-outcome or 30-day promises.
