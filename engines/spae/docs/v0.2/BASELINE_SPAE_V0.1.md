# Immutable reference baseline: SPAE v0.1 = commit `9d9510f`

- Commit: `9d9510fc5f3bdbd23d14cb301a5cd294c8bf6365` on `arena/5ce9e0e6-honeycomb-uniting` (pushed 2026-11-29).
- Recover exactly: `git show 9d9510f:<path>` or `git worktree add /tmp/spae-v01 9d9510f`.
- A local tag `spae-v0.1-baseline` points at it. The tag was **not pushed**: this session may push only to its own
  working branch.

## Branching note (honest)
Central Command asked for v0.2 work "in a separate working branch". This Arena session is bound to one branch
(`arena/5ce9e0e6-honeycomb-uniting`) and may not create or push others. v0.2 therefore continues on the same
branch **after** `9d9510f`. The baseline is still immutable in practice:
- Git history is append-only here (no force-push, no rebase).
- `9d9510f` stays reachable and checkable.
- The v0.1 behaviour is regression-tested (below).

## Regression guards carried into v0.2
| Guard | File | What it proves |
|---|---|---|
| STRATA-002 baseline files | `docs/BASELINE_STRATA-MEDIA-002.sha256` + `spae verify-baseline` | 35 mission files byte-identical |
| STRATA-002 drawing parity | `tests/test_parity.py` | 61 bit-exact comparisons against the untouched `cartoon.py` |
| v0.1 BIJAK example source frames | `tests/fixtures/v01_bijak_frame_sha256.json` + `tests/test_v02.py::test_v01_frames_unchanged` | 23 raw RGB frames rendered by v0.2 must equal those recorded with the v0.1 code before any v0.2 change |
| v0.1 delivered media | `examples/bijak_count_apples/render/bijak_count_apples.mp4` sha256 `283069d3…a0b2` | never re-encoded or overwritten |
