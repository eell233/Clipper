"""Synthesize narration segment by segment, then force-align words with faster-whisper.
Outputs build/narration.wav (48 kHz mono) and build/timeline.json (word-level timestamps).
TTS priority: ElevenLabs -> OpenAI onyx -> edge-tts -> Kokoro (offline). Records which one was used."""
import os, sys, json, re, difflib, asyncio, subprocess
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from script import SHOTS
BUILD = os.path.join(HERE, "build"); os.makedirs(BUILD, exist_ok=True)
SR = 48000
PAUSE_SCALE = 0.85
KOKORO_DIR = os.environ.get("KOKORO_DIR", "/tmp/claude-0/-home-user-Clipper/18661768-fd31-505e-8fb6-bae77e833ad7/scratchpad/tts")

def decode(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).copy()

def tts_eleven(text):
    import requests
    vid = os.environ.get("ELEVEN_VOICE_ID", "pNInz6obpgDQGcFmaJgB")  # Adam: deep, calm
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
        json={"text": text, "model_id": "eleven_multilingual_v2",
              "voice_settings": {"stability": 0.55, "similarity_boost": 0.8, "style": 0.25}}, timeout=60)
    r.raise_for_status(); p = os.path.join(BUILD, "_seg.mp3"); open(p, "wb").write(r.content); return decode(p)

def tts_openai(text):
    import requests
    r = requests.post("https://api.openai.com/v1/audio/speech",
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
        json={"model": "tts-1-hd", "voice": "onyx", "input": text, "speed": 0.95}, timeout=60)
    r.raise_for_status(); p = os.path.join(BUILD, "_seg.mp3"); open(p, "wb").write(r.content); return decode(p)

def tts_edge(text):
    import edge_tts
    p = os.path.join(BUILD, "_seg.mp3")
    async def go():
        await edge_tts.Communicate(text, "en-US-AndrewNeural", rate="-5%",
                                   proxy=os.environ.get("HTTPS_PROXY")).save(p)
    asyncio.run(go()); return decode(p)

_kok = None
def tts_kokoro(text):
    global _kok
    from kokoro_onnx import Kokoro
    if _kok is None:
        k = Kokoro(os.path.join(KOKORO_DIR, "kokoro.onnx"), os.path.join(KOKORO_DIR, "voices.npz"))
        # blend: am_michael (clean, natural) + am_onyx (deep) -> calm, slightly deep male
        style = k.get_voice_style("am_michael") * 0.55 + k.get_voice_style("am_onyx") * 0.45
        _kok = (k, style)
    k, style = _kok
    s, sr = k.create(text, voice=style, speed=0.93, lang="en-us")
    return resample_poly(s.astype(np.float32), SR // 1000 * 1, sr // 1000).astype(np.float32)

def pick_engine():
    cands = []
    if os.environ.get("ELEVENLABS_API_KEY"): cands.append(("ElevenLabs (Adam)", tts_eleven))
    if os.environ.get("OPENAI_API_KEY"): cands.append(("OpenAI TTS onyx", tts_openai))
    cands.append(("edge-tts en-US-AndrewNeural -5%", tts_edge))
    cands.append(("Kokoro-82M offline (am_michael+am_onyx blend, speed 0.93)", tts_kokoro))
    for name, fn in cands:
        try:
            a = fn("Test.")
            if len(a) > SR * 0.2: print("TTS engine:", name); return name, fn
        except Exception as e:
            print(f"  {name} unavailable: {type(e).__name__}: {str(e)[:100]}")
    raise SystemExit("no TTS")

def trim(a, thr=0.008):
    nz = np.where(np.abs(a) > thr)[0]
    if not len(nz): return a
    s = max(0, nz[0] - int(0.015 * SR)); e = min(len(a), nz[-1] + int(0.04 * SR))
    a = a[s:e].copy(); f = int(0.005 * SR); a[:f] *= np.linspace(0, 1, f); a[-f:] *= np.linspace(1, 0, f)
    return a

def norm(w): return re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))

def main():
    name, fn = pick_engine()
    from faster_whisper import WhisperModel
    wm = WhisperModel("small.en", device="cpu", compute_type="int8")
    audio = []; t = 0.0; words = []; segs = []; shots = []
    for si, (shot, lines) in enumerate(SHOTS):
        shot_start = t
        for li, (text, pause) in enumerate(lines):
            a = trim(fn(text)); dur = len(a) / SR
            # align
            res, _ = wm.transcribe(resample_poly(a, 1, 3).astype(np.float32), language="en", word_timestamps=True, initial_prompt=text, beam_size=5)
            rec = [w for s in res for w in (s.words or [])]
            script_words = text.split()
            sw = [norm(w) for w in script_words]; rw = [norm(w.word) for w in rec]
            times = [None] * len(sw)
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sw, rw).get_opcodes():
                if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                    for k in range(i2 - i1): times[i1 + k] = (rec[j1 + k].start, rec[j1 + k].end)
            # fill gaps by character-proportional interpolation
            i = 0
            while i < len(times):
                if times[i] is None:
                    j = i
                    while j < len(times) and times[j] is None: j += 1
                    a0 = times[i - 1][1] if i > 0 else 0.0
                    b0 = times[j][0] if j < len(times) else dur
                    L = [len(sw[k]) + 1 for k in range(i, j)]; c = a0
                    for k, l in zip(range(i, j), L):
                        d = (b0 - a0) * l / sum(L); times[k] = (c, c + d); c += d
                    i = j
                else: i += 1
            for w, (ws, we) in zip(script_words, times):
                words.append({"w": w, "start": round(t + min(dur, max(0, ws)), 3), "end": round(t + min(dur, max(ws, we)), 3),
                              "shot": shot, "seg": len(segs)})
            segs.append({"text": text, "start": round(t, 3), "end": round(t + dur, 3), "shot": shot})
            audio.append(a); pause *= PAUSE_SCALE
            audio.append(np.zeros(int(pause * SR), np.float32))
            t += dur + pause
        shots.append({"name": shot, "start": round(shot_start, 3), "end": round(t, 3)})
    y = np.concatenate(audio)
    sf.write(os.path.join(BUILD, "narration.wav"), y, SR)
    json.dump({"engine": name, "duration": len(y) / SR, "shots": shots, "segments": segs, "words": words},
              open(os.path.join(BUILD, "timeline.json"), "w"), indent=1)
    print(f"duration {len(y)/SR:.2f}s, {len(words)} words")
    for s in shots: print(f"  {s['name']:11s} {s['start']:6.2f} - {s['end']:6.2f}")

if __name__ == "__main__": main()
