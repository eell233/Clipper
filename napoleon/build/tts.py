"""Synthesize narration with Kokoro, sentence by sentence, and record segment timings."""
import json, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

VOICE = sys.argv[1] if len(sys.argv) > 1 else "bm_george"
SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 0.95
OUT = sys.argv[3] if len(sys.argv) > 3 else "build/voice_raw.wav"
PAUSE_SCALE = 0.8

# (display text, spoken text, pause after in seconds, chapter id)
LINES = [
 ("How Napoleon became the man who conquered Europe.", "How Napoleon became the man who conquered Europe.", 0.45, "hook", 1.05),
 ("Corsica, 1769.", "Corsica. Seventeen sixty-nine.", 0.20, "corsica"),
 ("A poor, rocky island France has just taken.", "A poor, rocky island France has just taken.", 0.15, "corsica"),
 ("He is born an outsider.", "He is born an outsider.", 0.40, "corsica"),
 ("At military school in France, they mock his accent.", "At military school in France, they mock his accent.", 0.12, "school"),
 ("They mock his poverty.", "They mock his poverty.", 0.15, "school"),
 ("He says nothing. He studies.", "He says nothing. He studies.", 0.40, "school"),
 ("Toulon, 1793.", "Toulon. Seventeen ninety-three.", 0.15, "toulon"),
 ("Nobody knows his name.", "Nobody knows his name.", 0.12, "toulon"),
 ("He places the guns. The city falls.", "He places the guns. The city falls.", 0.15, "toulon"),
 ("Now they know.", "Now they know.", 0.40, "toulon"),
 ("Italy, 1796.", "Italy. Seventeen ninety-six.", 0.15, "italy"),
 ("His army is starving, outnumbered.", "His army is starving, outnumbered.", 0.12, "italy"),
 ("He beats bigger armies anyway. Again. And again.", "He beats bigger armies anyway. Again. And again!", 0.40, "italy"),
 ("1804. The Pope watches as he crowns himself.", "Eighteen oh four. The Pope watches, as he crowns himself.", 0.15, "emperor"),
 ("Emperor.", "Emperor.", 0.40, "emperor", 0.85),
 ("Austerlitz, 1805.", "Austerlitz. Eighteen oh five.", 0.12, "austerlitz"),
 ("Two empires, crushed in a single day.", "Two empires, crushed in a single day.", 0.45, "austerlitz"),
 ("Then Russia, 1812.", "Then Russia. Eighteen twelve.", 0.12, "russia"),
 ("The winter devours his army.", "The winter devours his army.", 0.20, "russia"),
 ("Exile.", "Exile.", 0.25, "elba", 0.85),
 ("Elba.", "Elba.", 0.45, "elba", 0.9),
 ("But he escapes. 1815.", "But he escapes. Eighteen fifteen.", 0.12, "return"),
 ("They send soldiers to stop him.", "They send soldiers to stop him.", 0.12, "return"),
 ("Not one shot is fired.", "Not one shot is fired.", 0.15, "return"),
 ("France is his again.", "France is his again.", 0.25, "return"),
 ("Return.", "Return.", 0.45, "return", 0.85),
 ("Waterloo. Saint Helena, a speck in the ocean.", "Waterloo. Saint Heleena, a speck in the ocean.", 0.15, "helena"),
 ("But his Code becomes law for millions, and still shapes the world today.", "But his Code becomes law for millions, and still shapes the world today.", 0.30, "legacy"),
 ("Never forget: this is the story of...", "Never forget. This is the story of", 0.0, "legacy"),
]

def trim(x, sr, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0: return x
    a = max(0, idx[0] - int(0.04*sr)); b = min(len(x), idx[-1] + int(0.06*sr))
    return x[a:b]

if __name__ == "__main__":
    k = Kokoro("/opt/kokoro/kokoro-v1.0.onnx", "/opt/kokoro/voices-v1.0.bin")
    parts, segs, t = [], [], 0.0
    sr = 24000
    for line in LINES:
        disp, spoken, pause, chap = line[:4]
        sp_ = line[4] if len(line) > 4 else SPEED
        audio, sr = k.create(spoken, voice=VOICE, speed=sp_, lang="en-gb" if VOICE.startswith("b") else "en-us")
        audio = trim(audio.astype(np.float32), sr)
        d = len(audio)/sr
        segs.append({"text": disp, "chapter": chap, "start": t, "end": t+d})
        parts.append(audio); pause *= PAUSE_SCALE; parts.append(np.zeros(int(pause*sr), np.float32))
        t += d + pause
    y = np.concatenate(parts)
    sf.write(OUT, y, sr)
    json.dump(segs, open(OUT.replace(".wav", "_segs.json"), "w"), indent=1)
    print(VOICE, SPEED, "total %.2fs" % (len(y)/sr))
