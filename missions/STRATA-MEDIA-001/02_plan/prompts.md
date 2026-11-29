# Image prompts (as actually submitted)

Tool: Arena `generate_image` (hosted image models; free within session). Output ≈ 1376×768.
★ = character shot → reference-image mode with `01_bible/master_still.png`.

CHAR = `young woman in her mid-20s, East Asian features, short dark hair, soft beige knit cardigan over a plain cream t-shirt, gentle tired eyes`
STYLE = `Cinematic film still, wide 16:9 frame, warm muted colour grade, shallow depth of field, soft natural light, realistic textures, 35mm film aesthetic with subtle grain, no text, no logos, no watermark.`

## Master still (GATE 2, user picked option 2 of 2)
Wide 16:9 cinematic film still, character reference portrait. A CHAR. Medium close-up, three-quarter view, seated near a window in a quiet apartment, calm neutral expression, soft diffused window light from the left. + STYLE

## Scene 1 — Loneliness
- **s1a** Close view of a rain-streaked apartment window at night, many water droplets and rivulets on the glass, blurred city lights beyond in deep blue and soft amber bokeh, dark quiet interior, lonely late-night mood. + STYLE (cool night tones, no people)
- **s1b** A smartphone resting face-up on rumpled pale bedsheets in a dark bedroom at night, its screen glowing softly with a plain blank light (no readable text, no icons), faint blue shadows of raindrops from a nearby window falling across the sheets, low angle close shot. + STYLE (no people)

## Scene 2 — Understanding
- **s2a ★** Same woman as the reference image, identical face, hair and outfit: CHAR. She sits quietly on a cushioned window seat at dusk, holding a warm ceramic cup of tea with both hands, three-quarter profile looking out through a rain-speckled window at the blurred blue city, a small warm lamp gently lighting her face. Medium shot. + STYLE
- **s2b ★** Close-up insert shot of the same woman's hands from the reference image, wearing the same soft beige knit cardigan sleeves, holding a warm grey ceramic cup of tea against her lap, gentle wisps of steam rising, rain-blurred dusk window light. Face not visible. + STYLE

## Scene 3 — Transformation
- **s3a ★** Same woman …: CHAR. She stands at a tall window pushing it open with both hands, early morning golden sunlight pouring into the room, sheer curtains lifting in the breeze, three-quarter back view with her face partly lit by the sun. Medium-wide shot. + STYLE (+ visible light rays and floating dust)
- **s3b** A small fresh green seedling with two young leaves growing up through a crack in weathered grey concrete, tiny dew drops, soft early morning sunlight from behind, low macro angle. + STYLE (no people)

## Scene 4 — Hope
- **s4a ★** Same woman …: CHAR. She stands on a grassy hillside during golden hour, side profile, looking toward the distant horizon with a faint gentle smile, warm low sunlight rim-lighting her hair and cardigan, a soft breeze. Medium close shot. + STYLE
- **s4b ★** Wide shot from behind of the same woman from the reference image, same beige cardigan and dark hair, standing alone on the crest of a grassy hill at golden hour, vast hazy horizon of rolling hills and warm glowing sunset sky, small figure in the lower third, lots of open sky. + STYLE

## Thumbnail base ★ (user picked from 2 options)
Same woman …: CHAR. Emotional cinematic close-up by a rain-covered window at night, right third of frame, warm amber lamp light on face, quiet tender hopeful expression, blurred blue city bokeh on the left two-thirds as negative space for a title. + STYLE

## If a generative video tool becomes available (image-to-video prompts, ready to paste)
Use each still above as the first frame; append: `slow cinematic camera move, subtle natural motion only, no morphing, keep face and outfit identical to the input image, 5 seconds`.
- s1a: "raindrops slowly sliding down the glass, city lights shimmering, very slow push-in"
- s1b: "phone screen glow gently pulsing, headlight sweep across the sheets, slow lateral dolly"
- s2a: "she blinks slowly and lifts the cup slightly, steam rising, rain on window, slow push-in"
- s2b: "steam curling from the cup, thumbs shifting on the ceramic, slow pull-back"
- s3a: "she pushes the window fully open, curtains billow, sunlight blooms into the room"
- s3b: "leaves tremble in a light breeze, dew glints, slow macro push-in"
- s4a: "hair moves in the wind, a faint smile forms, slow orbit left"
- s4b: "grass sways, clouds drift, slow crane-up revealing the horizon"
