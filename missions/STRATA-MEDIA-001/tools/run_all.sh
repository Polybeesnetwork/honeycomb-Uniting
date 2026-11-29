#!/usr/bin/env bash
# One-command rebuild of the BEYOND GRIEF pilot from committed source assets.
# Prereqs committed in-repo: assets/stills/*.png, 01_bible/master_still.png, 03_audio/vo/*.wav
set -euo pipefail
cd "$(dirname "$0")/.."
eval "$(bash tools/setup_env.sh | grep '^export')"
python3 tools/build_audio.py          # alignment, timeline, SRT, score, ducking, loudnorm
python3 tools/make_thumbnail.py       # 07_final/thumbnail.png
python3 tools/render_video.py         # 07_final/final.mp4  (~7.5 min on 2 vCPU)
python3 tools/qa.py                   # 06_qa/qa_results.json + frames + contact sheet
