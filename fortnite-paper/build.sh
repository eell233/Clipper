#!/bin/sh
# One-command build: events → picture → mix → master → subtitles
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-/root/lemo-opuscar}
export LIB
[ -f "$LIB/core/render/video.mjs" ] || { echo "set LIB to the Lemo-Opuscar library folder"; exit 1; }
export LEMO_ANGLE=${LEMO_ANGLE:-swiftshader}   # no GPU here; set LEMO_ANGLE=default on a GPU machine
cd "$LIB"
node core/render/events.mjs "$HERE"
[ -f "$HERE/out/video.mp4" ] && [ -z "$REDO_VIDEO" ] || node core/render/video.mjs "$HERE" --fps 24 --workers ${WORKERS:-3} --out "$HERE/out/video.mp4"
"$LIB/.venv/bin/python" "$HERE/mix.py"
# ffmpeg 7+: the library's mastering; ffmpeg 6: master.py does the loudness in Python
if [ "$(ffmpeg -version | sed -n '1s/^ffmpeg version n\{0,1\}\([0-9]*\)\..*/\1/p')" -ge 7 ] 2>/dev/null; then
  sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/how-fortnite-was-made.mp4" 24 0
else
  "$LIB/.venv/bin/python" "$HERE/master.py" "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/how-fortnite-was-made.mp4"
fi
"$LIB/.venv/bin/python" "$HERE/make_srt.py"
