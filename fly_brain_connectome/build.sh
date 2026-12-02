#!/usr/bin/env bash
# Full pipeline: voiceover + alignment -> audio mix -> 3D render (2 parallel segments) -> mux -> thumbnail.
# Requires: ffmpeg, python3 with numpy scipy moderngl pillow soundfile pyloudnorm piper-tts faster-whisper,
#           Mesa EGL (llvmpipe works, no GPU needed), Inter + Noto Color Emoji fonts.
set -euo pipefail
cd "$(dirname "$0")"
VOICE=${VOICE:-voices/en_US-lessac-high.onnx}   # python3 -m piper.download_voices en_US-lessac-high
mkdir -p build/seg
python3 src/tts_align.py "$VOICE" 0.97          # -> build/vo.wav, build/timeline.json (word timings)
python3 src/audio.py                            # -> build/mix.wav  (-14 LUFS, -1 dBTP)
N=$(python3 -c "import sys; sys.path.insert(0,'src'); from timing import DUR,FPS; print(int(round(DUR*FPS)))")
H=$((N / 2))
LP_NUM_THREADS=2 python3 src/render.py --start 0 --end $H --out build/seg/seg0.mp4 &
LP_NUM_THREADS=2 python3 src/render.py --start $H --end $N --out build/seg/seg1.mp4 &
wait
printf "file 'seg0.mp4'\nfile 'seg1.mp4'\n" > build/seg/list.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i build/seg/list.txt -i build/mix.wav \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -ar 48000 -ac 2 \
  -movflags +faststart -metadata title="How scientists mapped an entire fruit fly brain" \
  -shortest fly_brain_connectome.mp4
python3 src/thumbnail.py
ffprobe -v error -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,channels,bit_rate \
  -show_entries format=duration,bit_rate -of default=nw=1 fly_brain_connectome.mp4
