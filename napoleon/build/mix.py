"""Voice polish + ducked music + loudness normalisation. Everything circular so the loop is seamless."""
import numpy as np, soundfile as sf, sys, pyloudnorm as pyln
from scipy.signal import resample_poly, butter, sosfiltfilt
sys.path.insert(0, "build"); from timeline import T, VOICE_OFFSET, seg_start
SR = 44100; N = int(round(T*SR))
v, vsr = sf.read("build/voice_raw.wav", dtype="float64")
v = resample_poly(v, SR, vsr)
sos = lambda kind, f: butter(2, f, kind, fs=SR, output="sos")
v = sosfiltfilt(sos("high", 75), v)
v = v + 0.35*sosfiltfilt(sos("low", 220), v)          # chest / weight
v = v + 0.15*sosfiltfilt(sos("high", 4500), v)        # presence
# gentle compression (RMS follower)
e = np.sqrt(np.convolve(v**2, np.ones(441)/441, "same")) + 1e-6
g = np.minimum(1, (e/0.08)**(-0.4)); v = v*g
voice = np.zeros(N); i0 = int(VOICE_OFFSET*SR); voice[i0:i0+len(v)] = v[:N-i0]
# small circular room on the voice so the last word's tail flows into the first
r = np.random.default_rng(3); n = int(1.2*SR); t = np.arange(n)/SR
ir = r.standard_normal(n)*np.exp(-t*7); ir[:int(.015*SR)] = 0; ir /= np.sqrt(np.sum(ir**2)); h = np.zeros(N); h[:n] = ir
voice = voice + 0.10*np.fft.irfft(np.fft.rfft(voice)*np.fft.rfft(h), N)

music, msr = sf.read("build/music.wav", dtype="float64"); assert msr == SR and len(music) == N
# duck envelope from the voice (circular smoothing via FFT)
env = np.abs(voice); k = int(0.25*SR); ker = np.zeros(N); ker[:k] = np.hanning(2*k)[k:]; ker[-k//3:] = np.hanning(2*(k//3))[:k//3]
env = np.fft.irfft(np.fft.rfft(env)*np.fft.rfft(ker/ker.sum()), N); env = np.clip(env/np.percentile(env, 95), 0, 1)
duck = 1 - 0.55*env**0.7
tt = np.arange(N)/SR
swell = 1 + 0.6*np.exp(-((tt - seg_start("Return") - 0.4)/0.9)**2) + 0.35*np.exp(-((tt - seg_start("Emperor") - 0.3)/0.7)**2)
MUSIC_GAIN = 0.0 if "--no-music" in sys.argv else 1.0
OUT = "build/mix_nomusic.wav" if "--no-music" in sys.argv else "build/mix.wav"
mus = music*(0.42*duck*swell)[:, None]*MUSIC_GAIN
mix = mus + voice[:, None]*np.array([1, 1])*0.95
from scipy.ndimage import minimum_filter1d, uniform_filter1d
meter = pyln.Meter(SR)
def limit(x, lim=0.89):
    g = np.minimum(1, lim/(np.max(np.abs(x), 1) + 1e-9))
    g = minimum_filter1d(g, int(.008*SR), mode="wrap"); g = uniform_filter1d(g, int(.008*SR), mode="wrap")
    g = minimum_filter1d(g, int(.004*SR), mode="wrap")
    return x*g[:, None]
lufs0 = meter.integrated_loudness(mix)
for _ in range(3):
    mix *= 10**((-14 - meter.integrated_loudness(mix))/20); pk = np.max(np.abs(mix)); mix = limit(mix)
sf.write(OUT, mix.astype(np.float32), SR, subtype="FLOAT")
print("in %.1f LUFS -> %.1f LUFS, peak pre-limit %.2f, final peak %.3f, seam delta %.4f" % (lufs0, meter.integrated_loudness(mix), pk, np.max(np.abs(mix)), np.max(np.abs(mix[0]-mix[-1]))))
