"""Voiceover (ElevenLabs, else edge-tts), lo-fi loop, SFX, and the final mix.

ElevenLabs is used when the API answers (a key in ELEVENLABS_API_KEY, or one injected by the
environment's proxy); otherwise edge-tts with a young casual male voice.
"""
import asyncio
import base64
import json
import os
import subprocess
import sys

import numpy as np
import requests

from timeline import BUILD, DUR, FACE_BACK, SCENES, SCRIPT, Timeline, scene_text

SR = 44100
N = int(DUR * SR)
EL_VOICE_NAME_PREFS = ["Liam", "Will", "Chris", "Charlie", "Eric"]
VOICE_PITCH_SEMI = 3.0  # extra pitch lift after TTS (duration and formants preserved)
MUSIC = "phonk"  # "phonk" (trending meme style) or "lofi"
EDGE_VOICE = "en-US-AndrewMultilingualNeural"
# per-sentence delivery for edge-tts: energetic by default, extra lift on punchlines,
# hushed in the silent test so "rizz" lands
EDGE_BASE = ("+22%", "+20Hz")
EDGE_PUNCH = ("+26%", "+30Hz")
EDGE_HUSH = ("+8%", "+8Hz")
PUNCH = {"s1", "s2c", "s2e", "s2f", "s3d", "s3f", "s4b", "s4c", "s4d", "s5d", "s5e", "s6b"}
HUSH = {"s5b", "s5c"}


# ------------------------------------------------------------------ helpers
def read_wav_any(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav(path, x, ch=1):
    data = np.clip(x, -1, 1).astype(np.float32)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-i", "-",
                    "-c:a", "pcm_s16le", path], input=data.tobytes(), check=True)


def pitch_up(x, semis):
    if not semis:
        return x
    r = 2 ** (semis / 12)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                          "-filter:a", f"rubberband=pitch={r:.5f}:formant=preserved:transients=crisp",
                          "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True,
                         check=True).stdout
    y = np.frombuffer(raw, dtype=np.float32).copy()
    return y[:len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))


def atempo(x, factor):
    if abs(factor - 1) < 1e-3:
        return x
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-",
                          "-filter:a", f"atempo={factor:.4f}", "-f", "f32le", "-"],
                         input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


# ------------------------------------------------------------------ TTS
def el_headers():
    return {"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")}


def elevenlabs_ok():
    try:
        r = requests.get("https://api.elevenlabs.io/v1/user", headers=el_headers(), timeout=20)
        return r.status_code == 200
    except Exception:
        return False


def el_pick_voice():
    r = requests.get("https://api.elevenlabs.io/v1/voices", headers=el_headers(), timeout=30)
    r.raise_for_status()
    voices = r.json()["voices"]
    for pref in EL_VOICE_NAME_PREFS:
        for v in voices:
            if v["name"].split()[0].lower() == pref.lower():
                return v["voice_id"], v["name"]
    for v in voices:
        lab = v.get("labels") or {}
        if lab.get("gender") == "male" and lab.get("age") in ("young", "middle_aged", "middle aged"):
            return v["voice_id"], v["name"]
    return voices[0]["voice_id"], voices[0]["name"]


def el_scene(text, prev, nxt, voice_id, out_mp3):
    body = {"text": text, "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.38, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True,
                               "speed": 1.08}}
    if prev:
        body["previous_text"] = prev
    if nxt:
        body["next_text"] = nxt
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
                      "?output_format=mp3_44100_128", headers=el_headers(), json=body, timeout=120)
    r.raise_for_status()
    j = r.json()
    with open(out_mp3, "wb") as f:
        f.write(base64.b64decode(j["audio_base64"]))
    al = j["alignment"]
    chars, cs, ce = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, s0, e0 = [], "", None, None
    for ch, a, b in zip(chars, cs, ce):
        if ch.isspace():
            if cur:
                words.append({"w": cur, "s": s0, "e": e0})
            cur, s0 = "", None
            continue
        if s0 is None:
            s0 = a
        cur += ch
        e0 = b
    if cur:
        words.append({"w": cur, "s": s0, "e": e0})
    return words


