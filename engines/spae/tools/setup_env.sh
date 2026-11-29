#!/usr/bin/env bash
# SPAE v0.1 — reproducible environment bootstrap (idempotent; re-run after any sandbox reset).
# Uses only PyPI + the npm registry. Pinned versions are the ones SPAE v0.1 was verified with.
#   bash engines/spae/tools/setup_env.sh  &&  eval "$(bash engines/spae/tools/setup_env.sh --print-env)"
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLCACHE="${TOOLCACHE:-/tmp/strata-tools}"
if [ "${1:-}" = "--print-env" ]; then echo "export PATH=$TOOLCACHE/bin:\$PATH SPAE_LIB=$TOOLCACHE/lib STRATA_LIB=$TOOLCACHE/lib"; exit 0; fi
mkdir -p "$TOOLCACHE/bin" "$TOOLCACHE/lib"
PIP="pip3 install -q"; $PIP --help 2>/dev/null | grep -q break-system-packages && PIP="$PIP --break-system-packages"
# 1) Python: static ffmpeg wheel, numerics/DSP, loudness, forced alignment, skia (CPU raster), schemas, tests
$PIP imageio-ffmpeg==0.8.2 numpy scipy pillow pyloudnorm==0.2.0 pocketsphinx==5.1.1 fonttools brotli \
     "skia-python==144.1" "jsonschema==4.26.0" pytest
ln -sf "$(python3 -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')" "$TOOLCACHE/bin/ffmpeg"
# 2) npm: static ffprobe (fonts are vendored in engines/spae/assets/fonts; @fontsource is only needed to re-derive them)
if [ ! -x "$TOOLCACHE/npm/node_modules/@ffprobe-installer/linux-x64/ffprobe" ]; then
  mkdir -p "$TOOLCACHE/npm" && (cd "$TOOLCACHE/npm" && { [ -f package.json ] || npm init -y >/dev/null; } && npm i -s @ffprobe-installer/ffprobe >/dev/null)
fi
ln -sf "$TOOLCACHE/npm/node_modules/@ffprobe-installer/linux-x64/ffprobe" "$TOOLCACHE/bin/ffprobe"
# 3) GL/EGL: prefer the real system libraries; only build the audited no-op stubs if they are missing
if python3 -c 'import ctypes.util,sys; sys.exit(0 if ctypes.util.find_library("EGL") and ctypes.util.find_library("GL") else 1)'; then
  echo "system libEGL/libGL found -> SPAE uses gl_mode=system (no stubs)"
else
  echo "no system libEGL/libGL -> building audited stubs (see docs/SKIA_GL_STUB_WORKAROUND.md)"
  bash "$HERE/build_gl_stubs.sh" "$TOOLCACHE/lib"
fi
"$TOOLCACHE/bin/ffmpeg" -hide_banner -version | head -1
"$TOOLCACHE/bin/ffprobe" -hide_banner -version | head -1
echo "export PATH=$TOOLCACHE/bin:\$PATH SPAE_LIB=$TOOLCACHE/lib STRATA_LIB=$TOOLCACHE/lib"
