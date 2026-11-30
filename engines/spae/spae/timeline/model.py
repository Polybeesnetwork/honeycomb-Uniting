"""
Timeline orchestration: loads a TIMELINE spec (+ referenced CHARACTER / SCENE specs), validates them against
schemas/*.json, resolves narration word anchors, and evaluates the complete animation state at any time t.

Time values anywhere in a timeline may be:
  12.5                 absolute seconds
  "@n2:three"          start of the first word "three" in narration clip n2   (needs alignment -> words.json)
  "@n2:three#2"        second occurrence;  "@n2:three:end" end of the word;  "@n2.start" / "@n2.end" clip bounds
  "@n2:three+0.15"     any of the above plus/minus an offset in seconds
Track targets:  <actor>.root | <actor>.face | <actor>.face.<param> | <actor>.near | <actor>.far | <actor>.near.prop | <actor>.near.angle |
                <actor>.visible | <actor>.facing | <actor>.warm | prop.<id>.pos | prop.<id>.angle | prop.<id>.visible |
                prop.<id>.<param> | scene.<scene>.<channel> | camera.<scene> | camera.<scene>.zoom|x|y
Track options: "ease" (default inout_sine; per-key override as 3rd element), "add": additive modifiers
                [{"type": "walk_bob"|"wobble", "start", "end", "index"?: vector component, ...}]
"""
import json, math, os, re
import numpy as np
from ..anim.keyframes import Track, clamp, lerp
from ..rig.character import Character
from ..rig import gestures as G
from ..rig.expressions import resolve as resolve_face

SCHEMA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "schemas")
ANCHOR = re.compile(r"^@(?P<clip>[A-Za-z0-9_]+)(?:\.(?P<bound>start|end)|:(?P<word>\$?[A-Za-z0-9'\-_]+)(?:#(?P<occ>\d+))?(?::(?P<edge>start|end))?)?(?P<off>[+-]\d+(?:\.\d+)?)?$")


def load_json(path):
    with open(path) as f:
        return json.load(f)


def validate(doc, schema_name):
    import jsonschema
    schema = load_json(os.path.join(SCHEMA_DIR, schema_name))
    v = jsonschema.Draft7Validator(schema)
    errs = sorted(v.iter_errors(doc), key=lambda e: list(e.path))
    if errs:
        raise ValueError(f"{schema_name}: " + "; ".join(f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errs[:8]))


def localize(doc, lang, languages, where="timeline"):
    """Resolve bilingual content for one language (v0.2):
    - {"i18n": {"en": ..., "ms": ...}} anywhere -> the value for `lang` (every declared language must be present)
    - narration items with "variants": {"en": {...}, "ms": {...}} -> merged with the variant, language set
    - "{lang}" inside output.dir / output.file -> the language code."""
    if isinstance(doc, dict):
        if set(doc) == {"i18n"}:
            missing = [l for l in languages if l not in doc["i18n"]]
            if missing:
                raise ValueError(f"{where}: i18n value missing languages {missing}: {doc}")
            return localize(doc["i18n"][lang], lang, languages, where)
        out = {k: localize(v, lang, languages, where) for k, v in doc.items() if k != "variants"}
        if "variants" in doc:
            if lang not in doc["variants"]:
                raise ValueError(f"{where}: narration '{doc.get('id')}' has no '{lang}' variant")
            out.update(localize(doc["variants"][lang], lang, languages, where))
            out["language"] = out.get("language", lang)
        return out
    if isinstance(doc, list):
        return [localize(v, lang, languages, where) for v in doc]
    return doc