async def _edge_sentence(text, rate, pitch, out_mp3):
    import edge_tts
    com = edge_tts.Communicate(text, EDGE_VOICE, rate=rate, pitch=pitch, boundary="WordBoundary",
                               proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"))
    words = []
    with open(out_mp3, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append({"w": ch["text"], "s": s, "e": s + ch["duration"] / 1e7})
    return words


def edge_scene(sc, out_prefix):
    """Record each sentence separately with its own delivery, then join them (0.3 s apart)."""
    parts, words, cur = [], [], 0.0
    for s_, sid, text in SCRIPT:
        if s_ != sc:
            continue
        rate, pitch = EDGE_PUNCH if sid in PUNCH else EDGE_HUSH if sid in HUSH else EDGE_BASE
        mp3 = f"{out_prefix}_{sid}.mp3"
        import time
        cache = mp3 + ".json"
        key = f"{EDGE_VOICE}|{rate}|{pitch}|{text}"
        if os.path.exists(cache) and os.path.exists(mp3):
            with open(cache) as f:
                c = json.load(f)
            if c.get("key") == key:
                a = read_wav_any(mp3)
                words += [{"w": w["w"], "s": w["s"] + cur, "e": w["e"] + cur} for w in align_tokens(c["words"], text)]
                parts += [a, np.zeros(int(0.3 * SR), np.float32)]
                cur += len(a) / SR + 0.3
                continue
        for attempt in range(6):
            try:
                ws = asyncio.run(_edge_sentence(text, rate, pitch, mp3))
                break
            except Exception as e:  # transient service drops / rate limits
                print(f"  retry {sid} ({type(e).__name__})", flush=True)
                time.sleep(3 * (attempt + 1))
        else:
            raise RuntimeError(f"edge-tts failed for {sid}")
        time.sleep(0.8)
        with open(cache, "w") as f:
            json.dump({"key": key, "words": ws}, f)
        a = read_wav_any(mp3)
        ws = align_tokens(ws, text)
        words += [{"w": w["w"], "s": w["s"] + cur, "e": w["e"] + cur} for w in ws]
        parts += [a, np.zeros(int(0.3 * SR), np.float32)]
        cur += len(a) / SR + 0.3
    return np.concatenate(parts), words


def align_tokens(words, text):
    """Map TTS word events back onto the script tokens (keeps punctuation for captions/splitting)."""
    toks = text.split()
    if len(words) == len(toks):
        return [{"w": t, "s": w["s"], "e": w["e"]} for t, w in zip(toks, words)]
    # fallback: proportional mapping by character offset
    out = []
    total = sum(len(t) for t in toks)
    t0, t1 = words[0]["s"], words[-1]["e"]
    acc = 0
    for t in toks:
        a = t0 + (t1 - t0) * acc / total
        acc += len(t)
        b = t0 + (t1 - t0) * acc / total
        out.append({"w": t, "s": a, "e": b})
    return out


def tts_all(engine):
    os.makedirs(BUILD, exist_ok=True)
    scenes = sorted(SCENES)
    res = {}
    voice_label = EDGE_VOICE
    if engine == "elevenlabs":
        vid, vname = el_pick_voice()
        voice_label = f"ElevenLabs: {vname}"
    for i, sc in enumerate(scenes):
        text = scene_text(sc)
        mp3 = os.path.join(BUILD, f"vo_scene{sc}.mp3")
        if engine == "elevenlabs":
            prev = scene_text(scenes[i - 1]) if i > 0 else scene_text(scenes[-1])   # loop context
            nxt = scene_text(scenes[i + 1]) if i + 1 < len(scenes) else scene_text(scenes[0])
            words = el_scene(text, prev, nxt, vid, mp3)
        else:
            audio, words = edge_scene(sc, os.path.join(BUILD, f"vo_scene{sc}"))
            res[sc] = {"audio": pitch_up(audio, VOICE_PITCH_SEMI), "words": words}
            print(f"scene {sc}: {len(audio) / SR:.2f}s, {len(words)} words", flush=True)
            continue
        res[sc] = {"audio": read_wav_any(mp3), "words": align_tokens(words, text)}
        print(f"scene {sc}: {len(res[sc]['audio']) / SR:.2f}s, {len(words)} words", flush=True)
    return res, voice_label


# ------------------------------------------------------------------ layout
def layout(res):
    """Split each scene's take into sentences and spread them over the scene window."""
    voice = np.zeros(N, np.float32)
    sentences = []
    for sc in sorted(SCENES):
        a, b = SCENES[sc]
        audio, words = res[sc]["audio"], res[sc]["words"]
        items = [(sid, t) for s, sid, t in SCRIPT if s == sc]
        # cut points per sentence from word timings
        segs, wi = [], 0
        for sid, t in items:
            n = len(t.split())
            ws = words[wi:wi + n]
            wi += n
            segs.append((sid, t, ws))
        clips = []
        for k, (sid, t, ws) in enumerate(segs):
            s0 = max(0.0, ws[0]["s"] - 0.04)
            nxt = segs[k + 1][2][0]["s"] if k + 1 < len(segs) else len(audio) / SR
            e0 = min(ws[-1]["e"] + 0.12, (ws[-1]["e"] + nxt) / 2 if k + 1 < len(segs) else len(audio) / SR)
            clip = audio[int(s0 * SR):int(e0 * SR)].copy()
            fade = int(0.012 * SR)
            clip[:fade] *= np.linspace(0, 1, fade)
            clip[-fade:] *= np.linspace(1, 0, fade)
            rel = [{"w": w["w"], "s": w["s"] - s0, "e": w["e"] - s0} for w in ws]
            # snap word times to the real speech onset of this clip (TTS word offsets can drift)
            hop = int(0.005 * SR)
            r = np.sqrt(np.convolve(clip ** 2, np.ones(hop) / hop, "same"))
            above = np.nonzero(r > 0.08 * r.max())[0]
            if len(above):
                delta = above[0] / SR - rel[0]["s"]
                if abs(delta) < 0.3:
                    rel = [{"w": w["w"], "s": max(0.0, w["s"] + delta), "e": w["e"] + delta} for w in rel]
            clips.append([sid, t, clip, rel])
        speech = sum(len(c[2]) for c in clips) / SR
        lead = 0.0 if sc == 1 else 0.35
        tail = 0.0 if sc == 6 else 0.3
        avail = (b - a) - lead - tail
        min_gap = 0.12
        need = speech + min_gap * (len(clips) - 1)
        factor = 1.0
        if need > avail:
            factor = min(1.25, need / avail)
            for c in clips:
                c[2] = atempo(c[2], factor)
                c[3] = [{"w": w["w"], "s": w["s"] / factor, "e": w["e"] / factor} for w in c[3]]
            speech = sum(len(c[2]) for c in clips) / SR
        max_gap = 1.1 if sc == 5 else 0.7  # long pauses only for the silent-test gag
        gap = max(min_gap, min(max_gap, (avail - speech) / max(1, len(clips) - 1)))
        total = speech + gap * (len(clips) - 1)
        if sc == 6:
            cur = b - 0.02 - total          # last line ends right at the loop point
        elif sc == 1:
            cur = a                        # first word starts on frame 0
        else:
            cur = a + lead + max(0.0, (avail - total)) * 0.35
        for sid, t, clip, rel in clips:
            i0 = int(cur * SR)
            seg = clip[:max(0, N - i0)]
            voice[i0:i0 + len(seg)] += seg
            ws = [{"w": w["w"], "s": cur + w["s"], "e": cur + w["e"]} for w in rel]
            sentences.append({"id": sid, "scene": sc, "text": t, "start": ws[0]["s"], "end": ws[-1]["e"], "words": ws})
            cur += len(clip) / SR + gap
        print(f"scene {sc}: speech {speech:.2f}s in {b - a:.2f}s window, tempo x{factor:.2f}, gap {gap:.2f}s")
    voice /= max(1e-6, np.abs(voice).max()) / 0.89
    return voice, {"sentences": sentences}


# ------------------------------------------------------------------ synthesis
rng = np.random.default_rng(7)


def add_circ(buf, x, t):
    """Add x at time t, wrapping around the end so the loop is seamless."""
    i0 = int(round(t * SR)) % N
    n = len(x)
    end = i0 + n
    if end <= N:
        buf[i0:end] += x
    else:
        k = N - i0
        buf[i0:] += x[:k]
        buf[:n - k] += x[k:]


def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)


def hp(x, fc):
    return x - onepole_lp(x, fc)


def env(n, a=0.005, d=0.3):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
    return e


def midi(m):
    return 440 * 2 ** ((m - 69) / 12)


def ep_note(f, dur, vel=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    trem = 1 + 0.15 * np.sin(2 * np.pi * 4.2 * t)
    x = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t + 0.3) * np.exp(-t / 0.4)
         + 0.12 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t / 0.2))
    return (x * env(n, 0.008, 1.4) * trem * vel).astype(np.float32)


