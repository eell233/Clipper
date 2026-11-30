#!/usr/bin/env bash
# End-to-end test: generate a sample video, run the pipeline (heuristic moments, no Claude needed) in all
# three subtitle styles and reframe modes, and verify every output.
#   bash tests/e2e_test.sh [work_dir]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${1:-$(mktemp -d -t vc-e2e-XXXX)}"
VC="bash $ROOT/scripts/vc.sh"
mkdir -p "$WORK" && cd "$WORK"
echo "▶ working in $WORK"

PY="python3"; [[ -x "$HOME/.viral-clipper/venv/bin/python" ]] && PY="$HOME/.viral-clipper/venv/bin/python"
[[ -f media/sample.mp4 ]] || "$PY" "$ROOT/tests/make_sample.py" media

$VC setup >/dev/null || { echo "✗ dependencies missing - run: $VC setup"; exit 1; }
$VC init >/dev/null

# synthetic placeholder SFX + music so the mixer is exercised (test only, not real assets)
mk() { [[ -f "$2" ]] || ffmpeg -y -v error -f lavfi -i "$1" -t "$3" "$2"; }
mk "anoisesrc=color=pink:a=0.8,bandpass=f=1200:w=900,afade=t=in:d=0.25,afade=t=out:st=0.3:d=0.4" sfx/whoosh/test.wav 0.7
mk "sine=f=900,afade=t=out:st=0.02:d=0.1" sfx/pop/test.wav 0.15
mk "sine=f=1760,afade=t=out:st=0.05:d=0.6" sfx/ding/test.wav 0.7
mk "sine=f=55,afade=t=out:st=0.05:d=1.2" sfx/boom/test.wav 1.3
mk "sine=f=220,tremolo=f=2:d=0.5" music/test.mp3 20

$VC prepare media/sample.mp4 --min 12 --max 30 --count 3
$VC select --auto
$VC render --top 3 --style bold
$VC render --ids 1 --style karaoke --force --output output-karaoke
$VC render --ids 2 --style minimal --reframe blur --no-sfx --force --output output-minimal
$VC render --ids 3 --reframe center --force --output output-center

# resume check: a second render must reuse the finished clips
resume_out="$($VC render --top 3 --style bold)"
grep -q "cached - resuming" <<<"$resume_out" && echo "✓ resume works" || { echo "✗ resume did not reuse finished clips"; exit 1; }

fail=0
check() {
  local f="$1"
  for ext in mp4 json txt jpg; do [[ -s "${f%.mp4}.$ext" ]] || { echo "✗ missing ${f%.mp4}.$ext"; fail=1; }; done
  IFS=x read -r w h fps < <(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate -of csv=p=0:s=x "$f")
  [[ "$w" == 1080 && "$h" == 1920 && "$fps" == "30/1" ]] || { echo "✗ $f is ${w}x${h}@${fps}"; fail=1; }
  ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$f" | grep -q aac || { echo "✗ $f: no AAC audio"; fail=1; }
  lufs=$(ffmpeg -hide_banner -nostats -i "$f" -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
  awk -v l="$lufs" 'BEGIN{exit !(l > -15.5 && l < -12.5)}' || { echo "✗ $f loudness $lufs LUFS"; fail=1; }
  echo "  ✓ $(basename "$(dirname "$f")")/$(basename "$f")  ${w}x${h} ${fps}fps  ${lufs} LUFS"
}
for f in output*/*/clip_*.mp4; do check "$f"; done
for d in output*/*/; do [[ -s "$d/index.html" ]] || { echo "✗ no index.html in $d"; fail=1; }; done
[[ $fail == 0 ]] && echo "✓ end-to-end test passed ($WORK)" || { echo "✗ end-to-end test FAILED"; exit 1; }
