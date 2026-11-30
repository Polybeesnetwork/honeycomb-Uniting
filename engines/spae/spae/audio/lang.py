"""
Language support for alignment and lip-sync.

g2p_ms(word)  Rule-based Bahasa Melayu grapheme-to-phoneme conversion into the ARPAbet phone set of the bundled
              PocketSphinx en-US acoustic model. This is cross-lingual phone mapping: Malay sounds are
              approximated by the nearest English phones. Malay spelling is close to phonemic, so the rules are
              short. The main ambiguity is 'e' (pepet /ə/ vs taling /e/): it defaults to schwa (AH), with an
              exception list for taling words.
g2p_oov(word) Fallback for English words missing from CMUdict (names such as "Bijak"); uses the same letter rules.
VISEMES       Phone -> mouth shape (8 shapes) used by the lip-sync system.

Limitations (documented, not hidden):
- English phones cannot represent Malay exactly: there is no glottal stop for final -k, and 'r' is approximated.
- Loanwords, names and acronyms may be mis-mapped.
- Accuracy is measured in benchmarks/alignment, not assumed.
"""
import re

E_TALING = {  # words whose 'e' is /e/ (taling) rather than schwa; extend per production
    "epal": [0], "boleh": [1], "merah": [0], "kek": [0], "meter": [0, 1], "sentimeter": [0, 1, 2], "meja": [0],
    "elok": [0], "sen": [0], "teh": [0], "esok": [0], "leher": [0, 1], "perang": [], "bendera": [], "ekor": [0],
}

_MS_MAP = [  # longest first
    ("ngg", ["NG", "G"]), ("ng", ["NG"]), ("ny", ["N", "Y"]), ("sy", ["SH"]), ("kh", ["K"]), ("gh", ["G"]),
    ("ai", ["AY"]), ("au", ["AW"]), ("oi", ["OY"]),
    ("a", ["AA"]), ("i", ["IY"]), ("u", ["UW"]), ("o", ["OW"]), ("e", ["AH"]),
    ("b", ["B"]), ("c", ["CH"]), ("d", ["D"]), ("f", ["F"]), ("g", ["G"]), ("h", ["HH"]), ("j", ["JH"]),
    ("k", ["K"]), ("l", ["L"]), ("m", ["M"]), ("n", ["N"]), ("p", ["P"]), ("q", ["K"]), ("r", ["R"]), ("s", ["S"]),
    ("t", ["T"]), ("v", ["V"]), ("w", ["W"]), ("x", ["K", "S"]), ("y", ["Y"]), ("z", ["Z"]),
]
VOWELS = {"AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY", "OW", "OY", "UH", "UW"}


def _letters(word):
    return re.sub(r"[^a-z]", "", word.lower())


def g2p_ms(word):
    """'kawan-kawan' -> ['K','AA','W','AA','N','K','AA','W','AA','N'] (each hyphen part converted separately)."""
    out = []
    for part in [p for p in re.split(r"-", word.lower()) if _letters(p)]:
        out += _g2p_ms_part(_letters(part))
    return out or ["AH"]


def _g2p_ms_part(w):
    taling = E_TALING.get(w, [])
    out, i, e_idx = [], 0, 0
    while i < len(w):
        for g, ph in _MS_MAP:
            if not w.startswith(g, i):
                continue
            if g in ("ai", "au", "oi") and i + 2 < len(w):
                continue                      # medial vowel pairs are two syllables (a-ir, la-ut, ba-ik)
            if g == "e":
                ph = ["EH"] if e_idx in taling else ["AH"]
                e_idx += 1
            out += ph
            i += len(g)
            break
        else:
            i += 1
    if len(out) > 2 and out[-1] == "AA" and w.endswith("a"):
        out[-1] = "AH"                         # word-final 'a' is reduced in Malaysian speech
    if len(out) > 2 and out[-1] == "K" and w.endswith("k") and out[-2] in VOWELS:
        out = out[:-1]                         # final 'k' is a glottal stop: no English equivalent -> omit
    return out


def g2p_oov(word):
    """Pronunciation guess for an English-context word missing from CMUdict (names, Malay loans)."""
    return g2p_ms(word)


# ------------------------------------------------------------------ visemes
# Eight mouth shapes (a profile-friendly reduction of the Preston Blair set):
#   rest, MBP (lips closed), AI (open wide), E (spread, mid-open), O (round open), U (round small),
#   FV (upper teeth on lower lip), L (tongue / mid), etc (small open, generic consonant)
VISEME_SHAPES = {
    "rest": dict(open=0.0, wide=0.0, round=0.0, closed=0.0, teeth=0.0),
    "MBP": dict(open=0.0, wide=0.1, round=0.0, closed=1.0, teeth=0.0),
    "AI": dict(open=1.0, wide=0.5, round=0.0, closed=0.0, teeth=0.2),
    "E": dict(open=0.55, wide=1.0, round=0.0, closed=0.0, teeth=0.6),
    "O": dict(open=0.8, wide=0.0, round=0.9, closed=0.0, teeth=0.0),
    "U": dict(open=0.35, wide=0.0, round=1.0, closed=0.0, teeth=0.0),
    "FV": dict(open=0.15, wide=0.4, round=0.0, closed=0.0, teeth=1.0),
    "L": dict(open=0.5, wide=0.4, round=0.0, closed=0.0, teeth=0.4),
    "etc": dict(open=0.35, wide=0.5, round=0.0, closed=0.0, teeth=0.5),
}
PHONE_VISEME = {
    "AA": "AI", "AE": "AI", "AH": "AI", "AY": "AI", "AW": "O", "HH": "etc",
    "EH": "E", "EY": "E", "IH": "E", "IY": "E", "Y": "E", "ER": "E",
    "AO": "O", "OW": "O", "OY": "O",
    "UW": "U", "UH": "U", "W": "U", "R": "U",
    "M": "MBP", "B": "MBP", "P": "MBP",
    "F": "FV", "V": "FV",
    "L": "L", "DH": "L", "TH": "L", "N": "L", "NG": "etc",
    "D": "etc", "T": "etc", "K": "etc", "G": "etc", "S": "etc", "Z": "etc", "CH": "etc", "JH": "etc", "SH": "etc",
    "ZH": "etc", "SIL": "rest",
}


def viseme_of(phone):
    return PHONE_VISEME.get(re.sub(r"\d", "", phone).upper(), "etc")
