"""Voice-over generation with word-level timestamps.

Backend ladder (first that works wins):
  1. ElevenLabs   (ELEVENLABS_API_KEY)   - /with-timestamps character alignment
  2. OpenAI TTS   (OPENAI_API_KEY)       - no timestamps; words spread over detected speech
  3. edge-tts     en-US-AndrewNeural +8% / +2Hz - WordBoundary events
  4. Kokoro-82M   offline neural TTS     - token timestamps from the pipeline

Writes build/voice.wav (48 kHz mono float) and build/words.json.
Run with the TTS venv python (Kokoro needs torch on py<=3.12).
"""
import json, os, re, subprocess, sys, io, base64, tempfile
import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from script import PHRASES, TAIL_GAP, SPEED_MUL, PAUSE_MUL

BUILD = os.path.join(HERE, "..", "build")
os.makedirs(BUILD, exist_ok=True)
SR = 48000
PROXY = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")


def spoken_text(t):
    return t.replace("*", "")


def script_words(t):
    """Words of a phrase -> list of (caption_word, emphasised)."""
    out = []
    for raw in t.split():
        emph = "*" in raw
        w = re.sub(r"[^A-Za-z0-9']", "", raw.replace("*", ""))
        w = w.strip("'") if w not in ("'em",) else w
        if w:
            out.append((w, emph))
    return out


def resample(x, sr_in, sr_out=SR):
    if sr_in == sr_out:
        return x.astype(np.float32)
    n = int(round(len(x) * sr_out / sr_in))
    t_in = np.arange(len(x)) / sr_in
    t_out = np.arange(n) / sr_out
    return np.interp(t_out, t_in, x).astype(np.float32)


def decode_audio(data: bytes):
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
        f.write(data)
        p = f.name
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    os.unlink(p)
    return np.frombuffer(raw, np.float32).copy(), SR


# ----------------------------------------------------------------------------- backends
def tts_elevenlabs(text, speed):
    import requests
    key = os.environ["ELEVENLABS_API_KEY"]
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "TxGEqnHWrfWFTfGW9XjX")  # "Josh"-style expressive male
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps",
                      headers={"xi-api-key": key},
                      json={"text": text, "model_id": "eleven_multilingual_v2",
                            "voice_settings": {"stability": 0.25, "similarity_boost": 0.8, "style": 0.75,
                                               "use_speaker_boost": True, "speed": min(1.2, speed)}},
                      timeout=120)
    r.raise_for_status()
    j = r.json()
    audio, sr = decode_audio(base64.b64decode(j["audio_base64"]))
    al = j["alignment"]
    toks, cur, st = [], "", None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                toks.append((cur, st, last_e))
            cur, st = "", None
        else:
            if st is None:
                st = s
            cur += ch
            last_e = e
    if cur:
        toks.append((cur, st, last_e))
    return audio, sr, toks


def tts_openai(text, speed):
    import requests
    r = requests.post("https://api.openai.com/v1/audio/speech",
                      headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                      json={"model": "gpt-4o-mini-tts", "voice": "ash", "input": text, "speed": speed,
                            "instructions": "A charismatic, high-energy storyteller, like a funny uncle telling a wild "
                                            "story at a cookout. Dramatic pauses, sudden speed-ups, punchy emphasis.",
                            "response_format": "wav"}, timeout=120)
    r.raise_for_status()
    audio, sr = decode_audio(r.content)
    return audio, sr, None  # timestamps estimated later


