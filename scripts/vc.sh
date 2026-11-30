#!/usr/bin/env bash
# Wrapper: run the viral-clipper CLI with the best available Python.
#   1. $VIRAL_CLIPPER_PYTHON if set
#   2. the private venv created by `vc.sh setup --install` (~/.viral-clipper/venv)
#   3. python3 / python on PATH
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${VIRAL_CLIPPER_VENV:-$HOME/.viral-clipper/venv}"
if [[ -n "${VIRAL_CLIPPER_PYTHON:-}" ]]; then
  PY="$VIRAL_CLIPPER_PYTHON"
elif [[ -x "$VENV/bin/python" ]]; then
  PY="$VENV/bin/python"
elif [[ -x "$VENV/Scripts/python.exe" ]]; then
  PY="$VENV/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
elif command -v python >/dev/null 2>&1; then
  PY="python"
else
  echo "✗ Python 3.9+ not found. Install Python from https://www.python.org/downloads/ and re-run /viral-clipper:clip-setup" >&2
  exit 127
fi
export PYTHONUNBUFFERED=1
exec "$PY" "$HERE/vc.py" "$@"
