"""Master without ffmpeg 7: BS.1770 loudness to -14 LUFS + 4x oversampled peak limiter in Python, then mux with any ffmpeg.
Used instead of core/render/mux.sh on machines that only have ffmpeg 6 (whose loudnorm under-reports audio length).
usage: python master.py video.mp4 mix.wav out.mp4"""
import sys, subprocess, numpy as np, soundfile as sf, soxr
from scipy.signal import lfilter
from scipy.ndimage import maximum_filter1d, uniform_filter1d

V, A, OUT = sys.argv[1:4]
x, sr = sf.read(A, dtype='float64'); assert sr == 48000 and x.ndim == 2

def kweight(x):  # ITU-R BS.1770 K-weighting at 48 kHz
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    return lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)
def lufs(x):
    y = kweight(x); blk, hop = int(.4 * sr), int(.1 * sr)
    z = np.array([np.sum(np.mean(y[i:i + blk] ** 2, axis=0)) for i in range(0, len(y) - blk, hop)])
    l = -.691 + 10 * np.log10(z + 1e-12); z = z[l > -70]
    rel = -.691 + 10 * np.log10(z.mean()) - 10; l2 = -.691 + 10 * np.log10(z + 1e-12)
    return -.691 + 10 * np.log10(z[l2 > rel].mean())
def true_peak(x): return max(np.abs(soxr.resample(x[:, c], sr, sr * 4)).max() for c in range(2))
def limit(x, ceil):
    up = np.stack([soxr.resample(x[:, c], sr, sr * 4) for c in range(2)], 1)
    pk = maximum_filter1d(np.abs(up).max(1), size=4 * int(.005 * sr) * 2 + 1)
    g = uniform_filter1d(np.minimum(1, ceil / np.maximum(pk, 1e-9)), size=4 * int(.005 * sr))
    g = g[::4][:len(x)]; return x * g[:, None]

for it in range(4):
    L = lufs(x); x = x * 10 ** ((-14 - L) / 20); x = limit(x, 10 ** (-1.6 / 20))
L, TP = lufs(x), 20 * np.log10(true_peak(x))
print(f'master: {L:.2f} LUFS, true peak {TP:.2f} dBTP')
tmp = OUT + '.master.wav'; sf.write(tmp, x.astype(np.float32), sr)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', V, '-i', tmp, '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT], check=True)
import os; os.remove(tmp)
print('wrote', OUT)
