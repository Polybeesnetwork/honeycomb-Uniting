# Malay (Bahasa Melayu) narration probe — evaluation notes

**Probe:** `ms_probe.wav`, a TTS voice saying *"Jom kira epal bersama. Satu. Dua. Tiga. Tiga biji epal!"* (7.98 s).
It was generated in this session with the platform TTS tool and is not a real-person voice clone.
**Date:** 2026-11-29. **Assessor:** a single agent (self-assessment; no native-speaker review).

## 1. Can the bundled forced aligner handle Malay?
No. PocketSphinx 5.1.1 ships only an en-US acoustic model and dictionary. Asking it to align the Malay text fails
straight away with `Unknown word jom`. This was reproduced by calling `spae.audio.align._pocketsphinx` directly.
SPAE therefore marks any narration item with `language` other than `en*` as needing the fallback.

## 2. Fallback v1 (letter-count proportional): rejected
Version 1 spread the words over the whole speech span in proportion to their letter count, ignoring pauses.
On the probe it put "satu" at 3.43 s, but the word is actually voiced at 2.41 s: a **1.02 s error**.
That is unusable for a counting lesson.

## 3. Fallback v2 (pause-aware, shipped in v0.1)
How it works:
1. Split the text into phrases at punctuation.
2. Detect speech islands, i.e. voiced regions separated by at least 120 ms of silence.
3. Map phrases to islands with a dynamic program that matches duration shares to letter shares.
4. Map words to islands the same way within each phrase.
5. Spread words by letter count inside each island.

Result on the probe (s): jom 0.175 · kira 0.496 · epal 0.888 · bersama 1.279 · **satu 2.405 · dua 3.545 · tiga 4.625 ·
tiga 5.680 · biji 6.775** · epal 7.280.
The counting words land exactly on the onsets of the detected voiced islands (2.405 / 3.545 / 4.625 / 5.680 s).
*Caveat:* the islands come from the same energy detector, so this agreement is partly circular. There is no
human-annotated ground truth.

## 4. Independent cross-check on English, where a real aligner exists
`_proportional` (fallback) vs. PocketSphinx forced alignment on 5 English clips (2 BIJAK, 3 STRATA-002), measured
as word-start differences:

| | n | median abs err | p90 | max |
|---|---|---|---|---|
| first word of each clip | 5 | 5 ms | — | 20 ms |
| all other words | 35 | **78 ms** | 205 ms | **344 ms** |

Phrase-initial words after a pause are reliable. Words in the middle of a phrase can be up to about 350 ms off.
Raw numbers are in `ALIGN_XCHECK.txt`. PocketSphinx is itself not ground truth.

## 5. What this means for BIJAK Malay content
- Anchor animation to words that **follow a pause**, as counting words usually do ("Satu. Dua. Tiga."). These are
  accurate to within one or two frames on this probe.
- Do not anchor to words in the middle of a phrase in Malay. Use absolute times or `@clip.start+offset` instead.
- `spae qa` prints a WARNING on the caption-sync check whenever any clip used the fallback.
- Upgrade path (not done; would need new downloads): a Malay or multilingual forced aligner, such as wav2vec2-CTC
  models or the Montreal Forced Aligner with a Malay dictionary. Neither was reachable from this sandbox
  (HF and GitHub release assets are blocked).
- Pronunciation quality of the TTS Malay voice has **not** been judged by a native speaker.
