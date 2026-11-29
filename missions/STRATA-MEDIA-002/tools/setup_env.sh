#!/usr/bin/env bash
# STRATA-MEDIA-002 — environment bootstrap (idempotent; re-run after any sandbox reset).
# 1) STRATA-MEDIA-001 toolchain (static ffmpeg/ffprobe, numpy/scipy/pyloudnorm/pocketsphinx, OFL fonts)
# 2) skia-python (PyPI) + no-op libEGL/libGL stubs: the skia wheel links EGL/GL even though we only use the
#    CPU raster backend, and the sandbox has no system GL. Stubs are generated from the wheel's own
#    undefined-symbol list; every function returns 0 and is never called by raster code.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLCACHE="${TOOLCACHE:-/tmp/strata-tools}"
bash "$HERE/../../STRATA-MEDIA-001/tools/setup_env.sh" >/dev/null
pip3 install --break-system-packages -q "skia-python==144.1" || pip3 install --break-system-packages -q skia-python
mkdir -p "$TOOLCACHE/lib" "$TOOLCACHE/stubsrc"
SO="$(python3 - <<'PY'
import importlib.util, glob, os
spec = importlib.util.find_spec("skia")
d = os.path.dirname(spec.origin)
print(spec.origin if spec.origin.endswith(".so") else glob.glob(os.path.join(d, "skia*.so"))[0])
PY
)"
for lib in EGL GL; do
  out="$TOOLCACHE/lib/lib$lib.so.1"
  [ -f "$out" ] && continue
  pat=$([ "$lib" = EGL ] && echo '^egl' || echo '^gl[A-Z]')
  src="$TOOLCACHE/stubsrc/$lib.c"
  nm -D --undefined-only "$SO" | awk '{print $NF}' | sed 's/@.*//' | grep -E "$pat" | sort -u \
    | awk '{print "long " $1 "(void){return 0;}"}' > "$src"
  gcc -shared -fPIC -Wl,-soname,"lib$lib.so.1" -o "$out" "$src"   # SONAME lets a ctypes preload satisfy skia
  echo "stub -> $out ($(wc -l < "$src") symbols)"
done
echo "export PATH=$TOOLCACHE/bin:\$PATH STRATA_LIB=$TOOLCACHE/lib"
