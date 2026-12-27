#!/bin/bash
# Runs the manga studio. See ../SKILL.md.
S="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$S/node_modules" ] || (cd "$S" && npm install --silent --no-audit --no-fund --ignore-scripts) || exit 1
"$S/node_modules/.bin/tsx" "$S/scripts/manga.ts" "$@" || exit $?
# Stack finished webtoon panels into phone-width strips (webtoon-manga-claude, MIT).
if [ "$1" = webtoon ]; then
  python3 "$S/../webtoon-manga-claude/scripts/stack_strips.py" --gap 0 --width 1080 --max-height 12000 --out "$2/out/strips" $(ls -v "$2"/out/panels/*.png)
fi
