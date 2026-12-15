#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

cxx="${CXX:-g++}"
if [[ -z "${CXX:-}" ]] && ! command -v g++ >/dev/null; then cxx=clang++; fi
py=python3
if ! command -v "$py" >/dev/null; then py=python; fi
missing=()
for tool in "$cxx" "$py" node ffmpeg; do
  if ! command -v "$tool" >/dev/null; then missing+=("$tool"); fi
done
if (( ${#missing[@]} )); then
  echo "Missing: ${missing[*]}. Rendering needs C++20, Python 3 (audio), Node (captions), FFmpeg with libx264 and AAC." >&2
  echo "Ubuntu: sudo apt install g++ python3 nodejs ffmpeg" >&2
  echo "macOS: xcode-select --install; brew install python node ffmpeg" >&2
  echo "Retry: bash cpp/build.sh" >&2
  exit 1
fi

mkdir -p out
"$cxx" -std=c++20 -O2 -Wall -Wextra cpp/main.cpp -o out/tokn_explainer
timeline=$(./out/tokn_explainer --timeline)
./out/tokn_explainer --keyframes out/keyframes
"$py" cpp/narration.py - out/narration.wav <<<"$timeline"
node cpp/captions.cjs storyboard.json cpp
dims=$("$py" -c 'import sys,json; s=json.load(sys.stdin); print("{width}x{height} {fps}".format(**s))' <<<"$timeline")
read -r size fps <<<"$dims"
./out/tokn_explainer --raw-rgba | ffmpeg -hide_banner -loglevel error -y \
  -f rawvideo -pix_fmt rgba -s "$size" -r "$fps" -i - -i out/narration.wav \
  -c:v libx264 -crf 20 -preset medium -movflags +faststart -pix_fmt yuv420p \
  -c:a aac -b:a 192k out/explainer_cpp.mp4
echo "BUILT: out/explainer_cpp.mp4"
