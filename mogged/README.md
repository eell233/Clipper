# MOGGED (loop)

60 s vertical (1080x1920, 30 fps) seamless-loop storytime short. Every frame is drawn in code (pycairo).

Rebuild (audio is cached in `audio/`, so no credits are spent):

    python prep_audio.py      # trim / tempo / pitch the cached ElevenLabs clips -> build/, lip-sync envelopes
    python render.py          # 1800 frames -> lossless chunks (multiprocessing)
    python mix.py             # circular mix, -14 LUFS / -1 dBTP
    ffmpeg -f concat -safe 0 -i build/chunks.txt -i build/mix.wav -map 0:v -map 1:a \
      -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -r 30 -movflags +faststart \
      -c:a aac -b:a 256k -t 60 mogged_loop.mp4

`python testframes.py OUT_DIR t1 t2 ...` renders single frames plus a contact sheet.

Files: `toon.py` (drawing kit + characters), `timeline.py` (voice/SFX placement, captions, lip-sync),
`scenes.py` (one function per segment + overlays), `render.py`, `mix.py`.