def kick():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 45 + 85 * np.exp(-t / 0.04)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t / 0.18) * 0.9).astype(np.float32)


def snare():
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    nz = hp(rng.standard_normal(n), 900) * np.exp(-t / 0.09) * 0.35
    tone = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05) * 0.3
    return onepole_lp(nz + tone, 5000).astype(np.float32)


def hat(open_=False):
    n = int((0.18 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    return (hp(rng.standard_normal(n), 7000) * np.exp(-t / (0.06 if open_ else 0.015)) * 0.18).astype(np.float32)


def lofi_loop():
    """80 BPM, 20 bars = exactly 60 s, so the beat loops seamlessly."""
    bpm = 80
    beat = 60 / bpm
    bar = 4 * beat
    m = np.zeros(N, np.float32)
    chords = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]  # Fmaj7 Em7 Dm7 Cmaj7
    roots = [41, 40, 38, 36]
    K, S = kick(), snare()
    for b in range(20):
        t0 = b * bar
        ch = chords[b % 4]
        for j, note in enumerate(ch):
            add_circ(m, ep_note(midi(note), bar * 0.95, 0.07), t0 + j * 0.012)
            add_circ(m, ep_note(midi(note + 12 if j == 3 else note), beat * 1.2, 0.04), t0 + 2.5 * beat + j * 0.01)
        n = int(beat * 1.8 * SR)
        tt = np.arange(n) / SR
        bass = np.sin(2 * np.pi * midi(roots[b % 4]) * tt) * env(n, 0.01, 0.6) * 0.32
        add_circ(m, bass.astype(np.float32), t0)
        add_circ(m, (bass * 0.8).astype(np.float32), t0 + 2.5 * beat)
        for kb in (0, 1.75, 2.5):
            add_circ(m, K * 0.8, t0 + kb * beat)
        for sb in (1, 3):
            add_circ(m, S, t0 + sb * beat + 0.012)
        for h in range(8):
            sw = 0.04 if h % 2 else 0.0  # swing
            add_circ(m, hat(open_=(h == 7)) * (1.0 if h % 2 == 0 else 0.6), t0 + h * beat / 2 + sw)
    # vinyl hiss + crackle (generated circularly by construction: it's stationary noise)
    hiss = onepole_lp(rng.standard_normal(N), 3000) * 0.006
    crack = np.zeros(N)
    idx = rng.integers(0, N, 900)
    crack[idx] = rng.uniform(-0.25, 0.25, 900)
    crack = onepole_lp(crack, 4000)
    m = onepole_lp(m, 6500) + hiss + crack
    return (m / np.abs(m).max() * 0.9).astype(np.float32)



def cowbell(semi, dur=0.32, vel=1.0):
    """TR-808-style cowbell: two detuned square waves through a band-pass, pitched by `semi`."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    r = 2 ** (semi / 12)
    sq = np.sign(np.sin(2 * np.pi * 587 * r * t)) + np.sign(np.sin(2 * np.pi * 845 * r * t))
    x = onepole_lp(hp(sq, 500 * r), 2600 * r)
    e = 0.65 * np.exp(-t / 0.025) + 0.35 * np.exp(-t / 0.16)
    return (x * e * 0.22 * vel).astype(np.float32)


def bass808(f_from, f_to, dur, vel=1.0):
    """Long distorted 808 with a pitch glide (the phonk 'slide')."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    glide = np.clip(t / 0.09, 0, 1)
    f = f_from + (f_to - f_from) * glide
    f = f + 70 * np.exp(-t / 0.018)  # click/punch at the start
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    e = np.minimum(1, t / 0.003) * np.exp(-t / (dur * 0.9)) * np.minimum(1, (dur - t) / 0.03)
    return (np.tanh(x * e * 3.2) * 0.55 * vel).astype(np.float32)


def clap():
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    nz = hp(rng.standard_normal(n), 1200)
    e = np.zeros(n)
    for k, off in enumerate((0.0, 0.011, 0.022)):  # the classic multi-hit clap
        i = int(off * SR)
        e[i:] += np.exp(-(t[:n - i]) / (0.012 if k < 2 else 0.12)) * (0.7 if k < 2 else 1.0)
    return onepole_lp(nz * e * 0.32, 6000).astype(np.float32)


def phonk_loop():
    """Original drift-phonk beat: 128 BPM, 32 bars = exactly 60 s, so it loops seamlessly."""
    bpm = 128
    beat = 60 / bpm
    st = beat / 4
    bar = 4 * beat
    m = np.zeros(N, np.float32)
    # F minor; 808 roots per 2-bar phrase: F, Db, Eb, C
    roots = [43.65, 34.65, 38.89, 32.70]
    root_semi = [0, -4, -2, -5]
    # cowbell riff (16th steps -> semitone), two alternating bars; original melody
    riffA = {0: 0, 3: 0, 6: 3, 8: 5, 10: 3, 11: 0, 14: -2}
    riffB = {0: 0, 3: 0, 6: 3, 8: 7, 10: 5, 12: 3, 14: 5, 15: 3}
    C = clap()
    for b in range(32):
        t0 = b * bar
        ph = (b // 2) % 4
        riff = riffA if b % 2 == 0 else riffB
        for k, semi in riff.items():
            sm = semi + (root_semi[ph] if semi in (0, 3) else 0) * 0  # keep the hook constant
            add_circ(m, cowbell(sm, vel=1.0 if k in (0, 8) else 0.8), t0 + k * st)
        # 808 pattern with slides
        f = roots[ph]
        kicks = [(0, 6, f, f), (10, 4, f * 1.5, f), (14, 2, f, f * 1.19)] if b % 2 == 0 else \
                [(0, 7, f, f), (7, 3, f, f), (10, 6, f * 1.19, f)]
        for step, length, fa, fb in kicks:
            add_circ(m, bass808(fa, fb, length * st, 1.0), t0 + step * st)
        # half-time clap on beat 3
        add_circ(m, C * 0.5, t0 + 8 * st)
        # trap hats: 8ths, with 16th/32nd rolls at the end of every second bar
        for h in range(16):
            if h % 2 == 0:
                add_circ(m, hat() * (1.0 if h % 4 == 0 else 0.7), t0 + h * st)
        if b % 2 == 1:
            for r in range(8):
                add_circ(m, hat() * (0.45 + 0.07 * r), t0 + 12 * st + r * st / 2)
        if b % 8 == 7:
            add_circ(m, hat(open_=True) * 1.2, t0 + 15 * st)
    hiss = onepole_lp(rng.standard_normal(N), 4000) * 0.004
    m = np.tanh((m + hiss) * 1.4)
    return (m / np.abs(m).max() * 0.9).astype(np.float32)

def whoosh(d=0.38):
    n = int(d * SR)
    t = np.arange(n) / SR
    nz = rng.standard_normal(n)
    out = np.zeros(n)
    # sweep a low-pass upward in blocks
    blk = 512
    for i in range(0, n, blk):
        fc = 300 + 5000 * (i / n) ** 1.5
        out[i:i + blk] = onepole_lp(nz[i:i + blk], fc)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return (out * e * 0.9).astype(np.float32)


def pop():
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    f = 900 * np.exp(-t / 0.03) + 250
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03) * 0.6).astype(np.float32)


