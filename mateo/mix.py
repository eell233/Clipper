import numpy as np, wave
SR = 44100; DUR = 58.0; N = int(SR * DUR)
def load(fn):
    with wave.open(fn) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
out = np.zeros(N, np.float32)
v = load('voice.wav'); v = v / np.max(np.abs(v)) * 0.89
out[:min(N, len(v))] += v[:N]
def add(fn, t, g):
    x = load(fn) * g; i = int(t * SR); L = min(len(x), N - i)
    out[i:i + L] += x[:L]
for t in (0.25, 55.0): add('sfx_twinkle.wav', t, 0.10)
for t in (6.25, 15.25, 23.15, 30.55, 34.8, 42.25, 49.7, 52.6): add('sfx_whoosh.wav', t, 0.07)
for t in (9.6, 11.2, 12.2, 13.4): add('sfx_scribble.wav', t, 0.06)
add('sfx_click.wav', 26.4, 0.25)
add('sfx_rumble.wav', 27.3, 0.07); add('sfx_rumble.wav', 29.1, 0.13)
for t in (31.0, 32.4): add('sfx_whoosh.wav', t, 0.09)
add('sfx_thud.wav', 35.95, 0.25)
for t, g in ((42.4, 0.09), (43.4, 0.11), (44.4, 0.12), (45.4, 0.12), (47.6, 0.09), (49.8, 0.12), (51.2, 0.12), (52.3, 0.08)):
    add('sfx_jingle.wav', t, g)
for t, g in ((44.1, 0.12), (45.1, 0.12), (46.5, 0.2), (46.8, 0.2), (47.1, 0.2)): add('sfx_chomp.wav', t, g)
# soft pad, loop-periodic (all LFOs have integer cycles over 58 s)
tt = np.arange(N) / SR
pad = np.zeros(N, np.float32)
for f in (130.81, 196.0, 261.63, 329.63):
    pad += np.sin(2 * np.pi * f * tt) * (0.6 + 0.4 * np.sin(2 * np.pi * (3 / DUR) * tt + f))
pad *= 0.012
# quieter pad in the dark section, smoothly
duck = np.ones(N); a, b = int(53.0 * SR), int(54.6 * SR)
duck[a:b] = 0.4 + 0.6 * np.abs(np.linspace(-1, 1, b - a))
out += pad * duck
out = np.clip(out, -1, 1)
with wave.open('mix.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
print('peak', np.max(np.abs(out)))
