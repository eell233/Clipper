#!/usr/bin/env bash
# Rebuild output/final.mp4 + output/captions.srt from scratch.
# Needs: ffmpeg, python3 with numpy scipy pycairo soundfile pyloudnorm kokoro-onnx faster-whisper,
# Kokoro ONNX model + voices.npz (needs am_michael + am_fenrir) in $KOKORO_DIR (default /home/user/models/kokoro),
# Montserrat Black in ~/.fonts. Voice blend/speed: VOICE="am_michael:0.65,am_fenrir:0.35" SPEED=0.86.
set -euo pipefail
cd "$(dirname "$0")"
python3 voice.py      # narration (Kokoro am_michael) + phone/door filters
python3 align.py      # word timings (faster-whisper)
python3 mix.py        # synthesized SFX/beds + mix to -14 LUFS
python3 render.py     # pycairo frames -> build/video.mp4, writes ../output/captions.srt
mkdir -p ../output
ffmpeg -y -loglevel error -i build/video.mp4 -i build/mix.wav -map 0:v -map 1:a \
  -c:v libx264 -preset slow -crf 20 -maxrate 10M -bufsize 20M -tune grain -pix_fmt yuv420p -profile:v high -r 30 \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest ../output/final.mp4
ffprobe -v error -show_entries stream=width,height,r_frame_rate:format=duration -of compact ../output/final.mp4