def boom():
    n = int(0.8 * SR)
    t = np.arange(n) / SR
    f = 38 + 120 * np.exp(-t / 0.06)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.35)
    nz = onepole_lp(rng.standard_normal(n), 1200) * np.exp(-t / 0.08) * 0.6
    return ((body + nz) * 0.9).astype(np.float32)


def bell(d=2.0):
    n = int(d * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1250, 1), (2680, 0.5), (3900, 0.3), (5400, 0.15)))
    am = 0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 24 * t))  # electric school bell rattle
    return (x * am * np.minimum(1, (d - t) / 0.2) * 0.25).astype(np.float32)


def tick():
    out = np.zeros(int(0.5 * SR), np.float32)
    for k, (tt, a) in enumerate(((0, 1), (0.16, 0.5), (0.27, 0.25))):
        n = int(0.03 * SR)
        tm = np.arange(n) / SR
        c = (np.sin(2 * np.pi * 2400 * tm) + hp(rng.standard_normal(n), 3000)) * np.exp(-tm / 0.006) * a * 0.5
        i = int(tt * SR)
        out[i:i + n] += c.astype(np.float32)
    return out


def crickets(d=1.6):
    n = int(d * SR)
    t = np.arange(n) / SR
    gate = (np.sin(2 * np.pi * 30 * t) > 0) * (np.sin(2 * np.pi * 1.6 * t) > 0.2)
    return (np.sin(2 * np.pi * 4600 * t) * gate * 0.12 * np.minimum(1, (d - t) / 0.2)).astype(np.float32)


