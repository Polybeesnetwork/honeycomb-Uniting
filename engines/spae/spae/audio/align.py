"""
Narration integration + caption synchronisation.

align(): PocketSphinx forced alignment (offline, bundled en-US acoustic model) -> per-word start/end.
         The FIRST word onset is refined with a leading-silence detector (the aligner sometimes pins it to 0.00 s;
         lesson learned in STRATA-MEDIA-002). Original aligner value kept as `start_aligner`.
         language != "en" or aligner failure -> `proportional` fallback: words spread over the detected speech
         span in proportion to their letter count. Flagged method="proportional" (APPROXIMATE; QA warns).
cues() / write_srt(): caption cues from timeline captions.cues ([clip, text] in narration order).
"""
import re
import numpy as np
from .dsp import load_audio


def norm_token(t):
    return re.sub(r"[^a-z']", "", t.lower().replace("\u2019", "'"))


def speech_span(x16, thr_db=45):
    e = 20 * np.log10(np.sqrt(np.convolve(x16 ** 2, np.ones(80) / 80, "same")[::80]) + 1e-9)
    on = e > e.max() - thr_db
    idx = np.where(on)[0]
    return (idx[0] * 0.005, (idx[-1] + 1) * 0.005) if len(idx) else (0.0, len(x16) / 16000)


def _pocketsphinx(x16, text):
    from pocketsphinx import Decoder
    pcm16 = (np.clip(x16, -1, 1) * 32767).astype("<i2").tobytes()
    words = [norm_token(t) for t in text.split()]
    d = Decoder(samprate=16000, bestpath=False)
    d.set_align_text(" ".join(words))
    d.start_utt(); d.process_raw(pcm16, full_utt=True); d.end_utt()
    segs = [s for s in d.seg() if not s.word.startswith("<") and s.word != "[NOISE]"]
    out = [{"w": re.sub(r"\(\d+\)$", "", s.word), "start": s.start_frame / 100.0, "end": (s.end_frame + 1) / 100.0,
            "conf": round(float(s.prob if s.prob else 1.0), 3)} for s in segs]
    if len(out) != len(words) or any(o["w"] != w for o, w in zip(out, words)):
        raise RuntimeError("alignment token mismatch")
    return out


def _proportional(x16, text):
    s0, s1 = speech_span(x16)
    toks = text.split()
    lens = np.array([max(1, len(norm_token(t))) + 1.5 for t in toks], float)   # +1.5 ~ inter-word gap weight
    edges = s0 + np.concatenate([[0], np.cumsum(lens)]) / lens.sum() * (s1 - s0)
    return [{"w": norm_token(t), "start": round(float(edges[i]), 3), "end": round(float(edges[i + 1]) - 0.04, 3), "conf": None} for i, t in enumerate(toks)]


def align(path, text, language="en"):
    x = load_audio(path, 16000)
    method = "pocketsphinx"
    try:
        if not language.startswith("en"):
            raise RuntimeError("no acoustic model for " + language)
        al = _pocketsphinx(x, text)
    except Exception as e:                     # noqa: BLE001 — fallback is the documented behaviour
        al, method = _proportional(x, text), f"proportional ({e})"
    lead = speech_span(x)[0]
    if lead > al[0]["start"]:
        al[0]["start_aligner"] = al[0]["start"]; al[0]["start"] = round(lead, 3)
    return al, method


def align_production(prod):
    """Align every narration clip; returns {clip: [word dicts with ABSOLUTE times]}, {clip: method}."""
    words, methods = {}, {}
    for nid, n in prod.narr.items():
        al, method = align(prod.p(n["file"]), n["text"], n.get("language", "en"))
        at = float(n["at"])
        words[nid] = [dict(text=tok, w=a["w"], start=round(at + a["start"], 3), end=round(at + a["end"], 3), conf=a["conf"],
                           **({"start_aligner": round(at + a["start_aligner"], 3)} if "start_aligner" in a else {}))
                      for tok, a in zip(n["text"].split(), al)]
        methods[nid] = method
    return words, methods


def build_cues(prod, words, hold=0.45, gap=0.08):
    cues, used = [], {k: 0 for k in words}
    for clip, text in prod.tl.get("captions", {}).get("cues", []):
        n = len(text.split())
        ws = words[clip][used[clip]: used[clip] + n]; used[clip] += n
        if " ".join(w["text"] for w in ws) != text:
            raise ValueError(f"caption cue {text!r} does not match narration words of {clip} in order")
        cues.append(dict(clip=clip, text=text, start=ws[0]["start"], end=ws[-1]["end"] + hold,
                         words=[dict(text=w["text"], start=w["start"], end=w["end"]) for w in ws]))
    cues.sort(key=lambda c: c["start"])
    for a, b in zip(cues, cues[1:]):
        a["end"] = round(min(a["end"], b["start"] - gap), 3)
    return cues


def srt_time(s):
    ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def srt_wrap(text, maxc=42):
    if len(text) <= maxc:
        return text
    w = text.split(); best = None
    for i in range(1, len(w)):
        a, b = " ".join(w[:i]), " ".join(w[i:])
        if len(a) <= maxc and len(b) <= maxc:
            sc = abs(len(a) - len(b))
            if best is None or sc < best[0]:
                best = (sc, a + "\n" + b)
    if best:
        return best[1]
    lines, cur = [], ""                          # >2 lines needed
    for tok in w:
        if cur and len(cur) + 1 + len(tok) > maxc:
            lines.append(cur); cur = tok
        else:
            cur = (cur + " " + tok).strip()
    return "\n".join(lines + [cur])


def write_srt(path, cues, end_card=None, duration=None, maxc=42):
    with open(path, "w") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{srt_wrap(c['text'], maxc)}\n\n")
        if end_card:
            f.write(f"{len(cues) + 1}\n{srt_time(end_card['start'] + 0.6)} --> {srt_time(duration - 0.5)}\n{srt_wrap(end_card['text'], 64)}\n\n")
