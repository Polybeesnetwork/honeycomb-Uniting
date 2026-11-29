# Skia EGL/GL stub workaround: what it is, what was verified, and what was not

> **Status: development / sandbox workaround. Not approved as a permanent production solution.**
> SPAE uses real system libEGL/libGL automatically whenever they are present (`gl_mode=system`).

## 1. The problem
`skia-python==144.1` (PyPI wheel `skia.cpython-311-x86_64-linux-gnu.so`, sha256 `cfe0d7f9…c66e`) has hard ELF
dependencies (`DT_NEEDED`) on `libEGL.so.1` and `libGL.so.1`. It imports 3 `egl*` symbols and 107 `gl*` symbols.
The Debian 12 (glibc 2.36) sandbox has no Mesa/GL, no GPU, and no apt access. Without these libraries, `import skia`
fails at dynamic-link time. This happens even though SPAE only uses the **CPU raster** backend
(`skia.Surface(w, h)` → `toarray()`), which never needs a GL context.

## 2. The workaround
`tools/build_gl_stubs.sh` works like this:
1. It reads the wheel's own undefined-symbol list with `nm -D --undefined-only`.
2. For every `egl*` / `gl[A-Z]*` symbol it generates a C function with the same name that returns `0`, and compiles
   them into `libEGL.so.1` / `libGL.so.1` **with the matching SONAME**. The SONAME is essential: without it the
   loader does not treat a ctypes preload as satisfying the dependency. This was learned the hard way in
   STRATA-MEDIA-002, commit 128535f.
3. Every stub increments a counter (`spae_stub_hits_EGL()` / `spae_stub_hits_GL()`). With `SPAE_STUB_TRACE=1`
   it also prints `SPAE_STUB_CALL <name>` to stderr.

`spae/gfx/backend.py` loads the libraries in this order:
1. Real system libraries (`ctypes.util.find_library`) → `gl_mode=system`.
2. Otherwise, the stubs from `$SPAE_LIB` (or `$STRATA_LIB`, or `/tmp/strata-tools/lib`), preloaded with
   `RTLD_GLOBAL` → `gl_mode=stub`.

`SPAE_GL_MODE=system|stub` forces one mode. The mode in use is written into `render_report.json` and
`qa_results.json`.

## 3. What was verified (2026-11-29, this sandbox)
| Check | Result |
|---|---|
| `python -m spae selftest --stub-audit`: renders all 4 hair styles × 3 outfits × 13 expressions × 2 facings, every prop, every set element, music and all 11 Foley types | **0 stub calls**, PASS |
| BIJAK smoke render, 330 frames over 2 worker processes; counters sampled from the workers after rendering | `[0, 0, 0, 0, 0, 0, 0, 0]` |
| `SPAE_STUB_TRACE=1` during selftest | no `SPAE_STUB_CALL` lines |
| Pixel output under stubs vs. the STRATA-MEDIA-002 baseline (also rendered under stubs) | bit-identical; see `tests/test_parity.py` |
| The 2,202-frame STRATA-MEDIA-002 production render under the earlier, counter-less stubs | completed, QA 28/28 (self-assessed) |

## 4. What was NOT verified (risks)
- **Rendering with real GL was never tested.** No machine with Mesa or a GPU was available. Pixel equality
  between `system` and `stub` modes is *expected*, because the raster path never calls GL, but it is **unproven**.
- **Silent wrong values.** A stub returns `0` / `NULL`. Any future code path that does call GL (GPU surfaces,
  `GrDirectContext`, some image-filter or text paths in other skia versions) would get null results instead of an
  error, and might crash or render black. Mitigation: the audit counters and the `--stub-audit` selftest. Run them
  on every new skia version or new drawing feature.
- **ABI drift.** The stubs are regenerated from the installed wheel's symbol list. A new skia-python version with new
  symbols is handled automatically, but symbol *versioning* (`@LIBGL_1.0`-style) is stripped. A wheel that required
  versioned symbols would fail to load. In that case it fails loudly, which is the safe direction.
- **Portability.** The stubs are built with the host `gcc` for x86_64/glibc only. They have not been tried on
  aarch64, musl (Alpine), macOS (which does not need them) or Windows (not applicable).
- **Process-global side effects.** An `RTLD_GLOBAL` preload of a fake `libGL.so.1` would shadow a real GL for any
  other library in the same process that wants one. Never run SPAE stubs inside a process that also needs real
  OpenGL (for example a GUI or a CUDA/GL interop tool).
- **Thread safety.** The counter is a plain `unsigned long` with no atomics. That is fine for an audit that expects
  0, but the counts are not exact under concurrent calls.

## 5. Production recommendation
1. **Preferred:** install real libraries (`apt install libegl1 libgl1`, or `libegl1-mesa libgl1-mesa-dri`) so SPAE
   runs with `gl_mode=system`. Then run `python -m spae selftest` and `pytest tests/test_parity.py` to confirm that
   output is identical to the stub-mode baselines. This step is still outstanding.
2. Alternatively, build or obtain a skia-python wheel compiled without GL (`skia_use_gl=false`). This was not
   attempted: building skia needs a toolchain and network sources that were not available.
3. If the stubs must be used: pin `skia-python==144.1`, keep `--stub-audit` in CI, and treat any non-zero counter as
   a release blocker.