def tts_edge(text, speed):
    import asyncio, edge_tts
    rate = int(round((speed - 1.0) * 100 + 8))

    async def go():
        c = edge_tts.Communicate(text, "en-US-AndrewNeural", rate=f"{rate:+d}%", pitch="+2Hz",
                                 boundary="WordBoundary", proxy=PROXY)
        buf, toks = bytearray(), []
        async for ch in c.stream():
            if ch["type"] == "audio":
                buf.extend(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                toks.append((ch["text"], s, s + ch["duration"] / 1e7))
        return bytes(buf), toks

    data, toks = asyncio.run(go())
    audio, sr = decode_audio(data)
    return audio, sr, toks


_kpipe = None
KOKORO_VOICE = os.environ.get("KOKORO_VOICE", "am_puck")


def tts_kokoro(text, speed):
    global _kpipe
    from kokoro import KPipeline
    if _kpipe is None:
        _kpipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    audios, toks, off = [], [], 0.0
    for res in _kpipe(text, voice=KOKORO_VOICE, speed=speed, split_pattern=None):
        a = res.audio.numpy() if hasattr(res.audio, "numpy") else np.asarray(res.audio)
        for t in (res.tokens or []):
            toks.append((t.text, None if t.start_ts is None else t.start_ts + off,
                         None if t.end_ts is None else t.end_ts + off))
        audios.append(a)
        off += len(a) / 24000
    return np.concatenate(audios), 24000, toks


BACKENDS = []
if os.environ.get("ELEVENLABS_API_KEY"):
    BACKENDS.append(("elevenlabs", tts_elevenlabs))
if os.environ.get("OPENAI_API_KEY"):
    BACKENDS.append(("openai", tts_openai))
BACKENDS += [("edge-tts (en-US-AndrewNeural)", tts_edge), (f"kokoro ({KOKORO_VOICE})", tts_kokoro)]


# ----------------------------------------------------------------------------- alignment helpers
def speech_bounds(a, sr, thr_db=-38):
    """First/last sample above threshold (20 ms RMS windows)."""
    win = int(sr * 0.02)
    n = len(a) // win
    if n == 0:
        return 0, len(a)
    rms = np.sqrt(np.mean(a[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms / (rms.max() + 1e-9))
    idx = np.where(db > thr_db)[0]
    if len(idx) == 0:
        return 0, len(a)
    return max(0, idx[0] * win - int(0.01 * sr)), min(len(a), (idx[-1] + 1) * win + int(0.03 * sr))


def map_tokens(words, toks, dur):
    """Assign (start,end) to every script word using backend tokens (alnum-greedy match)."""
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    res = [None] * len(words)
    if toks:
        toks = [(norm(t), s, e) for t, s, e in toks if norm(t)]
        ti = 0
        for wi, (w, _) in enumerate(words):
            target, acc, s0, e0 = norm(w), "", None, None
            while ti < len(toks) and len(acc) < len(target):
                t, s, e = toks[ti]
                acc += t
                s0 = s if s0 is None else s0
                e0 = e if e is not None else e0
                ti += 1
            res[wi] = [s0, e0]
    # fill gaps by character-proportional interpolation over the phrase
    total = sum(max(1, len(w)) for w, _ in words)
    acc = 0
    for i, (w, _) in enumerate(words):
        est_s = dur * acc / total
        acc += max(1, len(w))
        est_e = dur * acc / total
        if res[i] is None:
            res[i] = [est_s, est_e]
        if res[i][0] is None:
            res[i][0] = res[i - 1][1] if i else est_s
        if res[i][1] is None:
            res[i][1] = max(res[i][0] + 0.12, est_e)
    for i in range(len(res) - 1):  # monotonic
        res[i][1] = min(res[i][1], max(res[i][0] + 0.05, res[i + 1][0] if res[i + 1][0] else res[i][1]))
    return res


def main():
    last_err = None
    for name, fn in BACKENDS:
        try:
            print("trying", name, flush=True)
            fn("Testing one two.", 1.0)
            backend = (name, fn)
            break
        except Exception as e:  # noqa
            last_err = e
            print("  failed:", repr(e)[:200], flush=True)
    else:
        raise SystemExit(f"no TTS backend available: {last_err}")
    name, fn = backend
    print("USING", name, flush=True)

    out = [np.zeros(int(0.02 * SR), np.float32)]  # 20 ms lead-in (no perceptible silence)
    t = len(out[0]) / SR
    words_out = []
    for pi, (line, text, speed, pause) in enumerate(PHRASES):
        audio, sr, toks = fn(spoken_text(text), speed * SPEED_MUL)
        pause = pause * PAUSE_MUL
        audio = resample(np.asarray(audio, np.float32), sr)
        a0, a1 = speech_bounds(audio, SR)
        seg = audio[a0:a1]
        shift = a0 / SR
        sw = script_words(text)
        if toks:
            toks = [(tx, None if s is None else s - shift, None if e is None else e - shift) for tx, s, e in toks]
        times = map_tokens(sw, toks, len(seg) / SR)
        for (w, emph), (s, e) in zip(sw, times):
            s = min(max(0.0, s), len(seg) / SR)
            e = min(max(s + 0.04, e), len(seg) / SR)
            words_out.append(dict(word=w, start=round(t + s, 3), end=round(t + e, 3), line=line, phrase=pi,
                                  emph=emph))
        # short fades to avoid clicks at phrase joins
        f = min(len(seg) // 4, int(0.006 * SR))
        if f > 0:
            seg[:f] *= np.linspace(0, 1, f)
            seg[-f:] *= np.linspace(1, 0, f)
        out.append(seg)
        t += len(seg) / SR
        if pause > 0:
            out.append(np.zeros(int(pause * SR), np.float32))
            t += pause
        print(f"{pi:2d} {t:6.2f}s  {spoken_text(text)}", flush=True)
    voice = np.concatenate(out)
    end_speech = words_out[-1]["end"]
    total = max(len(voice) / SR, end_speech + TAIL_GAP)
    voice = np.pad(voice, (0, max(0, int(total * SR) - len(voice))))
    sf.write(os.path.join(BUILD, "voice.wav"), voice, SR, subtype="FLOAT")
    json.dump(dict(backend=name, duration=len(voice) / SR, words=words_out),
              open(os.path.join(BUILD, "words.json"), "w"), indent=1)
    print("duration", len(voice) / SR, "words", len(words_out))


if __name__ == "__main__":
    main()
