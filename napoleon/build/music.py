"""Original cinematic score, synthesized from scratch. Rendered circularly: every note, tail and
reverb that runs past the end wraps to the beginning, so the loop point is seamless."""
import numpy as np, soundfile as sf, sys
from scipy.signal import butter, sosfilt
sys.path.insert(0, "build"); from timeline import T, seg_start

SR = 44100; N = int(round(T*SR)); rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)
BEATS = 100; BEAT = T/BEATS                       # integer beats per loop -> grid is periodic

def add(sig, t0, pan=0.0, gain=1.0):
    i0 = int(round(t0*SR)) % N; n = len(sig)
    idx = (np.arange(n) + i0) % N
    gl, gr = np.cos((pan+1)*np.pi/4)*gain, np.sin((pan+1)*np.pi/4)*gain
    np.add.at(L, idx, sig*gl); np.add.at(R, idx, sig*gr)

def lp(x, f, o=2): return sosfilt(butter(o, min(f, SR/2.2), 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, f1, f2): return sosfilt(butter(2, [f1, f2], 'band', fs=SR, output='sos'), x)
def saw(f, d, det=0.0):
    t = np.arange(int(d*SR))/SR; ph = rng.random()
    return 2*((t*f*(1+det) + ph) % 1) - 1
def env(n, a, r, sustain=True):
    e = np.ones(n); na, nr = min(int(a*SR), n), min(int(r*SR), n)
    e[:na] = np.linspace(0, 1, na)**1.5
    if nr: e[-nr:] *= np.linspace(1, 0, nr)**1.3
    return e
NOTE = {'C':0,'C#':1,'D':2,'Eb':3,'E':4,'F':5,'F#':6,'G':7,'Ab':8,'A':9,'Bb':10,'B':11}
def hz(name, octv): return 440*2**((NOTE[name] + 12*(octv+1) - 69)/12)
CH = {'Dm':['D','F','A'], 'Bb':['Bb','D','F'], 'F':['F','A','C'], 'C':['C','E','G'], 'A':['A','C#','E'],
      'Gm':['G','Bb','D'], 'Asus':['A','D','E']}

# ---- harmony & intensity plan (times in seconds, locked to narration) ----
tE, tR, tX = seg_start("Emperor"), seg_start("Return"), seg_start("Exile")
chords = [(0,'Dm'),(4.86,'Bb'),(7.28,'A'),(9.71,'Dm'),(12.14,'Bb'),(14.57,'F'),(17.0,'C'),(19.4,'Dm'),
          (21.85,'Bb'),(24.28,'F'),(26.7,'C'),(29.13,'Bb'),(tE,'F'),(tE+1.15,'Dm'),(35.0,'C'),
          (seg_start("Then Russia"),'Gm'),(tX,'Dm'),(seg_start("But you escape"),'A'),(45.4,'Bb'),(47.2,'C'),
          (tR,'Dm'),(seg_start("Waterloo"),'Bb'),(seg_start("But your Code"),'F'),(56.6,'C'),(seg_start("Never forget"),'A')]
ipts = [(0,.85),(2.4,.42),(8.8,.5),(15,.66),(21.5,.8),(28.4,.84),(tE,1),(37.0,.9),(37.4,.32),(tX,.12),
        (seg_start("But you escape"),.28),(tR-0.05,.97),(tR,1),(tR+1.2,.75),(seg_start("Waterloo"),.4),(54,.5),(T,.85)]
def inten(t): return np.interp(t % T, [p[0] for p in ipts], [p[1] for p in ipts])
chord_t = [c[0] for c in chords] + [T]

# ---- strings pad (detuned saws, slow swell) ----
for i, (t0, c) in enumerate(chords):
    d = chord_t[i+1] - t0 + 0.6
    for k, nm in enumerate(CH[c]):
        for octv, g in ((2, .5), (3, .35), (4, .22)):
            v = sum(saw(hz(nm, octv), d, det) for det in (-.004, 0, .0035, .006))
            v = lp(v, 900 + 1400*inten(t0)) * env(len(v), .5, .7) * g * (.25 + .5*inten(t0)) * 0.06
            add(v, t0, pan=(k-1)*0.5)
    # choir "ah": vibrato sines through formant bands
    for k, nm in enumerate(CH[c]):
        tt = np.arange(int(d*SR))/SR; f = hz(nm, 4)*(1 + .006*np.sin(2*np.pi*5.2*tt + k))
        v = np.sin(2*np.pi*np.cumsum(f)/SR) + .5*np.sin(4*np.pi*np.cumsum(f)/SR) + .25*np.sin(6*np.pi*np.cumsum(f)/SR)
        v = (bp(v, 550, 950) + .6*bp(v, 1050, 1350)) * env(len(v), .7, .8) * .05 * inten(t0)**1.6
        add(v, t0, pan=(1-k)*0.6)

# ---- string ostinato (16ths, root/fifth/octave) and taiko drums on the beat grid ----
def chord_at(t): return chords[max(i for i, c in enumerate(chords) if c[0] <= t % T)][1]
def kick(f0=110, f1=42, d=.6, g=1.):
    t = np.arange(int(d*SR))/SR; f = f1 + (f0-f1)*np.exp(-t*18)
    body = np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*6.5)
    slap = lp(rng.standard_normal(len(t)), 1800)*np.exp(-t*40)*np.minimum(1, t/.002)*.35
    return (body + slap)*g
