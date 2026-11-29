"""
Narration integration + caption synchronisation.

align(): PocketSphinx forced alignment (offline, bundled en-US acoustic model) -> per-word start/end.
         The FIRST word onset is refined with a leading-silence detector (the aligner sometimes pins it to 0.00 s;
         lesson learned in STRATA-MEDIA-002). Original aligner value kept as `start_aligner`.
         language != "en" or aligner failure -> pause-aware `proportional` fallback (phrases -> speech islands by
         dynamic programming, then letter-count spreading). Flagged method="proportional" (APPROXIMATE; QA warns).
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


def speech_islands(x16, thr_db=35, min_gap=0.12):
    """Voiced regions separated by >= min_gap s of silence: [(start, end), ...] in seconds."""
    e = 20 * np.log10(np.sqrt(np.convolve(x16 ** 2, np.ones(160) / 160, "same")[::80]) + 1e-9)
    act = e > e.max() - thr_db
    g = int(min_gap / 0.005)
    segs, i, n = [], 0, len(act)
    while i < n:
        if act[i]:
            j = i
            while j < n and (act[j] or act[j:j + g].any()):
                j += 1
            segs.append((i * 0.005, j * 0.005)); i = j
        else:
            i += 1
    return segs


def _weight(tok):
    return max(1, len(norm_token(tok))) + 1.5          # letters + inter-word allowance


def _group(units, islands):
    """DP: split consecutive `islands` into len(units) non-empty groups whose duration shares best match the
    units' letter shares. Returns list of (start, end, [islands]) or None if fewer islands than units."""
    P, I = len(units), len(islands)
    if I < P:
        return None
    wsh = np.array(units, float) / sum(units)
    dur = np.array([b - a for a, b in islands]); tot = dur.sum()
    cs = np.concatenate([[0], np.cumsum(dur)])
    INF = 1e18
    D = np.full((P + 1, I + 1), INF); D[0, 0] = 0; back = {}
    for p in range(1, P + 1):
        for i in range(p, I - (P - p) + 1):
            for j in range(p - 1, i):
                c = D[p - 1, j] + ((cs[i] - cs[j]) / tot - wsh[p - 1]) ** 2
                if c < D[p, i]:
                    D[p, i] = c; back[(p, i)] = j
    out, i = [], I
    for p in range(P, 0, -1):
        j = back[(p, i)]; out.append(islands[j:i]); i = j
    return out[::-1]


def _spread(toks, a, b):
    lens = np.array([_weight(t) for t in toks], float)
    edges = a + np.concatenate([[0], np.cumsum(lens)]) / lens.sum() * (b - a)
    return [(float(edges[i]), float(edges[i + 1]) - 0.04) for i in range(len(toks))]


def _proportional(x16, text):
    """Pause-aware approximate alignment (no acoustic model needed, any language):
    1) split text into phrases at . , ! ? ; :  2) map phrases -> speech islands (DP on duration shares)
    3) inside a phrase spanning several islands, map words -> islands the same way  4) spread by letter count."""
    toks = text.split()
    phrases, cur = [], []
    for t in toks:
        cur.append(t)
        if re.search(r"[.,!?;:]$", t):
            phrases.append(cur); cur = []
    if cur:
        phrases.append(cur)
    isl = speech_islands(x16)
    if not isl:
        isl = [speech_span(x16)]
    groups = _group([sum(_weight(t) for t in ph) for ph in phrases], isl)
    if groups is None:                                 # fewer pauses than phrases: one span for everything
        groups, phrases = [isl], [toks]
    times = []
    for ph, g in zip(phrases, groups):
        wg = _group([_weight(t) for t in ph], g) if len(g) >= len(ph) else None
        if wg is not None:
            for t, gg in zip(ph, wg):
                times += _spread([t], gg[0][0], gg[-1][1])
        elif len(g) > 1:                               # k islands, more words: bucket words by cumulative letter share
            # distribute words over islands proportionally to island duration
            durs = np.array([b - a for a, b in g]); share = np.cumsum(durs) / durs.sum()
            wcum = np.cumsum([_weight(t) for t in ph]) / sum(_weight(t) for t in ph)
            buckets = [[] for _ in g]
            for t, wc in zip(ph, wcum):
                buckets[min(int(np.searchsorted(share, wc - 1e-9)), len(g) - 1)].append(t)
            for bk, (a, b) in zip(buckets, g):
                if bk:
                    times += _spread(bk, a, b)
        else:
            times += _spread(ph, g[0][0], g[-1][1])
    return [{"w": norm_token(t), "start": round(a, 3), "end": round(b, 3), "conf": None} for t, (a, b) in zip(toks, times)]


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


def srt_wrap_clauses(text, maxc=64):
    """Break at clause punctuation (, . ; : ! ?) where possible, packing clauses up to maxc chars per line."""
    clauses, cur = [], []
    for tok in text.split():
        cur.append(tok)
        if re.search(r"[,.;:!?]$", tok):
            clauses.append(" ".join(cur)); cur = []
    if cur:
        clauses.append(" ".join(cur))
    lines = []
    for cl in clauses:
        if lines and len(lines[-1]) + 1 + len(cl) <= maxc:
            lines[-1] += " " + cl
        else:
            lines += srt_wrap(cl, maxc).split("\n") if len(cl) > maxc else [cl]
    return "\n".join(lines)


def write_srt(path, cues, end_card=None, duration=None, maxc=42):
    with open(path, "w") as f:
        for i, c in enumerate(cues, 1):
            f.write(f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{srt_wrap(c['text'], maxc)}\n\n")
        if end_card:
            f.write(f"{len(cues) + 1}\n{srt_time(end_card['start'] + 0.6)} --> {srt_time(duration - 0.5)}\n{srt_wrap_clauses(end_card['text'], 64)}\n\n")