class Production:
    def __init__(self, timeline_path, words=None, strict_anchors=True, lang=None):
        self.path = os.path.abspath(timeline_path)
        self.base = os.path.dirname(self.path)
        raw = load_json(self.path)
        self.languages = raw.get("languages") or []
        self.lang = lang or os.environ.get("SPAE_LANG") or (self.languages[0] if self.languages else None)
        if self.languages:
            if self.lang not in self.languages:
                raise ValueError(f"language '{self.lang}' not declared in timeline languages {self.languages}")
            raw = localize(raw, self.lang, self.languages)
            for k in ("dir", "file"):
                if k in raw["output"]:
                    raw["output"][k] = raw["output"][k].replace("{lang}", self.lang)
        self.tl = raw
        validate(self.tl, "TIMELINE_SCHEMA.json")
        out = self.tl["output"]
        self.W, self.H, self.fps = out.get("width", 1920), out.get("height", 1080), out.get("fps", 30)
        self.words = words
        self.strict = strict_anchors
        self.narr = {n["id"]: n for n in self.tl.get("narration", [])}
        self.duration = None
        # characters
        self.char_specs, self.chars = {}, {}
        for cid, ref in self.tl.get("characters", {}).items():
            spec = load_json(self.p(ref)) if isinstance(ref, str) else ref
            if self.languages:
                spec = localize(spec, self.lang, self.languages, ref if isinstance(ref, str) else cid)
            validate(spec, "CHARACTER_SCHEMA.json")
            self.char_specs[cid] = spec
            self.chars[cid] = Character(dict(spec, id=cid))
        # scenes
        self.scenes = []
        for s in self.tl["scenes"]:
            spec = load_json(self.p(s["spec"])) if isinstance(s.get("spec"), str) else s.get("spec")
            if spec is not None and self.languages:
                spec = localize(spec, self.lang, self.languages, s.get("spec") if isinstance(s.get("spec"), str) else s["id"])
            if spec is not None:
                validate(spec, "SCENE_SCHEMA.json")
            self.scenes.append(dict(s, spec=spec, start=self.time(s["start"]), end=self.time(s["end"])))
        from ..svg import registry as svg_registry
        svg_registry.register_from_timeline(self.tl, self.base)
        self._build_tracks()
        self.mouth_env = {}
        self.visemes = {}
        # v0.1 timelines keep the v0.1 RMS-envelope mouth (frame-identical regression); v0.2+ default to visemes
        self.is_v01 = str(self.tl.get("spae_version", "0.1")).startswith("0.1")
        self.lipsync_default = "envelope" if self.is_v01 else "visemes"
        self.duration = self.time(out["duration"])
        self.load_visemes()

    def p(self, rel):
        return rel if os.path.isabs(rel) else os.path.join(self.base, rel)

    # ------------------------------------------------------------------ time anchors
    def time(self, v):
        if isinstance(v, (int, float)):
            return float(v)
        m = ANCHOR.match(v)
        if not m:
            raise ValueError(f"bad time value {v!r}")
        clip, off = m["clip"], float(m["off"] or 0)
        if clip not in self.narr:
            raise ValueError(f"anchor {v!r}: unknown narration clip '{clip}'")
        if m["word"] and m["word"].startswith("$"):        # language-neutral mark -> this language's word
            marks = self.narr[clip].get("marks", {})
            name = m["word"][1:]
            if name not in marks:
                raise ValueError(f"anchor {v!r}: mark '{name}' not defined for clip {clip} ({self.lang})")
            mv = marks[name]
            edge = f":{m['edge']}" if m["edge"] and ":" not in mv else ""
            occ = f"#{m['occ']}" if m["occ"] and "#" not in mv else ""
            return self.time(f"@{clip}:{mv}{occ}{edge}") + off
        at = self.time(self.narr[clip]["at"]) if not isinstance(self.narr[clip]["at"], (int, float)) else float(self.narr[clip]["at"])
        if self.words is None:
            if self.strict and (m["word"] or m["bound"] == "end"):
                raise ValueError(f"anchor {v!r} needs word alignment (run `spae audio` first)")
            if m["bound"] == "end":                         # before alignment: clip end ~ end of the audio file
                return at + self._clip_seconds(clip) + off
            return at + off
        ws = self.words[clip]
        if m["bound"] == "end":
            return ws[-1]["end"] + off
        if not m["word"]:
            return at + off
        target = m["word"].lower()
        hits = [w for w in ws if re.sub(r"[^a-z0-9'\-]", "", w["text"].lower()) == target]
        occ = int(m["occ"] or 1)
        if len(hits) < occ:
            raise ValueError(f"anchor {v!r}: word '{target}' occurrence {occ} not in clip {clip}")
        w = hits[occ - 1]
        return (w["end"] if m["edge"] == "end" else w["start"]) + off

    def _clip_seconds(self, clip):
        import wave
        try:
            with wave.open(self.p(self.narr[clip]["file"])) as w:
                return w.getnframes() / w.getframerate()
        except Exception:                                  # noqa: BLE001 — non-WAV: decode
            from ..audio.dsp import load_audio
            return len(load_audio(self.p(self.narr[clip]["file"]), 16000)) / 16000

    def _res(self, v):
        """Resolve anchors recursively inside gesture params etc."""
        if isinstance(v, str) and v.startswith("@"):
            return self.time(v)
        if isinstance(v, list):
            return [self._res(x) for x in v]
        if isinstance(v, dict):
            return {k: self._res(x) for k, x in v.items()}
        return v

    # ------------------------------------------------------------------ tracks
    def _build_tracks(self):
        self.tracks = {}
        for tr in self.tl.get("tracks", []):
            tgt = tr["target"] + (f"@{tr['scene']}" if tr.get("scene") else "")
            if tgt in self.tracks:
                raise ValueError(f"duplicate track target {tgt}")
            keys = tr["keys"]
            if tr["target"].endswith(".face"):
                expr = self.char_specs.get(tgt.split(".")[0], {}).get("expressions", {})
                keys = [[k[0], resolve_face(expr.get(k[1], k[1]) if isinstance(k[1], str) else k[1])] + list(k[2:]) for k in keys]
            self.tracks[tgt] = Track(keys, tr.get("ease", "inout_sine"), resolve=self.time, add=tr.get("add", ()))
        self.gestures = [dict(g, start=self.time(g["start"]), end=self.time(g["end"]), params=self._res(g.get("params", {})))
                         for g in self.tl.get("gestures", [])]
        self.streams = [dict(s, start=self.time(s["start"]), end=self.time(s["end"])) for s in self.tl.get("streams", [])]
        self.slow_blinks = {a: [(self.time(b[0]), b[1]) for b in v] for a, v in self.tl.get("slow_blinks", {}).items()}

    _scope = None

    def tv(self, target, t, default=None):
        """Track value; a scene-scoped track (`"scene": id` in the spec) wins while that scene is evaluated."""
        tr = self.tracks.get(f"{target}@{self._scope}") if self._scope else None
        tr = tr or self.tracks.get(target)
        return tr(t) if tr else default

    # ------------------------------------------------------------------ talking (narration -> mouth)
    def load_mouth_envelopes(self, load_audio):
        """For narration items with a `speaker`, derive a 0..1 mouth-open curve (100 Hz) from the clip's RMS."""
        for nid, n in self.narr.items():
            if not n.get("speaker"):
                continue
            x = load_audio(self.p(n["file"]), 16000)
            rms = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, "same")[::160] + 1e-12)
            db = 20 * np.log10(rms + 1e-9)
            env = np.clip((db - (db.max() - 30)) / 24, 0, 1)
            self.mouth_env[nid] = (self.time(n["at"]), env, n["speaker"])

    def load_visemes(self):
        """Phone-level timings in self.words (from `spae audio`) -> viseme tracks per speaker. Clips whose
        alignment was approximate still get phones (evenly spread G2P phones) - reported in align_report.json."""
        from ..rig.mouth import viseme_track
        if not self.words:
            return
        by = {}
        for nid, n in self.narr.items():
            if n.get("speaker") and nid in self.words:
                by.setdefault(n["speaker"], []).extend(self.words[nid])
        for spk, ws in by.items():
            if any(w.get("phones") for w in ws):
                self.visemes[spk] = viseme_track(sorted(ws, key=lambda w: w["start"]))

    def mouth(self, actor, t):
        v = 0.0
        for nid, (at, env, spk) in self.mouth_env.items():
            if spk == actor and at <= t < at + len(env) / 100:
                v = max(v, float(env[int((t - at) * 100)]) * 0.75)
        return v

    # ------------------------------------------------------------------ state
    def active_scenes(self, t):
        return [s for s in self.scenes if s["start"] <= t < s["end"]] or [self.scenes[-1]]

    def actor_state(self, aid, t, scene):
        ch = self.chars[aid]
        acfg = next((a for a in scene["spec"].get("actors", []) if a["character"] == aid), {})
        root = tuple(self.tv(f"{aid}.root", t, tuple(acfg.get("root", (900, 860)))))
        walk = None
        if acfg.get("walk") and acfg.get("legs"):         # v0.2: automatic walk cycle from root motion
            from ..rig.locomotion import gait_state, body_bob
            wc = acfg["walk"] if isinstance(acfg["walk"], dict) else {}
            d0 = tuple(acfg.get("root", (900, 860)))
            ph, amt, _ = gait_state(lambda tt: tuple(self.tv(f"{aid}.root", tt, d0)), t, stride=wc.get("stride", 150),
                                    dt=1 / self.fps, speed_full=wc.get("speed_full", 120), start=scene["start"])
            bob = body_bob(ph, amt, wc.get("bob", 7.0))
            root = (root[0], root[1] + bob)
            walk = (ph, amt, bob)
        face_v = self.tv(f"{aid}.face", t, acfg.get("face", "neutral"))
        f = ch.face(face_v, t, blink_extra=self.slow_blinks.get(aid, ()))
        if walk:
            f["walk"] = walk
        for k in list(f):                      # per-component face tracks override the preset/blend value
            v = self.tv(f"{aid}.face.{k}", t)
            if v is not None:
                f[k] = v
        if self.visemes.get(aid) and acfg.get("lipsync", self.lipsync_default) == "visemes":
            from ..rig.mouth import shape_at
            f["mouth_shape"] = shape_at(self.visemes[aid], t)
        else:
            f["mouth_open"] = max(f.get("mouth_open", 0.0), self.mouth(aid, t))
        hands = {}
        for hand in ("near", "far"):
            explicit = self.tv(f"{aid}.{hand}", t)
            base = tuple(explicit) if explicit is not None else G.rest(t, root, {}, near=(hand == "near"))
            for g in self.gestures:
                if g["actor"] == aid and g.get("hand", "near") == hand:
                    w = G.weight(t, g["start"], g["end"], g.get("blend", 0.35))
                    if w > 0:
                        gp = g["params"]
                        if isinstance(gp.get("at"), str):     # v0.2: point at / interact with a prop by id
                            gp = dict(gp, at=self.prop_point(gp["at"], t, scene))
                        base = lerp(base, G.GESTURES[g["type"]](t, root, gp, near=(hand == "near")), w)
            hands[hand] = dict(target=base, prop=self.tv(f"{aid}.{hand}.prop", t), angle=self.tv(f"{aid}.{hand}.angle", t, 0.0))
        return dict(root=root, face=f, near=hands["near"], far=hands["far"], visible=self.tv(f"{aid}.visible", t, True),
                    facing=self.tv(f"{aid}.facing", t, acfg.get("facing")), warm=self.tv(f"{aid}.warm", t, 0.0))

    def prop_point(self, ref, t, scene):
        """'prop_id' or 'prop_id+dx,dy' -> current world position of that prop (+ offset)."""
        pid, _, off = ref.partition("+")
        spec = next((p for p in scene["spec"].get("props", []) if p["id"] == pid), None)
        if spec is None:
            raise ValueError(f"gesture target '{ref}': no prop '{pid}' in scene {scene['id']}")
        x, y = self.tv(f"prop.{pid}.pos", t, tuple(spec.get("pos", (0, 0))))
        if off:
            dx, dy = (float(v) for v in off.split(","))
            x, y = x + dx, y + dy
        return (x, y)

    def state(self, t, scene):
        spec = scene["spec"]
        sid = scene["id"]
        self._scope = sid
        channels = dict(spec.get("channels", {}))
        for k in list(channels) + [tg.split(".", 2)[2].split("@")[0] for tg in self.tracks if tg.startswith(f"scene.{sid}.")]:
            channels[k] = self.tv(f"scene.{sid}.{k}", t, channels.get(k))
        cam = spec.get("camera", {})
        camera = tuple(self.tv(f"camera.{sid}", t, (cam.get("zoom", 1.0), *cam.get("center", [960, 540]))))
        camera = tuple(self.tv(f"camera.{sid}.{k}", t, camera[i]) for i, k in enumerate(("zoom", "x", "y")))
        actors = {a["character"]: self.actor_state(a["character"], t, scene) for a in spec.get("actors", [])}
        held = {}
        for aid, a in actors.items():
            for hand in ("near", "far"):
                if a[hand]["prop"]:
                    held[a[hand]["prop"]] = (aid, hand)
        props = {}
        for p in spec.get("props", []):
            pid = p["id"]
            params = {}
            for tg in self.tracks:
                name = tg.split("@")[0]
                if name.startswith(f"prop.{pid}.") and name.split(".", 2)[2] not in ("pos", "angle", "visible"):
                    params[name.split(".", 2)[2]] = self.tv(name, t)
            pp = p.get("params", {})
            if pp.get("gait"):                     # v0.2: distance-locked gait from the prop's pos track
                from ..rig.locomotion import gait_state
                d0 = tuple(p.get("pos", (0, 0)))
                ph, amt, _ = gait_state(lambda tt: tuple(self.tv(f"prop.{pid}.pos", tt, d0)), t,
                                        stride=pp.get("gait_stride", 120), dt=1 / self.fps,
                                        speed_full=pp.get("gait_speed_full", 150), start=scene["start"])
                params["gait_phase"], params["gait_amount"] = ph, amt
            if isinstance(pp.get("aim"), dict) and "at" in pp["aim"]:
                at = pp["aim"]["at"]
                params["aim_target"] = self.prop_point(at, t, scene) if isinstance(at, str) else tuple(at)
            tf = p.get("params", {}).get("talk_from")
            if tf:
                if self.visemes.get(tf) and p.get("params", {}).get("lipsync", self.lipsync_default) == "visemes":
                    from ..rig.mouth import shape_at
                    params["mouth_shape"] = shape_at(self.visemes[tf], t)
                else:
                    params["talk"] = self.mouth(tf, t) / 0.75
            props[pid] = dict(pos=tuple(self.tv(f"prop.{pid}.pos", t, tuple(p.get("pos", (0, 0))))), angle=self.tv(f"prop.{pid}.angle", t, 0.0),
                              visible=self.tv(f"prop.{pid}.visible", t, p.get("visible", True)), params=params, held_by=held.get(pid))
        streams = [s for s in self.streams if s["start"] <= t <= s["end"] and s.get("scene", sid) == sid]
        return dict(channels=channels, camera=camera, actors=actors, props=props, streams=streams)
