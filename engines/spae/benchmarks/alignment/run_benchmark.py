"""
Word-alignment benchmark against a CONSTRUCTED reference (exact boundaries by construction).

Why constructed: no human annotator is available in this session and the agent cannot listen to audio, so a
"manually annotated" reference cannot be produced honestly. Instead:
  1. source/{en,ms}_words.wav are TTS recordings of isolated words separated by long pauses (voice-00).
  2. Each word is cut out at its speech island (energy threshold) and trimmed. Its exact sample span is known.
  3. Words are spliced into sentences with controlled gaps: 0 ms joins (15 ms crossfade, i.e. no pause cue),
     20, 50, 100 and 200 ms. Reference start/end = the spliced spans.
  4. Each aligner is scored on word ONSET and OFFSET error.
Limitation: spliced isolated words lack natural coarticulation and sentence prosody, so absolute numbers are
likely optimistic for fluent speech. The 0-ms joins are the hard case (no silence to lean on).
Run from engines/spae:  python3 benchmarks/alignment/run_benchmark.py
"""
import json, os, sys, random
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from spae.audio.dsp import load_audio, write_wav           # noqa: E402
from spae.audio import align as A                           # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 16000
WORDS = {
    "ms": "Satu Dua Tiga Empat Lima Enam Tujuh Lapan Sembilan Sepuluh Epal Lebah Nombor Garis Pecahan Bahagian Perdua "
          "Perempat Tumbuhan Akar Daun Bunga Air Cahaya Matahari Udara Pembaris Kira Jom Kita Sama Setiap".split(),
    "en": "One Two Three Four Five Six Seven Eight Nine Ten Apple Bee Number Line Fraction Half Quarter Equal Plant "
          "Root Leaf Flower Water Sunlight Air Ruler Count Cake Seed Each Part Grows".split(),
}
SENTENCES = {
    "ms": ["jom kira epal satu dua tiga", "lebah kira bunga empat lima enam", "setiap bahagian sama perdua",
           "tumbuhan akar daun bunga", "air cahaya matahari udara", "kita kira nombor pada garis",
           "tujuh lapan sembilan sepuluh", "pecahan perempat bahagian sama", "pembaris garis nombor satu",
           "jom kita kira lebah epal bunga"],
    "en": ["count apple one two three", "bee count flower four five six", "each part equal half",
           "plant root leaf flower", "water sunlight air", "count number line ten",
           "seven eight nine ten", "fraction quarter part equal", "ruler line number one",
           "seed grows root leaf flower"],
}
SENTENCES["ms"][5] = "kita kira nombor garis"
GAPS = [0.0, 0.0, 0.0, 0.02, 0.05, 0.1, 0.2]


def cut_words(lang):
    x = load_audio(os.path.join(HERE, "source", f"{lang}_words.wav"), SR)
    isl = A.speech_islands(x, thr_db=38, min_gap=0.18)
    if len(isl) != len(WORDS[lang]):
        raise SystemExit(f"{lang}: found {len(isl)} islands for {len(WORDS[lang])} words - adjust thresholds")
    clips = {}
    for w, (a, b) in zip(WORDS[lang], isl):
        seg = x[int(a * SR): int(b * SR)]
        # trim to -40 dB of the word's own peak (exact reference boundary)
        env = np.abs(seg)
        on = np.where(env > env.max() * 0.01)[0]
        clips[w.lower()] = seg[on[0]: on[-1] + 1].copy()
    return clips


