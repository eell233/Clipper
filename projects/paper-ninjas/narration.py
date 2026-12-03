"""Storybook narrator track (Piper TTS, local).
Usage: python3 narration.py <voice.onnx> build/narration   -> segment wavs + build/narration/segments.json
Each segment: (target start s, text, max length s, bubble index or None)
"""
import json, os, sys, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

# start, text, latest end
SCRIPT = [
    (0.15, "Four paper ninjas tiptoed through the night…", 3.0),
    (3.45, "…right into four paper samurai. Nobody moved. A single leaf fell.", 7.3),
    (7.25, "The samurai boss sniffed, “Nice outfit. Get dressed in the dark?”", 10.15),
    (10.2, "“That's literally the point,” said the ninja.", 12.15),
    (12.2, "A ninja jeered, “Your armor's louder than a drawer of forks!”", 14.6),
    (14.6, "“At least people can SEE us!”", 16.45),
    (16.5, "“Can they?” said a ninja behind him. “I've been here the whole time.”", 19.4),
    (19.4, "“Your sneaking is so bad, I heard you two scenes ago!”", 22.05),
    (22.1, "“Big talk for someone paper-thin,” said the boss.", 24.3),
    (24.3, "“We're ALL paper-thin!”", 26.1),
    (26.1, "“Then this'll be a folding match.” One ninja facepalmed.", 28.65),
    (28.7, "“CHARGE!”", 29.45),
    (30.0, "Swords swung, and bonked the wrong samurai.", 32.4),
    (32.5, "One tripped, flipped, and crumpled.", 35.3),
    (35.8, "One spun like a pinwheel.", 38.4),
    (38.7, "One got swept clean off his feet.", 41.6),
    (41.8, "Then the ninja boss opened his fan… whoosh!", 44.3),
    (44.5, "The samurai boss charged, and bonked his own helmet.", 47.2),
    (47.3, "Fold. Fold. Fold.", 48.75),
    (48.8, "A crane!", 49.6),
    (49.7, "The others blew away like loose paper. The crane flew off.", 52.4),
    (52.45, "“Was the crane necessary?” one whispered.", 54.05),
    (54.1, "“Style points.”", 55.5),
    (56.0, "And so, the ninjas went back to sneaking.", 59.6),
]


def synth(voice, text, ls):
    import io
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        voice.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=ls, noise_scale=0.6, noise_w_scale=0.7))
    buf.seek(0)
    with wave.open(buf) as r:
        sr = r.getframerate(); a = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(float) / 32768
    # trim leading/trailing silence
    nz = np.where(np.abs(a) > 0.01)[0]
    a = a[max(0, nz[0] - int(0.02 * sr)): nz[-1] + int(0.06 * sr)]
    return a, sr


def main(model, outdir):
    os.makedirs(outdir, exist_ok=True)
    voice = PiperVoice.load(model)
    segs = []
    for i, (t0, text, t1) in enumerate(SCRIPT):
        room = t1 - t0
        ls = 1.0
        a, sr = synth(voice, text, ls)
        nat = len(a) / sr
        if nat > room:  # speed up to fit, but never past a natural-ish storytelling pace
            ls = max(0.8, room / nat * 0.98)
            a, sr = synth(voice, text, ls)
        dur = len(a) / sr
        path = os.path.join(outdir, f'seg{i:02d}.wav')
        with wave.open(path, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((a * 32767).astype(np.int16).tobytes())
        segs.append({'t': t0, 'file': path, 'dur': round(dur, 3), 'room': round(room, 3), 'natural': round(nat, 3), 'ls': round(ls, 3), 'text': text, 'sr': sr})
        flag = '  OVER' if dur > room + 0.05 else ''
        print(f'{t0:6.2f}  nat {nat:4.2f}  fit {dur:4.2f} / {room:4.2f}  ls {ls:.2f}{flag}  {text}')
    json.dump(segs, open(os.path.join(outdir, 'segments.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
