#!/bin/bash
# Installs the free image model outside the repo (it is 16 GB, too big for git). Safe to run again.
set -e
H="${MANGA_HOME:-/opt/manga}"; S="$(cd "$(dirname "$0")/.." && pwd)"
[ -f "$H/ready-1" ] && [ -d "$S/node_modules" ] && { echo "manga studio is ready"; exit 0; }
free=$(df -Pk "$(dirname "$H")" | awk 'NR==2{print int($4/1048576)}')
[ "$free" -ge 20 ] || [ -f "$H/ready-1" ] || { echo "needs 20 GB of free disk, found $free GB" >&2; exit 1; }
mkdir -p "$H"
[ -x "$H/venv/bin/python" ] || python3 -m venv "$H/venv"
"$H/venv/bin/pip" install -q --disable-pip-version-check torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
"$H/venv/bin/pip" install -q --disable-pip-version-check diffusers==0.43.0 transformers==5.27.1 accelerate==1.16.0 \
  safetensors==0.8.0 pillow==13.0.0 huggingface_hub==2.8.0
# Official weights, Apache-2.0, pinned to the version that was tested.
HF_HUB_DISABLE_TELEMETRY=1 "$H/venv/bin/python" - "$H/model" <<'P'
import sys
from huggingface_hub import snapshot_download
snapshot_download("black-forest-labs/FLUX.2-klein-4B", revision="e7b7dc27f91deacad38e78976d1f2b499d76a294", local_dir=sys.argv[1],
                  allow_patterns=["model_index.json", "LICENSE.md", "scheduler/*", "text_encoder/*", "tokenizer/*", "transformer/*", "vae/*"])
P
(cd "$S" && npm install --silent --no-audit --no-fund --ignore-scripts)
python3 -c "import PIL" 2>/dev/null || pip install -q --root-user-action=ignore pillow
touch "$H/ready-1"; echo "manga studio is ready"
