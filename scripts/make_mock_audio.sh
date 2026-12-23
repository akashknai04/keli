#!/usr/bin/env bash
# Build the silent placeholder wav used in KELI_MOCK=1 mode.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p mock
ffmpeg -hide_banner -loglevel error -y -f lavfi -i anullsrc=r=22050:cl=mono -t 2 -c:a pcm_s16le mock/placeholder.wav
ls -l mock/placeholder.wav
