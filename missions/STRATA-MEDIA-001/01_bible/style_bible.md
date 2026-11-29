# Style bible (locked)

**Fixed style suffix (verbatim in every prompt):**
`Cinematic film still, wide 16:9 frame, warm muted colour grade, shallow depth of field, soft natural light, realistic textures, 35mm film aesthetic with subtle grain, no text, no logos, no watermark.`
(Night shots add "with cool night tones"; non-character shots add "no people".)

## Palette
| Role | Hex |
|---|---|
| Night blue (scene 1) | `#1B2A3F` |
| Lamp amber | `#E9A65A` |
| Morning cream | `#F3E6CF` |
| Golden hour | `#E8A75C` |
| Accent (key words, end-card emphasis) | `#F3C783` |
| Text white | `#FAF6EE` |

## Grade (code: `GRADES` in `tools/render_video.py`)
Shared film curve (gentle S + 22 % highlight shoulder), lifted blacks, per-scene temperature arc: night (cool, sat 0.82, exp 0.92) → dusk → morning (warm) → golden (warmest). Vignette 32 %, animated luminance grain 3 % (mid-tone weighted).

## Typography
- Captions: **Inter Medium 46 px**, white; spoken words 100 %, upcoming words 65 %; key words turn amber `#F3C783` when spoken. Tight shadow + wide soft glow. Max width 1180 px, balanced ≤ 2 lines, text block bottom at y = 988 (8.5 % margin). Fade 120 ms.
- End card: **Cormorant Garamond SemiBold 60 px** body, **Medium Italic 64 px** amber for "You deserve support.", thin amber divider.
- Watermark: **Inter Regular 23 px** (≈ 2.1 % of frame height), +1.6 px tracking, white at **58 %**, soft shadow, 3 % margins right/bottom. Present from frame 0 to the last frame, not animated.
- Fonts: OFL-licensed (Fontsource npm packages), converted WOFF2 → TTF.

## Motion & transitions
- Virtual camera: 2–8 % push-in / pull-back + ≤ 2 % lateral drift per shot, eased (65 % linear + 35 % cosine).
- Cross-dissolve 0.6 s (18 frames), cosine curve. One special "warm light dissolve" (s2b → s3a) marking the transformation.
- Fade from black 0.8 s, fade to black 0.9 s (picture only; watermark persists).

## Music mood
Original procedural score: A-minor → C-major progression, felt-piano + detuned pad + 2.8 s synthetic reverb. Rain ambience in scenes 1–2, silence for the window opening, soft wind on the hill. Ducked 12 dB under voice.
