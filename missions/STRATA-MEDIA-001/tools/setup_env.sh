#!/usr/bin/env bash
# STRATA-MEDIA-001 — reproducible environment bootstrap.
# Only uses PyPI + npm registry (the only package hosts reachable from the sandbox).
# Idempotent: safe to re-run after a sandbox reset.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLCACHE="${TOOLCACHE:-/tmp/strata-tools}"
mkdir -p "$TOOLCACHE/bin"

# 1) Python deps: static ffmpeg (imageio-ffmpeg wheel), imaging, DSP, loudness, forced alignment
pip3 install --break-system-packages -q \
  imageio-ffmpeg==0.8.2 numpy pillow scipy pyloudnorm pocketsphinx==5.1.1 fonttools brotli

FFMPEG="$(python3 -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')"
ln -sf "$FFMPEG" "$TOOLCACHE/bin/ffmpeg"

# 2) npm: static ffprobe binary + OFL fonts (Cormorant Garamond, Inter)
if [ ! -x "$TOOLCACHE/npm/node_modules/@ffprobe-installer/linux-x64/ffprobe" ]; then
  mkdir -p "$TOOLCACHE/npm" && cd "$TOOLCACHE/npm"
  [ -f package.json ] || npm init -y >/dev/null
  npm i -s @ffprobe-installer/ffprobe @fontsource/cormorant-garamond @fontsource/inter >/dev/null
  cd - >/dev/null
fi
ln -sf "$TOOLCACHE/npm/node_modules/@ffprobe-installer/linux-x64/ffprobe" "$TOOLCACHE/bin/ffprobe"

# 3) Convert WOFF2 webfonts -> TTF for FreeType/Pillow
FONTDIR="$HERE/../assets/fonts"; mkdir -p "$FONTDIR"
python3 - "$TOOLCACHE/npm/node_modules/@fontsource" "$FONTDIR" <<'PY'
import sys, os
from fontTools.ttLib import TTFont
src, dst = sys.argv[1], sys.argv[2]
want = {
  "cormorant-garamond/files/cormorant-garamond-latin-500-normal.woff2": "CormorantGaramond-Medium.ttf",
  "cormorant-garamond/files/cormorant-garamond-latin-500-italic.woff2": "CormorantGaramond-MediumItalic.ttf",
  "cormorant-garamond/files/cormorant-garamond-latin-600-normal.woff2": "CormorantGaramond-SemiBold.ttf",
  "inter/files/inter-latin-400-normal.woff2": "Inter-Regular.ttf",
  "inter/files/inter-latin-500-normal.woff2": "Inter-Medium.ttf",
  "inter/files/inter-latin-300-normal.woff2": "Inter-Light.ttf",
}
for s, d in want.items():
    out = os.path.join(dst, d)
    if os.path.exists(out): continue
    f = TTFont(os.path.join(src, s)); f.flavor = None; f.save(out)
    print("font ->", out)
PY
echo "export PATH=$TOOLCACHE/bin:\$PATH"
"$TOOLCACHE/bin/ffmpeg" -hide_banner -version | head -1
"$TOOLCACHE/bin/ffprobe" -hide_banner -version | head -1
