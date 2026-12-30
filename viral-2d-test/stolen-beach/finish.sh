#!/bin/bash
# After render.mjs or audio.py: put the newest sound under the finished picture, with peaks held safely below clipping.
cd "$(dirname "$0")/build" && ffmpeg -v error -y -i final.mp4 -i audio.wav -map 0:v -map 1:a -c:v copy -af "alimiter=limit=0.72:level=disabled:release=60" -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest f2.mp4 && mv f2.mp4 final.mp4
