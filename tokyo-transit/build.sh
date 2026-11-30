#!/bin/sh
# Rebuild "Two Rings" from this folder.   sh build.sh [--vo]
set -e
LIB=${LIB:-$HOME/lemo-opuscar}; export LIB
HERE=$(cd "$(dirname "$0")" && pwd); PY="$LIB/.venv/bin/python"; cd "$LIB"
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
[ -f "$HERE/fonts/Inter.ttf" ] || curl -sfL -g -o "$HERE/fonts/Inter.ttf" "$GF/inter/Inter%5Bopsz,wght%5D.ttf"
[ -f "$HERE/tools/NotoSansJP-VF.ttf" ] || curl -sfL -g -o "$HERE/tools/NotoSansJP-VF.ttf" "$GF/notosansjp/NotoSansJP%5Bwght%5D.ttf"
"$PY" "$HERE/tools/subset.py"
if [ "$1" = "--vo" ]; then "$PY" core/tts/tts.py "$HERE/lines.json" "$HERE/voices"; "$PY" core/tts/asr_check.py "$HERE/lines.json" "$HERE/voices" --lang en; fi
export LEMO_ANGLE=${LEMO_ANGLE:-swiftshader}          # software WebGL on GPU-less Linux; drop it on a Mac
node core/render/events.mjs "$HERE"
"$PY" core/audio/sampler.py --need "$HERE/audio.py"; "$PY" "$HERE/audio.py"
node core/render/video.mjs "$HERE" --fps 30 --workers 4 --out "$HERE/out/video.mp4"
# ffmpeg 7+: sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/two-rings.mp4" 30 1
sh "$HERE/tools/master6.sh" "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/two-rings.mp4"
node "$HERE/tools/subs.mjs" && "$PY" core/render/srt.py "$HERE/out/subs.json" "$HERE/two-rings.srt"
node core/render/readcheck.mjs "$HERE" > "$HERE/out/readcheck.txt" || tail -20 "$HERE/out/readcheck.txt"
echo "built $HERE/two-rings.mp4"
