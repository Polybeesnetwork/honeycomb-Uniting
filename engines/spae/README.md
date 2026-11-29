# SPAE: STRATA Procedural Animation Engine (v0.1)

A data-driven 2D vector cartoon and soundtrack engine for CPU-only machines. It was harvested from STRATA-MEDIA-002
"The Second Cup". You write JSON (characters, scenes, a timeline anchored to narration words), and SPAE produces a
1080p H.264/AAC MP4 with captions, a soundtrack mastered to −14 LUFS, and an automated QA report.

```bash
bash tools/setup_env.sh && eval "$(bash tools/setup_env.sh --print-env)"
python3 -m spae selftest --stub-audit
python3 -m spae build examples/bijak_count_apples/timeline.json     # about 75 s → out/bijak_count_apples.mp4, QA 20/20
python3 -m pytest -q tests/                                         # 74 tests (61 bit-exact baseline-parity tests)
```

| Doc | Contents |
|---|---|
| [docs/HARVEST.md](docs/HARVEST.md) | What was harvested, how the baseline was preserved, verification results |
| [docs/ENGINE_ARCHITECTURE.md](docs/ENGINE_ARCHITECTURE.md) | Modules, data flow, design decisions, performance |
| [docs/CAPABILITY_MATRIX.md](docs/CAPABILITY_MATRIX.md) | 16 capabilities, each with evidence and maturity |
| [docs/REPRODUCTION_GUIDE.md](docs/REPRODUCTION_GUIDE.md) | Setup → tests → build → new production |
| [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | What is unverified or missing |
| [docs/LICENSE_REGISTER.md](docs/LICENSE_REGISTER.md) | Fonts, dependencies, GPL tool notes, provenance |
| [docs/SKIA_GL_STUB_WORKAROUND.md](docs/SKIA_GL_STUB_WORKAROUND.md) | Why GL stubs exist, the audit, the risks; not for permanent production use |
| [docs/BIJAK_ADAPTATION.md](docs/BIJAK_ADAPTATION.md) | Fit, demo, gaps and roadmap for BIJAK Maths & Science |
| [docs/MISSION_ID_REGISTRY.md](docs/MISSION_ID_REGISTRY.md) | Canonical production IDs (collision resolution) |
| [docs/DOWNLOAD_VERIFICATION.md](docs/DOWNLOAD_VERIFICATION.md) | Public download check of the delivered films |
| `schemas/` | CHARACTER, SCENE and TIMELINE JSON Schemas (Draft-07) |

CLI: `python3 -m spae {validate|audio|stills|render|qa|build|selftest|verify-baseline} …`
(run it from `engines/spae`).
