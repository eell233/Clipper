"""Voiceover synthesis with Piper (neural TTS) + word timings taken from the model's
own phoneme/sample alignments (not guessed).

Output: build/voice_<scene>.wav (48 kHz mono float, pitch-lowered) and build/words.json
"""
import json, os, re, subprocess, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
VOICE = os.environ.get("KV_VOICE", "/home/user/voices/en_US-kusal-medium.onnx")
PITCH = float(os.environ.get("KV_PITCH", "1.0"))     # 1.0 = natural pitch (no shifting artifacts)
LENGTH_SCALE = float(os.environ.get("KV_LEN", "1.08"))  # slightly unhurried, smoother delivery
SR_OUT = 48000

# Scene scripts (verbatim from the brief). Each entry: list of sentences.
SCRIPT = {
    "hook": ["K-1 or Muay Thai?", "Same kick...", "totally different weapon."],
    "muay": ["The Muay Thai roundhouse swings through like a baseball bat.",
             "The fighter rises up on the ball of the foot, turns the hips all the way over, and swings the arm down for power.",
             "It hits with the shin, not the foot, and it doesn't stop at the target.",
             "It cuts right through it."],
    "k1": ["The K-1 kick is built for speed.",
           "It usually comes at the end of a punch combination, fast and snappy, so the opponent is still busy covering up from the punches.",
           "Less windup, quicker recovery, back to guard."],
    "why": ["Why the difference?", "Rules.",
            "In K-1, clinching is limited and the fights reward constant pressure and combinations.",
            "In Muay Thai, fighters can clinch, knee, and elbow, so every strike is chosen carefully and built for damage."],
    "strength": ["Muay Thai's kick: massive power.",
                 "It hurts the arms, the ribs, and the legs, even through a block.",
                 "K-1's kick: speed and surprise.",
                 "It's hard to see coming when it's hidden in a combination."],
    "weak": ["But every weapon has a cost.",
             "The big Muay Thai kick commits the whole body.",
             "If it's read, it can be caught, countered, or the kicker can get swept.",
             "The faster K-1 kick carries less power per strike, and a well-timed shin check can stop it cold."],
    "loop": ["So next time you see a fighter throw a kick, ask yourself..."],
}
ORDER = ["hook", "muay", "k1", "why", "strength", "weak", "loop"]

# Pause inserted after a sentence (seconds), by its final punctuation
PAUSE = {"...": 0.22, "?": 0.16, ".": 0.10, ":": 0.10}


import difflib
PUNCT = set(",.;:!?…\"-—()")


def word_phonemes(voice, word):
    clean = re.sub(r"[^\w'\-]", "", word)
    return [p for s in voice.phonemize(clean) for p in s if p != " " and p not in PUNCT]