def snare_hit(d=.35, g=1.):
    t = np.arange(int(d*SR))/SR
    return (bp(rng.standard_normal(len(t)), 300, 4000)*np.exp(-t*14) + .5*np.sin(2*np.pi*190*t)*np.exp(-t*20))*g
for b in range(BEATS*4):                     # 16th-note grid
    t0 = b*BEAT/4; I = inten(t0); c = CH[chord_at(t0)]
    if I > .3:
        nm, octv = [(c[0], 2), (c[0], 3), (c[2], 2), (c[0], 3)][b % 4]
        if I < .6 and b % 2: continue
        v = sum(saw(hz(nm, octv), .16, det) for det in (-.003, .003))
        v = lp(v, 700 + 2200*I) * env(len(v), .005, .1) * (.04 + .07*(I-.3)) * (1.25 if b % 4 == 0 else 1)
        add(v, t0, pan=-.35 if b % 2 else .35)
    beat, sub = divmod(b, 4)
    if I > .55 and sub == 0:
        if beat % 4 in (0, 2): add(kick(g=.55*I), t0, 0)
        if beat % 4 == 3: add(kick(150, 70, .45, .35*I), t0, .3)
        if beat % 2 == 1: add(snare_hit(g=.12*I), t0, -.2)
    if I > .82 and sub in (2,) and beat % 2 == 1: add(kick(160, 80, .35, .3*I), t0, -.3)
    if I > .9 and sub in (1, 3) and beat % 4 == 3: add(snare_hit(g=.08), t0, .2)

# ---- brass stabs/swells on chord changes when intense ----
for i, (t0, c) in enumerate(chords):
    if inten(t0) < .7: continue
    d = min(chord_t[i+1]-t0, 2.4)
    for k, nm in enumerate(CH[c] + [CH[c][0]]):
        octv = 3 if k < 3 else 4
        v = sum(saw(hz(nm, octv), d+.4, det) for det in (-.003, .002))
        n = len(v); fe = np.linspace(0, 1, n)
        bright = lp(v, 2400)*(1-np.exp(-fe*8)) + lp(v, 600)
        add(bright*env(n, .25, .5)*.045*inten(t0), t0, pan=(k-1.5)*.3)

# ---- impacts: sub boom + crash + reverse-swell riser into the big moments ----
def boom(d=2.5, g=1.):
    t = np.arange(int(d*SR))/SR; f = 32 + 60*np.exp(-t*7)
    return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*1.8)*g
def crash(d=2.5, g=1.):
    t = np.arange(int(d*SR))/SR
    return hp(rng.standard_normal(len(t)), 4500)*np.exp(-t*2.2)*np.minimum(1, t/.004)*g
def riser(d=1.2, g=1.):
    n = int(d*SR); x = rng.standard_normal(n); out = np.zeros(n)
    for j in range(0, n, 2048):                # sweeping band-pass, rising
        f = 300 + 5000*(j/n)**2; seg = x[j:j+2048]
        out[j:j+len(seg)] = bp(seg, f, f*1.6)
    return out*np.linspace(0, 1, n)**2.5*g
hits = [(0.0, .6), (seg_start("Toulon"), .6), (seg_start("Italy"), .65), (tE, 1.0), (seg_start("Austerlitz"), .7),
        (seg_start("Then Russia"), .55), (tX, .8), (tR, 1.2), (seg_start("Waterloo"), .5)]
for th, g in hits:
    add(boom(g=.55*g), th); add(crash(g=.07*g), th, .2); add(crash(g=.07*g), th, -.2)
    add(riser(1.1, .05*g), th - 1.1, .1)
add(riser(3.0, .07), tR - 3.0)              # long build into RETURN (the climax)

# ---- circular reverb (FFT convolution over the whole loop) ----
def reverb(x, rt=2.6, mix=.28, seed=1):
    r = np.random.default_rng(seed); n = int(rt*SR); t = np.arange(n)/SR
    ir = r.standard_normal(n)*np.exp(-t*6.9/rt); ir = lp(ir, 5000); ir[:int(.02*SR)] = 0
    ir /= np.sqrt(np.sum(ir**2)); h = np.zeros(N); h[:n] = ir
    wet = np.fft.irfft(np.fft.rfft(x)*np.fft.rfft(h), N)
    return x + mix*wet
L, R = reverb(L, seed=1), reverb(R, seed=2)
m = np.stack([L, R], 1); m /= np.max(np.abs(m)) + 1e-9; m *= 0.9
sf.write("build/music.wav", m.astype(np.float32), SR)
print("music %.2fs  wrap delta L=%.4f" % (N/SR, abs(m[0,0]-m[-1,0])))
