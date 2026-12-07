"""Shared timeline constants derived from the narration timings."""
import json
FPS = 30
VOICE_OFFSET = 0.06            # narration starts this many seconds into the video
_segs = json.load(open("build/voice_raw_segs.json"))
_voice_end = _segs[-1]["end"] + VOICE_OFFSET
NFRAMES = int(round((_voice_end + 0.16) * FPS))   # small breath before the loop restarts
T = NFRAMES / FPS

def seg_start(text_prefix):
    for s in _segs:
        if s["text"].startswith(text_prefix):
            return s["start"] + VOICE_OFFSET
    raise KeyError(text_prefix)
