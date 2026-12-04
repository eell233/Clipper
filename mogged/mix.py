"""Circular (loop-safe) mix of voices + SFX + music, two-pass loudness to -14 LUFS / -1 dBTP,
then mux with the rendered video into mogged_loop.mp4."""
import os, sys, json, re, subprocess
import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from timeline import V, SFX, MUSIC_DIPS, PARTY_WALL_LEN, CLIPS

ROOT = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(ROOT, 'build')
SR, DUR = 48000, 60.0
N = int(SR * DUR)
BEAT = 60.0 / 100.0

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)

def place(buf, x, t0, gain=1.0):
    """Add x into circular buffer starting at t0 (wraps around the loop point)."""
    i0 = int(round(t0 * SR)) % N
    n = len(x)
    end = i0 + n
    if end <= N:
        buf[i0:end] += x * gain
    else:
        k = N - i0
        buf[i0:] += x[:k] * gain
        buf[:end - N] += x[k:] * gain

def db(x): return 10 ** (x / 20)

def circ_smooth(x, win):
    return uniform_filter1d(x, size=max(1, int(win)), mode='wrap')

# ------------------------------------------------------------------ voices
voice = np.zeros(N)
for v in V:
    x = load(os.path.join(B, v['clip'] + '.wav'))
    a, b = int(v['cin'] * SR), int(v['cout'] * SR)
    seg = x[a:b].copy()
    f = int(.006 * SR)
    if len(seg) > 2 * f:     # click-free edges on split clips
        seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    g = {'milo2': db(-0.5), 'jaz': db(-1.0)}.get(v['who'], 1.0)
    place(voice, seg, v['start'], g)

# ------------------------------------------------------------------ sfx
sfx = np.zeros(N)
cache = {}
for name, t0, gdb in SFX:
    if name not in cache: cache[name] = load(os.path.join(B, name + '.wav'))
    x = cache[name].copy()
    if name == 'sfx_party_wall':
        L = int(PARTY_WALL_LEN[t0] * SR)
        x = np.tile(x, 2)[:L]
        f = int(.25 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    place(sfx, x, t0, db(gdb - 5.0))

# ------------------------------------------------------------------ music: bar-aligned loop splice
M = load(os.path.join(ROOT, 'audio', 'music_bed_raw.mp3'))
SPL, HEAD = 55.2, 4.8              # 92 beats / 8 beats: both on bar lines at 100 BPM
music = np.zeros(N)
s = int(SPL * SR); h = int(HEAD * SR)
music[:s] = M[:s]
music[s:] = M[:N - s]              # out[55.2:60] = M[0:4.8]
xf = int(.30 * SR)                 # equal-power crossfade at the splice
w = np.sin(np.linspace(0, np.pi / 2, xf)) ** 2
a0 = s - xf // 2
pre = M[a0:a0 + xf]                         # the song continuing past 55.2
# head of the song, aligned so it reaches M[0] exactly at 55.2
headlead = np.concatenate([np.zeros(xf // 2), M[:xf - xf // 2]])
music[a0:a0 + xf] = pre * np.sqrt(1 - w) + headlead * np.sqrt(w)
# loop seam: out[0:d] must continue from out[60-] = M[4.8-]  ->  blend M[4.8:] into M[0:] over d
d = int(.25 * SR)
wh = np.sin(np.linspace(0, np.pi / 2, d)) ** 2
music[:d] = M[h:h + d] * np.sqrt(1 - wh) + M[:d] * np.sqrt(wh)
music /= np.sqrt(np.mean(music ** 2)) + 1e-12
music *= db(-21.0)

# automation: freeze-frame dropouts / silence beats (circular, 60 ms ramps)
auto = np.ones(N)
for a, b, lvl in MUSIC_DIPS:
    auto[int(a * SR):int(b * SR)] = lvl
auto = circ_smooth(auto, .06 * SR)
# ducking under dialogue: smoothed voice activity
act = circ_smooth(np.abs(voice), .03 * SR)
act = (act > 0.02).astype(float)
act = circ_smooth(act, .18 * SR)
duck = 1 - 0.58 * np.clip(act * 1.5, 0, 1)
music *= auto * duck

mix = voice * db(-1.0) + sfx + music

# ------------------------------------------------------------------ loudness (two pass) + true-peak limiter
def measure(x):
    tmp = os.path.join(B, '_meas.wav')
    write_wav(tmp, x)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', tmp, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                       capture_output=True, text=True).stderr
    I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1])
    TP = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)[-1])
    return I, TP

def write_wav(path, x):
    st = np.stack([x, x], 1).astype(np.float32)
    p = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'pcm_f32le', path],
                       input=st.tobytes(), check=True)

def limiter(x, ceil_db=-1.6):
    ceil = db(ceil_db)
    up = resample_poly(np.concatenate([x[-512:], x, x[:512]]), 4, 1)[2048:-2048]   # circular 4x oversample
    pk = np.maximum(np.abs(x), np.abs(up).reshape(-1, 4).max(1))
    g = np.minimum(1.0, ceil / (pk + 1e-12))
    look = int(.004 * SR)
    g = minimum_filter1d(g, size=2 * look + 1, mode='wrap')
    # release: one-pole smoothing run twice around the loop so it is periodic
    rel = np.exp(-1 / (.08 * SR))
    out = g.copy(); y = 1.0
    for _ in range(2):
        for i in range(N):
            y = min(g[i], rel * y + (1 - rel) * g[i])
            out[i] = y
    g = minimum_filter1d(out, size=2 * look + 1, mode='wrap')
    g = uniform_filter1d(g, size=look, mode='wrap')
    return x * g

if __name__ == '__main__':
    I, TP = measure(mix)
    print(f'pass0  I={I:.2f} LUFS  TP={TP:.2f} dBTP')
    for it in range(3):
        mix *= db(-14.0 - I)
        mix = limiter(mix)
        I, TP = measure(mix)
        print(f'pass{it + 1}  I={I:.2f} LUFS  TP={TP:.2f} dBTP')
        if abs(I + 14.0) < 0.15 and TP <= -1.0: break
    print('loop seam: first/last samples %.5f %.5f  (max step in mix %.5f)' % (mix[0], mix[-1], np.abs(np.diff(mix)).max()))
    write_wav(os.path.join(B, 'mix.wav'), mix)
    json.dump(dict(I=I, TP=TP), open(os.path.join(B, 'loudness.json'), 'w'))