MAJOR = {"walk_in", "project_wide", "lunch1", "test_wide", "bell", "face_loop"}


def sfx_track(tl):
    s = np.zeros(N, np.float32)
    for sh in tl.shots:
        name, t0 = sh["name"], sh["t0"]
        if name == "face_hook":
            continue
        if name in MAJOR:
            add_circ(s, whoosh() * 0.55, t0 - 0.22)
        elif name not in ("pencil", "test_rows", "teacher_down"):  # keep the test scene quiet
            add_circ(s, pop() * 0.45, t0)
        if name == "skibidi":
            add_circ(s, boom() * 0.35, tl.word_t("s2c", "skibidi"))
        if name == "crickets":
            add_circ(s, crickets(min(1.8, sh["t1"] - t0)), t0 + 0.2)
        if name == "pencil":
            add_circ(s, tick() * 0.8, t0 + 0.75)
        if name == "sigma":
            add_circ(s, boom() * 0.45, tl.word_t("s3d", "sigma"))
        if name in ("lunch2", "lunch3"):
            add_circ(s, boom() * 0.25, t0)
        if name == "bell":
            add_circ(s, bell(min(2.2, sh["t1"] - t0 + 0.2)) * 0.7, t0)
        if name == "rizz":
            add_circ(s, pop() * 0.6, tl.word_t("s5d", "rizz"))
    add_circ(s, boom() * 0.6, 0.15)  # POV slam
    return s


