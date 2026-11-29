#!/usr/bin/env bash
# THE SECOND CUP — full rebuild (~10 min on 2 CPUs). Narration WAVs in 03_audio/vo are inputs (TTS, generated once).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$HERE/setup_env.sh"
export PATH=/tmp/strata-tools/bin:$PATH STRATA_LIB=/tmp/strata-tools/lib
cd "$HERE/.."
python3 tools/build_audio.py          # alignment, cues, captions.srt, score + foley, -14 LUFS master
python3 tools/cartoon.py --workers 2  # 2202 frames -> 07_final/final.mp4
python3 tools/make_thumbnail.py
python3 tools/qa.py
