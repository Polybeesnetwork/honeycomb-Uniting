"""
Asset registration. A production declares assets in its timeline:

  "assets": {"bee": {"file": "../../assets/bijak/lebah_bijak.svg", "sha256": "<64 hex>", "rig": "rigs/bee.json",
                     "licence": "...", "source": "..."}}

Registration loads and sanitises the SVG once per process. If `sha256` is given, the file must match it byte for
byte. That guarantees the original artwork is used unmodified, and the hash ends up in the render manifest.
"""
import hashlib
import json
import os
from .asset import SvgAsset

REGISTRY = {}
RECORDS = {}


def register(name, path, sha256=None, rig=None, meta=None):
    with open(path, "rb") as f:
        data = f.read()
    digest = hashlib.sha256(data).hexdigest()
    if sha256 and sha256 != digest:
        raise ValueError(f"asset '{name}': {path} sha256 {digest[:12]}… does not match the declared {sha256[:12]}… (artwork changed?)")
    rig_doc = rig
    if isinstance(rig, str):
        with open(rig) as f:
            rig_doc = json.load(f)
    a = SvgAsset(data, name=name, source=path, rig=rig_doc)
    REGISTRY[name] = a
    RECORDS[name] = dict(meta or {}, file=path, sha256=digest, shapes=len(a.shapes), view=list(a.view),
                         removed=a.report["removed"], dropped_attrs=a.report["dropped_attrs"],
                         unsupported=a.report["unsupported"], warnings=a.report["warnings"],
                         rig_sha256=hashlib.sha256(json.dumps(rig_doc, sort_keys=True).encode()).hexdigest() if rig_doc else None,
                         rig_file=rig if isinstance(rig, str) else None)
    return a


def get(name):
    if name not in REGISTRY:
        raise KeyError(f"SVG asset '{name}' is not registered (declare it in the timeline 'assets' section)")
    return REGISTRY[name]


def register_from_timeline(tl, base):
    p = lambda r: r if os.path.isabs(r) else os.path.normpath(os.path.join(base, r))
    for name, spec in (tl.get("assets") or {}).items():
        if name in REGISTRY and RECORDS[name]["file"] == p(spec["file"]):
            continue
        register(name, p(spec["file"]), spec.get("sha256"), p(spec["rig"]) if isinstance(spec.get("rig"), str) else spec.get("rig"),
                 meta={k: v for k, v in spec.items() if k in ("licence", "source", "authorization")})
