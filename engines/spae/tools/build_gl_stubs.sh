#!/usr/bin/env bash
# SPAE — build no-op libEGL.so.1 / libGL.so.1 for skia-python on hosts WITHOUT system GL.
#
# WHY: the skia-python wheel links libEGL.so.1 + libGL.so.1 (DT_NEEDED) even though SPAE only uses the
#      CPU raster backend (skia.Surface). On minimal containers there is no Mesa/GL, so `import skia` fails.
# WHAT: generate a C stub for every egl*/gl* symbol the wheel imports (read from the wheel itself with nm),
#      each returning 0, with a proper SONAME so a ctypes RTLD_GLOBAL preload satisfies the dependency.
#      Every stub calls spae_stub_hit(), which counts calls and, if SPAE_STUB_TRACE=1, prints
#      "SPAE_STUB_CALL <name>" to stderr. SPAE's audit (python -m spae selftest --stub-audit) asserts ZERO calls.
# NOT A PERMANENT PRODUCTION FIX — see docs/SKIA_GL_STUB_WORKAROUND.md. Prefer real libEGL/libGL (Mesa) when available.
set -euo pipefail
OUT="${1:-${SPAE_LIB:-/tmp/strata-tools/lib}}"
mkdir -p "$OUT" "$OUT/src"
SO="$(python3 -c 'import importlib.util;print(importlib.util.find_spec("skia").origin)')"
command -v nm >/dev/null && command -v gcc >/dev/null || { echo "need nm + gcc" >&2; exit 2; }
for lib in EGL GL; do
  pat=$([ "$lib" = EGL ] && echo '^egl' || echo '^gl[A-Z]')
  src="$OUT/src/$lib.c"
  {
    echo '#include <stdio.h>'
    echo '#include <stdlib.h>'
    echo 'static unsigned long spae_hits = 0;'
    echo 'unsigned long spae_stub_hits_'"$lib"'(void){return spae_hits;}'
    echo 'static void spae_stub_hit(const char*n){spae_hits++; const char*t=getenv("SPAE_STUB_TRACE"); if(t&&*t=='"'1'"') fprintf(stderr,"SPAE_STUB_CALL %s\n",n);}'
    nm -D --undefined-only "$SO" | awk '{print $NF}' | sed 's/@.*//' | grep -E "$pat" | sort -u \
      | awk '{print "long " $1 "(void){spae_stub_hit(\"" $1 "\"); return 0;}"}'
  } > "$src"
  gcc -O2 -shared -fPIC -Wl,-soname,"lib$lib.so.1" -o "$OUT/lib$lib.so.1" "$src"
  echo "stub lib$lib.so.1: $(grep -c '^long ' "$src") symbols -> $OUT"
done
python3 - "$SO" > "$OUT/STUB_MANIFEST.txt" <<'PY'
import hashlib, sys, subprocess, platform
so = sys.argv[1]
print("skia_so", so)
print("skia_so_sha256", hashlib.sha256(open(so, "rb").read()).hexdigest())
print("platform", platform.machine(), platform.libc_ver())
PY