def synth_sentence(voice, text, cfg):
    """Return audio (float32 @ voice sr) and [(word, start_s, end_s)] for one sentence.
    Word times come from Piper's per-phoneme sample counts; phonemes are assigned to
    words by aligning the per-word phonemization against the sentence phonemes."""
    words = text.split()
    sr = voice.config.sample_rate
    audio_parts, seq, t0 = [], [], 0
    for ch in voice.synthesize(text, cfg, include_alignments=True):
        assert ch.phoneme_alignments, "no alignments"
        pos = t0
        for a in ch.phoneme_alignments:
            n = int(a.num_samples)
            if a.phoneme not in ("^", "$", " ") and a.phoneme not in PUNCT:
                seq.append((a.phoneme, pos, pos + n))
            pos += n
        audio_parts.append(ch.audio_float_array)
        t0 = pos
    flat, lab = [], []
    for i, w in enumerate(words):
        ph = word_phonemes(voice, w)
        flat += ph; lab += [i] * len(ph)
    sm = difflib.SequenceMatcher(None, [s[0] for s in seq], flat, autojunk=False)
    owner = [None] * len(seq)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            owner[a + k] = lab[b + k]
    # fill unmatched phonemes from neighbours (prev owner, else next)
    last = None
    for i in range(len(owner)):
        if owner[i] is None: owner[i] = last
        last = owner[i]
    nxt = None
    for i in range(len(owner) - 1, -1, -1):
        if owner[i] is None: owner[i] = nxt
        nxt = owner[i]
    # enforce monotonic ownership
    m = 0
    for i in range(len(owner)):
        m = max(m, owner[i] if owner[i] is not None else m); owner[i] = m
    times = [[None, None] for _ in words]
    for (p, s, e), o in zip(seq, owner):
        if times[o][0] is None: times[o][0] = s
        times[o][1] = e
    # words without phonemes: interpolate between neighbours
    for i, tt in enumerate(times):
        if tt[0] is None:
            prev_e = next((times[j][1] for j in range(i - 1, -1, -1) if times[j][1] is not None), 0)
            nxt_s = next((times[j][0] for j in range(i + 1, len(words)) if times[j][0] is not None), t0)
            tt[0], tt[1] = prev_e, max(prev_e, nxt_s)
            print("  [interp]", words[i])
    return np.concatenate(audio_parts), [(w, a / sr, b / sr) for w, (a, b) in zip(words, times)], sr


def main():
    os.makedirs(BUILD, exist_ok=True)
    voice = PiperVoice.load(VOICE, include_alignments=True)
    cfg = SynthesisConfig(length_scale=LENGTH_SCALE, normalize_audio=True, volume=0.95)
    sr = voice.config.sample_rate
    result = {}
    for scene in ORDER:
        parts, words, t = [], [], 0.0
        for si, sent in enumerate(SCRIPT[scene]):
            a, wt, _ = synth_sentence(voice, sent, cfg)
            # trim leading/trailing near-silence but keep timings consistent
            env = np.abs(a) > 0.02
            lead = max(0, int(np.argmax(env)) - int(0.03 * sr))
            tail = len(a) - max(0, int(np.argmax(env[::-1])) - int(0.06 * sr))
            a = a[lead:tail]
            for w, s, e in wt:
                words.append({"w": w, "s": round(t + max(0, s - lead / sr), 4),
                              "e": round(t + min(len(a) / sr, e - lead / sr), 4)})
            parts.append(a); t += len(a) / sr
            if si < len(SCRIPT[scene]) - 1:
                end = sent.rstrip()
                p = PAUSE["..."] if end.endswith("...") else PAUSE.get(end[-1], 0.08)
                parts.append(np.zeros(int(p * sr), np.float32)); t += p
        audio = np.concatenate(parts)
        raw = os.path.join(BUILD, f"voice_{scene}_raw.wav")
        with wave.open(raw, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
        out = os.path.join(BUILD, f"voice_{scene}.wav")
        # deeper voice: rubberband pitch shift w/ preserved formants (duration unchanged),
        # gentle low-shelf warmth and de-harsh
        # smooth narrator chain: warmth, gentle presence dip, de-ess, soft compression
        shift = f"rubberband=pitch={PITCH}:formant=preserved:pitchq=quality," if abs(PITCH - 1) > 1e-3 else ""
        af = (f"aresample={SR_OUT},{shift}highpass=f=70,bass=g=2.5:f=160,equalizer=f=3200:t=q:w=1.4:g=-1.5,"
              "deesser=i=0.35,acompressor=threshold=0.125:ratio=2.5:attack=8:release=140:makeup=1.6")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", af,
                        "-ar", str(SR_OUT), "-ac", "1", out], check=True)
        dur = len(audio) / sr
        result[scene] = {"dur": round(dur, 4), "words": words}
        print(f"{scene:9s} {dur:6.2f}s  {len(words)} words")
    print("total speech", round(sum(r['dur'] for r in result.values()), 2))
    with open(os.path.join(BUILD, "words.json"), "w") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()
