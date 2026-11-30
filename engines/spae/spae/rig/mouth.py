"""
Reusable mouth-shape (viseme) system — v0.2.

Phones (from phone-level forced alignment, spae.audio.align) -> 8 visemes (spae.audio.lang.PHONE_VISEME) ->
continuous shape parameters {open, wide, round, closed, teeth}, cross-faded over ~60 ms so the mouth never
snaps. Any character can draw a shape with `draw_mouth()`:
  - the procedural Character rig (spae.rig.character) uses it for `mouth_shape`
  - SVG puppets declare a "mouth" block in their rig; while speaking, the artwork's own mouth element is hidden
    and the viseme mouth is drawn in its place (at rest the ORIGINAL artwork mouth is shown, untouched).

Track format (`Production.visemes[actor]`): sorted list of (t_start, t_end, viseme_name).
"""
import bisect
import skia
from ..audio.lang import VISEME_SHAPES, viseme_of
from ..gfx.paint import paint

KEYS = ("open", "wide", "round", "closed", "teeth")
XFADE = 0.06            # seconds of blend at each viseme boundary
MIN_HOLD = 0.04         # visemes shorter than this are merged into the neighbour (prevents flicker)


def viseme_track(words, max_gap=0.12):
    """words: [{"phones": [[phone, t0, t1], ...]}, ...] (absolute seconds) -> [(t0, t1, viseme)].
    Gaps longer than max_gap become 'rest'; shorter gaps are bridged by the previous shape."""
    seq = []
    for w in words:
        for ph, t0, t1 in w.get("phones", []):
            v = viseme_of(ph)
            if seq and t0 - seq[-1][1] > max_gap:
                seq.append((seq[-1][1], t0, "rest"))
            elif seq and t0 > seq[-1][1]:
                seq[-1] = (seq[-1][0], t0, seq[-1][2])
            if seq and seq[-1][2] == v:
                seq[-1] = (seq[-1][0], t1, v)
            else:
                seq.append((t0, t1, v))
    out = []
    for s in seq:                                  # merge too-short segments into the previous one
        if out and (s[1] - s[0]) < MIN_HOLD and s[2] != "MBP":   # closures are short but visually essential
            out[-1] = (out[-1][0], s[1], out[-1][2])
        else:
            out.append(s)
    return out


def shape_at(track, t, gain=1.0):
    """Blended shape params at time t (rest outside the track)."""
    rest = VISEME_SHAPES["rest"]
    if not track or t < track[0][0] - XFADE or t > track[-1][1] + XFADE:
        return dict(rest)
    starts = [s[0] for s in track]
    i = max(0, bisect.bisect_right(starts, t) - 1)
    cur = track[i]
    if t > cur[1]:
        cur_shape, nxt = VISEME_SHAPES[cur[2]], rest
        k = min(1.0, (t - cur[1]) / XFADE)
        sh = {key: cur_shape[key] * (1 - k) + nxt[key] * k for key in KEYS}
    else:
        prev = VISEME_SHAPES[track[i - 1][2]] if i > 0 and abs(track[i - 1][1] - cur[0]) < 1e-6 else rest
        k = min(1.0, (t - cur[0]) / XFADE) if t >= cur[0] else 0.0
        sh = {key: prev[key] * (1 - k) + VISEME_SHAPES[cur[2]][key] * k for key in KEYS}
    for key in ("open", "wide", "round", "teeth"):
        sh[key] *= gain
    return sh


def is_speaking(sh, thr=0.04):
    return sh["open"] > thr or sh["closed"] > 0.5 or sh["round"] > 0.2


def draw_mouth(c, cx, cy, w, sh, line="#17324B", inner="#7A2E2E", tongue="#E07A7A", teeth="#FFFFFF", stroke=None,
               smile=0.3):
    """Draw a mouth centred at (cx, cy) with neutral width w (local units). Shape params from `shape_at`."""
    stroke = stroke or max(1.5, w * 0.11)
    op, wd, rd, cl, th = (sh[k] for k in KEYS)
    width = w * (0.62 + 0.45 * wd - 0.32 * rd)
    height = w * (0.08 + 0.62 * op) * (1 - 0.6 * cl)
    if cl > 0.5 or height < w * 0.1:              # closed lips (MBP) or nearly shut: a pressed line
        pa = skia.Path()
        pa.moveTo(cx - width / 2, cy - smile * w * 0.06)
        pa.quadTo(cx, cy + smile * w * 0.18 - cl * w * 0.04, cx + width / 2, cy - smile * w * 0.06)
        c.drawPath(pa, paint(line, stroke=stroke * (1.15 if cl > 0.5 else 1.0)))
        return
    r = skia.RRect.MakeRectXY(skia.Rect.MakeLTRB(cx - width / 2, cy - height * 0.42, cx + width / 2, cy + height * 0.58),
                              width / 2 * (0.55 + 0.45 * rd), height / 2)
    c.drawRRect(r, paint(inner))
    c.save()
    c.clipRRect(r, skia.ClipOp.kIntersect, True)
    if th > 0.05:                                  # upper teeth band
        c.drawRect(skia.Rect.MakeLTRB(cx - width / 2, cy - height * 0.42, cx + width / 2, cy - height * 0.42 + height * 0.28 * th),
                   paint(teeth))
    if op > 0.35:                                  # tongue
        c.drawOval(skia.Rect.MakeLTRB(cx - width * 0.32, cy + height * 0.18, cx + width * 0.32, cy + height * 0.7), paint(tongue))
    c.restore()
    c.drawRRect(r, paint(line, stroke=stroke))
