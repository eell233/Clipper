"""Sound for the acting sample: three lines of the finished Chicago narration, the club beat and a few effects. usage: sound.py (from studio/)"""
import json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import uniform_filter1d
sys.path.insert(0, "lib"); import audio as A, clubbeat, sounds
SRC, OUT, SR, DUR = "videos/2026-12-27-chicago-lifted", "samples/chicago-acting/build", A.SR, 17.3
v = json.load(open(SRC + "/video.json")); voice, tl = A.make_voice(v, SRC); voice = A.hp(voice, 70); voice /= np.abs(voice).max(); n = int(DUR * SR); x = np.zeros(n)
for a, b, o in ((0, 4.12, 0), (17.72, 29.68, 4.15)): s = voice[int(a * SR):int(b * SR)]; i = int(o * SR); s = s[:n - i]; x[i:i + len(s)] = s
L = tl["lines"]; keep = [(L[0], 0), (L[4], 13.57), (L[5], 13.57)]
json.dump({"duration": DUR, "lines": [{**l, "start": l["start"] - o, "end": l["end"] - o, "words": [{**w, "s": w["s"] - o, "e": w["e"] - o} for w in l["words"]]} for l, o in keep]}, open(OUT + "/timeline.json", "w"), indent=1)
fx = np.zeros(n)
def S(t, make, g, hit=True, ln=None, seed=0):
    c = {"make": make, "seed": seed, "hit": hit}; c.update({"len": ln} if ln else {}); y, h = sounds.load(c, OUT.replace("/build", "")); i = max(0, int((t - h) * SR)); y = y[:n - i] * g; fx[i:i + len(y)] += y
for k in range(5): S(.45 + k * .87, "wood creaking", .30, False, .5, k % 2); S(.45 + k * .87, "a heavy sack landing on the ground", .35)
S(3.12, "a glass set down on a wooden table", .35); S(4.35, "cloth flapping", .5, False, .5)
for k in range(5): S(5.6 + k * .5, "a metal ratchet", .28, False, .3, k % 2)
S(9.75, "cloth flapping", .5, False, .6)
for k in range(5): S(11.35 + k * .6, "a heavy sack landing on the ground", .35, True, None, k % 2)
S(15.75, "a small bell ringing", .35, True, .8); S(16.0, "a heavy sack landing on the ground", .4)
env = uniform_filter1d(np.clip(uniform_filter1d(np.abs(x), int(.12 * SR)) / .07, 0, 1), int(.24 * SR)); m = clubbeat.beat(DUR)[:n] * .3 * (1 - .52 * env[:, None])
y = x[:, None] * .85 + fx[:, None] + m; y *= .95 / np.abs(y).max(); wavfile.write(OUT + "/raw.wav", SR, (y * 32767).astype(np.int16))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + "/raw.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), OUT + "/audio.wav"], check=True); print("ok")
