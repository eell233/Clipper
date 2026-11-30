#!/bin/sh
# Master with ffmpeg 6: two-pass loudnorm on the WAV alone (-14 LUFS, TP -1.5), verify length, then mux (video copied).
# usage: master6.sh video.mp4 mix.wav out.mp4
set -e
V=$1; A=$2; O=$3; T=$(mktemp -d)
J=$(ffmpeg -hide_banner -nostats -i "$A" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$J" | python3 -c "import sys,json;print(json.load(sys.stdin)['$1'])"; }
ffmpeg -v error -y -i "$A" -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,aresample=48000" -c:a pcm_s24le "$T/norm.wav"
da=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$A"); dn=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$T/norm.wav")
python3 -c "import sys; a,b=$da,$dn; print('audio length in/out', a, b); sys.exit(0 if abs(a-b)<0.05 else 1)"
ffmpeg -v error -y -i "$V" -i "$T/norm.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest "$O"
ffmpeg -hide_banner -nostats -i "$O" -map 0:a -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|Peak:|LRA:)" | tail -3
rm -rf "$T"
