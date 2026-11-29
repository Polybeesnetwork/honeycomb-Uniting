"""
CPU vector backend loader (skia-python raster).

Resolution order for the GL/EGL libraries the skia wheel links against:
  1. REAL system libraries (ctypes.util.find_library('EGL'/'GL')) -> "system"   (preferred, production-safe)
  2. SPAE no-op stubs in $SPAE_LIB (built by tools/build_gl_stubs.sh)  -> "stub"  (dev/sandbox workaround)
The chosen mode is recorded in BACKEND_INFO and written into every production report.
Stub call counters are exposed so QA can prove the raster path never touched GL.
"""
import ctypes, ctypes.util, os

BACKEND_INFO = {"gl_mode": None, "lib_dir": None}
_STUBS = {}


def _load():
    if BACKEND_INFO["gl_mode"]:
        return
    force = os.environ.get("SPAE_GL_MODE", "auto")          # auto | system | stub
    sys_ok = ctypes.util.find_library("EGL") and ctypes.util.find_library("GL")
    if force in ("auto", "system") and sys_ok:
        BACKEND_INFO.update(gl_mode="system", lib_dir=None)
        return
    if force == "system":
        raise RuntimeError("SPAE_GL_MODE=system but no system libEGL/libGL found")
    d = os.environ.get("SPAE_LIB") or os.environ.get("STRATA_LIB") or "/tmp/strata-tools/lib"
    for name in ("libEGL.so.1", "libGL.so.1"):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            raise RuntimeError(f"no system GL and no stub {p}; run engines/spae/tools/build_gl_stubs.sh")
        _STUBS[name] = ctypes.CDLL(p, mode=ctypes.RTLD_GLOBAL)
    BACKEND_INFO.update(gl_mode="stub", lib_dir=d)


def stub_hits():
    """Total number of calls into stub GL/EGL functions in THIS process (None in system mode)."""
    if BACKEND_INFO["gl_mode"] != "stub":
        return None
    n = 0
    for name, lib in _STUBS.items():
        fn = getattr(lib, "spae_stub_hits_" + ("EGL" if "EGL" in name else "GL"), None)
        if fn is None:                      # legacy stub without counters
            return -1
        fn.restype = ctypes.c_ulong
        n += fn()
    return n


_load()
import skia  # noqa: E402  (must come after the preload)

BACKEND_INFO["skia_version"] = getattr(skia, "__version__", "?")