def music_gain(tl):
    """Quiet bed; drops out for the silent test (comedic), and is back to its start level by the loop point."""
    g = np.full(N, 0.16, np.float32)
    def seg(t0, t1, v):
        g[int(t0 * SR):int(t1 * SR)] = v
    seg(tl.st("s5b") - 0.1, tl.shot_at(tl.st("s5d"))["t0"] + 0.05, 0.015)   # "total silence"
    seg(tl.st("s5d") - 0.1, tl.st("s5e"), 0.05)
    # smooth (circular) so there are no clicks and the level at the end equals the start
    k = int(0.25 * SR)
    ker = np.ones(k) / k
    gg = np.concatenate([g[-k:], g, g[:k]])
    sm = np.convolve(gg, ker, mode="same")[k:-k]
    return sm.astype(np.float32)


def mix(voice, tl):
    music = phonk_loop() if MUSIC == "phonk" else lofi_loop()
    sfx = sfx_track(tl)
    g = music_gain(tl)
    # light ducking under the voice: a fixed amount so the bed level stays steady
    venv = np.convolve(np.abs(voice), np.ones(int(0.15 * SR)) / int(0.15 * SR), mode="same")
    duck = 1 - 0.35 * np.clip(venv / 0.05, 0, 1)
    duck = np.convolve(np.concatenate([duck[-4410:], duck, duck[:4410]]), np.ones(4410) / 4410, "same")[4410:-4410]
    np.save(os.path.join(BUILD, "music_gain.npy"), (g * duck).astype(np.float32))
    out = voice * 1.0 + music * g * duck + sfx * 0.7
    out = np.tanh(out * 1.1) / np.tanh(1.1)
    return (out / np.abs(out).max() * 0.93).astype(np.float32), music * g * duck


def main(engine=None):
    os.makedirs(BUILD, exist_ok=True)
    if engine is None:
        engine = "elevenlabs" if elevenlabs_ok() else "edge"
    print("TTS engine:", engine)
    res, voice_label = tts_all(engine)
    voice, timing = layout(res)
    timing["voice"] = voice_label
    with open(os.path.join(BUILD, "timing.json"), "w") as f:
        json.dump(timing, f, indent=1)
    write_wav(os.path.join(BUILD, "voice.wav"), voice)
    tl = Timeline(timing)
    final, bed = mix(voice, tl)
    write_wav(os.path.join(BUILD, "mix.wav"), final)
    write_wav(os.path.join(BUILD, "music_bed.wav"), bed)
    print("wrote mix.wav; voice:", voice_label)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
