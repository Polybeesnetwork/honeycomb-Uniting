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


def _pocketsphinx(x16, text, language="en"):
    """Forced alignment with the bundled en-US acoustic model. Words missing from CMUdict (English) or ALL words
    (Malay, `ms*`) get rule-based pronunciations from spae.audio.lang. Two passes: words, then phones.
    Returns word dicts with `phones` [[phone, start, end], ...] and the list of G2P-pronounced words."""
    from pocketsphinx import Decoder
    from .lang import g2p_ms, g2p_oov
    pcm16 = (np.clip(x16, -1, 1) * 32767).astype("<i2").tobytes()
    raw = text.split()
    toks = [norm_token(t) for t in raw]
    ms = language.lower().startswith("ms") or language.lower().startswith("id")
    d = Decoder(samprate=16000, bestpath=False, loglevel="FATAL")
    ids, g2p_words = [], []
    for r, w in zip(raw, toks):
        if not ms and d.lookup_word(w) is not None:
            ids.append(w)
            continue
        key = f"{w}_{'ms' if ms else 'oov'}"
        if d.lookup_word(key) is None:
            d.add_word(key, " ".join(g2p_ms(r) if ms else g2p_oov(r)), True)
        ids.append(key); g2p_words.append(w)
    d.set_align_text(" ".join(ids))
    d.start_utt(); d.process_raw(pcm16, full_utt=True); d.end_utt()
    # word times from the first pass (unchanged from v0.1: keeps STRATA-002 caption parity at 0 ms)
    segs = [sg for sg in d.seg() if not sg.word.startswith("<") and sg.word != "[NOISE]"]
    if [re.sub(r"\(\d+\)$", "", sg.word) for sg in segs] != ids:
        raise RuntimeError("alignment token mismatch")
    d.set_alignment()
    d.start_utt(); d.process_raw(pcm16, full_utt=True); d.end_utt()
    # NB: copy everything out during ONE pass - pocketsphinx alignment entries are only valid while the
    # iterator is positioned on them (holding them and iterating later segfaults).
    al = []
    for w in d.get_alignment():
        if w.name.startswith("<") or w.name.startswith("["):
            continue
        al.append({"name": re.sub(r"\(\d+\)$", "", w.name), "phones": [(p.name, p.start, p.duration) for p in w]})
    if [w["name"] for w in al] != ids:
        raise RuntimeError("phone alignment token mismatch")
    out = []
    for w, sg, tok in zip(al, segs, toks):
        out.append({"w": tok, "start": sg.start_frame / 100.0, "end": (sg.end_frame + 1) / 100.0,
                    "conf": round(float(sg.prob if sg.prob else 1.0), 3),
                    "phones": [[pn, ps / 100.0, (ps + pd) / 100.0] for pn, ps, pd in w["phones"]]})
    if any(o["end"] - o["start"] < 0.03 for o in out):
        raise RuntimeError("degenerate alignment (word shorter than 30 ms)")
    return out, g2p_words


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


def approx_phones(al, raw_tokens, language):
    """Spread G2P phones evenly over each word span (used when only approximate word timing exists)."""
    from .lang import g2p_ms
    from pocketsphinx import Decoder
    d = Decoder(loglevel="FATAL")
    for a, r in zip(al, raw_tokens):
        pron = None
        if language.startswith("en"):
            pron = d.lookup_word(norm_token(r))
        ph = pron.split() if pron else g2p_ms(r)
        span = max(0.04, a["end"] - a["start"])
        a["phones"] = [[p, round(a["start"] + span * i / len(ph), 3), round(a["start"] + span * (i + 1) / len(ph), 3)] for i, p in enumerate(ph)]
    return al


def align(path, text, language="en"):
    """-> (word dicts, method string, info). method: 'pocketsphinx' (English, CMUdict),
    'pocketsphinx+g2p' (some or all words pronounced by rule; Malay = cross-lingual phone mapping) or
    'proportional (<reason>)' = APPROXIMATE pause-aware timing."""
    x = load_audio(path, 16000)
    info = {"language": language, "g2p_words": [], "forced": True, "approximate": False}
    try:
        al, g2p_words = _pocketsphinx(x, text, language)
        info["g2p_words"] = g2p_words
        method = "pocketsphinx+g2p" if g2p_words else "pocketsphinx"
        if language.lower().startswith("ms"):
            info["note"] = "cross-lingual: Malay pronunciations mapped to en-US phones (see benchmarks/alignment)"
    except Exception as e:                     # noqa: BLE001 — fallback is the documented behaviour
        al, method = _proportional(x, text), f"proportional ({e})"
        approx_phones(al, text.split(), language)
        info.update(forced=False, approximate=True, reason=str(e))
    lead = speech_span(x)[0]
    if lead > al[0]["start"]:
        al[0]["start_aligner"] = al[0]["start"]; al[0]["start"] = round(lead, 3)
    return al, method, info


def align_production(prod):
    """Align every narration clip; returns {clip: [word dicts with ABSOLUTE times]}, {clip: method}, {clip: info}."""
    words, methods, infos = {}, {}, {}
    for nid, n in prod.narr.items():
        al, method, info = align(prod.p(n["file"]), n["text"], n.get("language", "en"))
        at = float(prod.time(n["at"])) if not isinstance(n["at"], (int, float)) else float(n["at"])
        words[nid] = [dict(text=tok, w=a["w"], start=round(at + a["start"], 3), end=round(at + a["end"], 3), conf=a["conf"],
                           **({"start_aligner": round(at + a["start_aligner"], 3)} if "start_aligner" in a else {}),
                           phones=[[p, round(at + s0, 3), round(at + s1, 3)] for p, s0, s1 in a.get("phones", [])])
                      for tok, a in zip(n["text"].split(), al)]
        methods[nid] = method
        infos[nid] = info
    return words, methods, infos


def auto_cue_texts(prod, max_chars=70):
    """[clip, text] cues from narration: sentences; long ones split at commas, then into balanced halves."""
    out = []

    def split(tokens):
        txt = " ".join(tokens)
        if len(txt) <= max_chars or len(tokens) < 2:
            return [txt]
        commas = [i for i, tk in enumerate(tokens[:-1]) if tk.endswith(",")]
        if commas:
            mid = min(commas, key=lambda i: abs(len(" ".join(tokens[:i + 1])) - len(txt) / 2))
        else:
            mid = min(range(len(tokens) - 1), key=lambda i: abs(len(" ".join(tokens[:i + 1])) - len(txt) / 2))
        return split(tokens[:mid + 1]) + split(tokens[mid + 1:])

    for nid, n in prod.narr.items():
        cur = []
        for tk in n["text"].split():
            cur.append(tk)
            if re.search(r"[.!?]$", tk):
                out += [[nid, c] for c in split(cur)]; cur = []
        if cur:
            out += [[nid, c] for c in split(cur)]
    return out


def build_cues(prod, words, hold=0.45, gap=0.08):
    cues, used = [], {k: 0 for k in words}
    cap = prod.tl.get("captions", {})
    items = auto_cue_texts(prod, cap.get("max_chars", 70)) if cap.get("auto") else cap.get("cues", [])
    for clip, text in items:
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
