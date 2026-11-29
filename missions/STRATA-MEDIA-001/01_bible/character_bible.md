# Character bible (GATE 2 — locked)

**Fixed character string (verbatim in every character prompt):**
`young woman in her mid-20s, East Asian features, short dark hair, soft beige knit cardigan over a plain cream t-shirt, gentle tired eyes`

| Attribute | Locked value |
|---|---|
| Gender / ethnicity | Not specified in brief → locked as a young East Asian woman (decision recorded; Colonel may override for long-form) |
| Face | soft oval face, natural brows, minimal makeup, warm light-medium skin tone |
| Hair | dark brown-black; master still shows it **loosely tied back with face-framing strands** (reads as short from the front) |
| Wardrobe | oatmeal/beige chunky knit open cardigan, cream crew-neck tee, faded blue jeans |
| Signature item | the beige cardigan (present in all 6 character shots) |
| Never wears | bright colours, logos, jewellery, glasses, heavy makeup |
| Identity anchor | `master_still.png` (user-selected, option 2 of 2) |

## Consistency control as executed
- All 6 character shots + the thumbnail were generated in **reference-image mode** with `master_still.png` as input; prompts begin with the character string and end with the style string.
- Face-risk reduction: hands insert (s2b), back/three-quarter-back (s3a, s4b), profile (s2a, s4a). Only the thumbnail is a near-front close-up.
- Drift check (visual, self-assessed): see `06_qa/QA_REPORT.md` §Character. Only notable drift: **s2a hair renders as a loose chin-length bob** rather than tied back — arguably closer to the brief's "short dark hair", flagged as minor.

## Spec vs. master deviation (disclosed)
The brief says "short dark hair". The user-selected master shows longer hair tied back. The verbatim string was kept in prompts so both readings are visible; for long-form, re-lock by either (a) regenerating a master with a true short cut, or (b) updating the string to "dark hair loosely tied back".
