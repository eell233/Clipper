#!/bin/bash
# Installs the free yt-* writing skills (pedrambuilds/youtube-agent-skill, one fixed version) if they are missing. Safe to run again.
set -e
S="${HOME}/.claude/skills"; C=81ff0e012a2375c3edb882eb546e4f2f8bd9b289
[ -f "$S/yt-shorts/shorts.py" ] && [ -f "$S/yt-hook/SKILL.md" ] && { echo "writing skills: ready"; exit 0; }
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
git init -q "$T"; git -C "$T" fetch -q --depth 1 https://github.com/pedrambuilds/youtube-agent-skill "$C"; git -C "$T" checkout -q FETCH_HEAD
mkdir -p "$S"; cp -R "$T"/skills/yt-* "$S/"; echo "writing skills: installed"