def splice(clips, sentence, rng):
    out = [np.zeros(int(0.35 * SR))]
    ref, pos = [], len(out[0])
    for i, w in enumerate(sentence.split()):
        seg = clips[w]
        gap = 0.0 if i == 0 else rng.choice(GAPS)
        if i > 0 and gap == 0.0:                      # 15 ms crossfade join: no pause cue at all
            xf = int(0.015 * SR)
            prev = out[-1]
            fade = np.linspace(0, 1, xf)
            prev[-xf:] = prev[-xf:] * (1 - fade) + seg[:xf] * fade
            start = pos - xf
            out.append(seg[xf:].copy()); pos = start + len(seg)
        else:
            if i > 0:
                out.append(np.zeros(int(gap * SR))); pos += int(gap * SR)
            start = pos
            out.append(seg.copy()); pos += len(seg)
        ref.append({"w": w, "start": start / SR, "end": (start + len(seg)) / SR, "gap_before": gap if i else None})
    out.append(np.zeros(int(0.4 * SR)))
    return np.concatenate(out).astype(np.float32), ref


def score(ref, hyp):
    on = [abs(h["start"] - r["start"]) * 1000 for r, h in zip(ref, hyp)]
    off = [abs(h["end"] - r["end"]) * 1000 for r, h in zip(ref, hyp)]
    return on, off


def summary(v):
    v = np.array(v)
    return {"n": int(len(v)), "mean_ms": round(float(v.mean()), 1), "median_ms": round(float(np.median(v)), 1),
            "p90_ms": round(float(np.percentile(v, 90)), 1), "max_ms": round(float(v.max()), 1),
            "within_50ms_pct": round(float((v <= 50).mean() * 100), 1), "within_100ms_pct": round(float((v <= 100).mean() * 100), 1)}


def main():
    rng = random.Random(20261129)
    results = {"reference": "constructed (spliced isolated TTS words, exact boundaries); NOT human-annotated",
               "seed": 20261129, "gaps_s": GAPS, "languages": {}}
    os.makedirs(os.path.join(HERE, "constructed"), exist_ok=True)
    for lang in ("en", "ms"):
        clips = cut_words(lang)
        per = {"pocketsphinx": {"on": [], "off": [], "on_tight": [], "on_pause": []},
               "proportional_v01": {"on": [], "off": [], "on_tight": [], "on_pause": []}}
        sent_rows = []
        for si, sent in enumerate(SENTENCES[lang]):
            x, ref = splice(clips, sent, rng)
            wav = os.path.join(HERE, "constructed", f"{lang}_{si:02d}.wav")
            write_wav(wav, np.stack([x, x], 1) if False else x, SR)
            json.dump(ref, open(wav[:-4] + ".ref.json", "w"), indent=1)
            text = " ".join(w.capitalize() if i == 0 else w for i, w in enumerate(sent.split())) + "."
            row = {"sentence": sent}
            for name in per:
                try:
                    if name == "pocketsphinx":
                        hyp, g2p = A._pocketsphinx(x, text, lang)
                        row["g2p_words"] = len(g2p)
                    else:
                        hyp = A._proportional(x, text)
                except Exception as e:                # noqa: BLE001
                    row[name] = f"FAILED: {e}"
                    continue
                on, off = score(ref, hyp)
                per[name]["on"] += on; per[name]["off"] += off
                for r, o in zip(ref, on):
                    if r["gap_before"] is not None:
                        (per[name]["on_tight"] if r["gap_before"] == 0.0 else per[name]["on_pause"]).append(o)
                row[name] = {"onset_ms": [round(o) for o in on]}
            sent_rows.append(row)
        results["languages"][lang] = {
            "aligners": {n: {"onset": summary(d["on"]), "offset": summary(d["off"]),
                             "onset_after_0ms_join": summary(d["on_tight"]) if d["on_tight"] else None,
                             "onset_after_pause": summary(d["on_pause"]) if d["on_pause"] else None}
                         for n, d in per.items() if d["on"]},
            "sentences": sent_rows}
    json.dump(results, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    for lang, r in results["languages"].items():
        for n, s in r["aligners"].items():
            print(lang, n, "onset", s["onset"], "| 0ms-join", s["onset_after_0ms_join"], "| after-pause", s["onset_after_pause"])


if __name__ == "__main__":
    main()
