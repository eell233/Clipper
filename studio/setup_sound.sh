#!/bin/bash
# Installs the two sound skills at reviewed versions if this machine lacks them (the clipper environment normally has them).
set -u
GH=https://github.com
# Sound skills, pinned to reviewed versions: Real SFX (places sounds) and earshot (makes and checks sounds)
(
  S=~/.claude/skills; T=$(mktemp -d); mkdir -p $S
  pin() { git init -q $T/$2 && git -C $T/$2 fetch -q --depth 1 $GH/$1 $3 && git -C $T/$2 checkout -q FETCH_HEAD; }
  [ -d $S/real-sfx ] || { pin Clipwing/skills c edbefcbc3474869e6cc1e8a7ca583b0efd0dab7e &&
    cp -R $T/c/skills/real-sfx $S/; } || echo "WARN: real-sfx"
  [ -x /usr/local/bin/earshot ] || { pin Leonxlnx/earshot e 613c86743cc912c1dbbbf7a8c54ac472184b5b05 &&
    python3 -m venv /opt/earshot && P=/opt/earshot/bin/pip &&
    $P install -q torch --index-url https://download.pytorch.org/whl/cpu && $P install -q "$T/e[listen]" &&
    cp -R $T/e/skills/earshot $S/ && ln -s /opt/earshot/bin/earshot /usr/local/bin/earshot; } || echo "WARN: earshot"
  rm -rf $T
)
