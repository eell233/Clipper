---
description: Check and install viral-clipper dependencies (ffmpeg, yt-dlp, Python packages) and create config.yaml, sfx/ and music/
argument-hint: "[--optional]"
allowed-tools: Bash, Read
---

# /clip-setup: dependencies and project scaffolding

Arguments: `$ARGUMENTS`

The pipeline CLI is `bash "${CLAUDE_PLUGIN_ROOT}/scripts/vc.sh"` (below: **VC**).

1. **Check.** Run `VC setup` and read the report. Exit code 0 means everything required is present.

2. **Python packages missing?** Tell the user which packages are missing. Then run `VC setup --install` (add
   `--optional` if the user passed it, to also install mediapipe) with a 600000 ms timeout. This creates a private
   virtualenv at `~/.viral-clipper/venv`, which `vc.sh` uses automatically, so the system Python is left alone.
   If venv creation fails, show the hint it printed (for example `sudo apt install python3-venv`).

3. **ffmpeg missing or incomplete?** Do **not** run sudo or a package manager yourself. Show the install
   command for the user's OS from the report (macOS `brew install ffmpeg`, Debian/Ubuntu `sudo apt install
   ffmpeg`, Windows `winget install Gyan.FFmpeg`). Explain that ffmpeg needs libass, libx264, loudnorm and
   sidechaincompress, which standard builds include.

4. **Scaffold the project.** Run `VC init` in the current directory. It creates `config.yaml` (or
   `viral-clipper.yaml` if an unrelated `config.yaml` already exists), the `sfx/<category>/` folders with a
   README, and `music/`. It never overwrites existing files.

5. **Verify.** Run `VC setup` again and summarise in a few lines:
   - ✓ or ✗ for ffmpeg, yt-dlp, faster-whisper and the other packages
   - the subtitle font that will be used, with the tip about adding a heavier font to `./fonts/` if it is a fallback font
   - that `./sfx/` must be filled with royalty-free sound effects (see `sfx/README.md`); clips render without SFX until it is
   - that the whisper model downloads from huggingface.co on first use (the `small` model is about 500 MB)
   - next step: `/viral-clipper:clip <youtube-url-or-file>`
