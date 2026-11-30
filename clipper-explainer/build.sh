#!/bin/sh
# Rebuild "One Long Video" from this folder: voice check, events, score, mix, picture, master, subtitles.
#   sh build.sh [--vo]      --vo re-synthesises and re-checks the narration
set -e
LIB=${LIB:-$HOME/lemo-opuscar}; export LIB
HERE=$(cd "$(dirname "$0")" && pwd); PY="$LIB/.venv/bin/python"; cd "$LIB"
sh "$HERE/tools/fonts.sh"
if [ "$1" = "--vo" ]; then "$PY" core/tts/tts.py "$HERE/lines.json" "$HERE/voices"; "$PY" core/tts/asr_check.py "$HERE/lines.json" "$HERE/voices" --lang en; fi
node core/render/events.mjs "$HERE"
"$PY" core/audio/sampler.py --need "$HERE/music.py"
"$PY" "$HERE/music.py"; "$PY" "$HERE/mix.py"
node core/render/video.mjs "$HERE" --fps 30 --workers 4 --out "$HERE/out/video.mp4"
# ffmpeg 7+: sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/one-long-video.mp4" 30 1
sh "$HERE/tools/master6.sh" "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/one-long-video.mp4"
node "$HERE/tools/subs.mjs" && "$PY" core/render/srt.py "$HERE/out/subs.json" "$HERE/one-long-video.srt"
ffmpeg -v error -y -ss 58.8 -i "$HERE/one-long-video.mp4" -frames:v 1 -q:v 2 "$HERE/poster.jpg"
echo "built $HERE/one-long-video.mp4"
