"""Score + paper foley + narration → out/mix.wav. Run with the library's Python: $LIB/.venv/bin/python mix.py"""
import os, sys, json, re
import numpy as np, soundfile as sf, soxr
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get('LIB', '/root/lemo-opuscar'); sys.path.insert(0, LIB)
from core.audio import sampler as S
from core.audio.sfx import SR, add, limit, compress, noise, lp, hp, bp, t_, env_exp, norm, brown, pop, whoosh, creak, thump, click, rumble

ev = json.load(open(f'{HERE}/events.json')); DUR = ev['dur']; EV = ev['ev']
story = open(f'{HERE}/story.js').read()
VO = [(m[0], float(m[1])) for m in re.findall(r"\['(v\d)', ([\d.]+),", story)]
N = int(DUR * SR) + SR
S.seed(7)

# ================= score (96 bpm, beat = .625 s) =================
B = 60 / 96
SC = []
def n(t, inst, p, d, v, pan=0, g=1): SC.append((t, inst, p, d, v, pan, g))
MOTIF = ['C5', 'E5', 'G5', 'A5', 'G5']
def motif(t0, notes=MOTIF, inst='glockenspiel', v=.55, step=B / 2, pan=.2):
    for i, p in enumerate(notes): n(t0 + i * step, inst, p, 1.2, v, pan)
def bassline(t0, t1, roots, inst='cellos_pizz', v=.6, every=B, g=1):
    t, i = t0, 0
    while t < t1 - .05: n(t, inst, roots[(i // 4) % len(roots)], .5, v * (1 if i % 2 == 0 else .75), -.25, g); t += every; i += 1
# A 0–7.5 the jam: glockenspiel motif + pizzicato
motif(0.4); motif(2.9, ['C5', 'E5', 'G5', 'C6', 'G5']); motif(5.4)
bassline(0.4, 6.9, ['C3', 'C3', 'F2', 'G2'])
# B 8.3–14.2 the stage: + clarinet melody, ukulele strums
for i, (p, d) in enumerate([('E4', 1.2), ('G4', .6), ('A4', .6), ('G4', 1.2), ('E4', .6), ('D4', .6), ('C4', 1.8)]):
    n(8.4 + sum(x[1] for x in [('E4', 1.2), ('G4', .6), ('A4', .6), ('G4', 1.2), ('E4', .6), ('D4', .6), ('C4', 1.8)][:i]), 'clarinet', p, d * .95, .42, .15)
for k, ch in enumerate([['C4', 'E4', 'G4'], ['F3', 'A3', 'C4'], ['G3', 'B3', 'D4'], ['C4', 'E4', 'G4']]):
    for j in range(2): [n(8.4 + k * 1.25 + j * .625 + q * .018, 'ukulele', p, .5, .36, -.3) for q, p in enumerate(ch)]
bassline(8.4, 14.0, ['C3', 'F2', 'G2', 'C3'])
motif(12.4, ['G5', 'A5', 'G5', 'E5', 'C5'], v=.45)
# C 15.8–21.7 rebuilding: inverted motif, harp, walking pizz
for k, t0 in enumerate([16.0, 18.5]): motif(t0, ['G5', 'E5', 'C5', 'A4', 'C5'], v=.45)
for i in range(10): n(16.0 + i * .5, 'harp', ['C4', 'E4', 'G4', 'B4', 'A4', 'F4', 'D4', 'G4', 'E4', 'C5'][i], 1.0, .4, .35)
bassline(16.0, 21.6, ['C3', 'A2', 'F2', 'G2'], every=B / 2, v=.45)
for t in [18.0, 18.9, 19.9]: n(t, 'triangle', None, None, .35, .3)   # engine / art / plan
# D 23–30 storm: A minor, low clarinet, timpani roll
for i, (p, d) in enumerate([('A3', 1.25), ('C4', 1.25), ('B3', 1.25), ('E3', 2.5)]): n(23.2 + i * 1.25, 'clarinet', p, d * 1.6 if i == 3 else d, .4, -.1)
bassline(23.2, 29.8, ['A2', 'A2', 'F2', 'E2'], v=.5)
motif(25.6, ['A4', 'C5', 'E5', 'F5', 'E5'], v=.35)
for i in range(16): n(28.6 + i * .08, 'timpani', 'A2', .2, .25 + i * .02, 0)
# silence 30–33 (room tone only), one glockenspiel note
n(33.0, 'glockenspiel', 'E6', 2.0, .4, .2)
# E 34.1–42 two months: double-time pizzicato ostinato, woodblock flips handled as SFX
bassline(34.1, 42.0, ['C3', 'G2', 'A2', 'F2'], inst='cellos_pizz', every=B / 2, v=.55)
t = 34.1
while t < 41.9:
    for j, p in enumerate(['C5', 'G4', 'E5', 'G4']): n(t + j * B / 2, 'violins_pizz', p, .3, .38, .3)
    t += 2 * B
for i in range(14): n(40.6 + i * .1, 'sus_cymbal', None, None, .08 + i * .02, 0, .5)
# F 43.4–53.6 launch: full major
motif(43.4, ['C5', 'E5', 'G5', 'C6', 'E6'], v=.6); motif(45.9, MOTIF, v=.55); motif(48.4, ['C5', 'E5', 'G5', 'C6', 'G5'], v=.55); motif(50.9, ['A5', 'G5', 'E5', 'D5', 'C5'], v=.5)
for i, (p, d) in enumerate([('C5', 1.25), ('D5', .625), ('E5', .625), ('G5', 2.5), ('A5', 1.25), ('G5', 1.25), ('E5', 2.5)]):
    n(43.4 + sum(x for x in [1.25, .625, .625, 2.5, 1.25, 1.25, 2.5][:i]), 'clarinet', p, d * .95, .4, .1)
for k in range(8):
    ch = [['C4', 'E4', 'G4'], ['A3', 'C4', 'E4'], ['F3', 'A3', 'C4'], ['G3', 'B3', 'D4']][k % 4]
    for j in range(2): [n(43.4 + k * 1.25 + j * .625 + q * .018, 'ukulele', p, .5, .38, -.3) for q, p in enumerate(ch)]
bassline(43.4, 53.4, ['C3', 'A2', 'F2', 'G2'], v=.55)
# G 53.6–61 ending: thins back to the glockenspiel alone
motif(53.7, ['G5', 'E5', 'C5'], v=.4, step=B)
n(53.7, 'cellos_pizz', 'C3', .5, .4, -.2)
n(56.3, 'glockenspiel', 'C5', 3.0, .38, .2)
for i, p in enumerate(['C5', 'E5', 'G5', 'C6']): n(58.7 + i * B / 2, 'glockenspiel', p, 3.0 if i == 3 else 1.0, .45, .2)
music = S.render(SC, dur=DUR + 1)
music = S.room(music, size=.35, mix=.16)
music = music[:N] if len(music) >= N else np.pad(music, ((0, N - len(music)), (0, 0)))

# ================= foley (synthesized from the event list) =================
fx = np.zeros((N, 2), np.float32)
rng = np.random.default_rng(3)
def crinkle(d=.12, v=1.):
    x = noise(d) * (rng.random(int(round(d * SR))) > .7); return norm(bp(x, 1800, 7000)) * env_exp(d, d / 3) * v
def snap(v=1.):   # pop-up snap: short sine sweep + crinkle + a soft card thump
    d = .14; tt = t_(d); f = 300 + 900 * tt / d
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(d, .03) * .6 + np.pad(crinkle(.1), (0, len(tt) - int(round(.1 * SR)))) * .6
    return norm(x + np.pad(thump(.5, 120)[:len(tt)], (0, max(0, len(tt) - len(thump(.5, 120)))))[:len(tt)] * .4) * v
def page(d):
    d = max(.6, d); tt = t_(d); x = bp(noise(d), 900, 5000) * np.sin(np.pi * tt / d) ** 1.5
    return norm(x + crinkle(d, .3))
def tap(v=1.):   # tiny hammer on cardboard
    d = .08; tt = t_(d); return norm(np.sin(2 * np.pi * 420 * tt) * env_exp(d, .012) + hp(noise(d), 1500) * env_exp(d, .004) * .6) * v
def tink(v=1.):
    d = .8; tt = t_(d); return norm(sum(a * np.sin(2 * np.pi * f * tt) * env_exp(d, tau) for f, a, tau in [(2400, 1, .25), (5100, .4, .1), (3700, .3, .15)])) * v
def flap(v=1.):
    d = .16; tt = t_(d); return norm(bp(noise(d), 700, 4000) * env_exp(d, .04) + np.sin(2 * np.pi * 180 * tt) * env_exp(d, .02) * .5) * v
def wood(v=1.):
    d = .12; tt = t_(d); return norm(np.sin(2 * np.pi * 900 * tt) * env_exp(d, .02) + np.sin(2 * np.pi * 1750 * tt) * env_exp(d, .012) * .4) * v
def roll(d):
    tt = t_(d); return norm(bp(noise(d), 300, 2500) * (.5 + .5 * np.abs(np.sin(2 * np.pi * 9 * tt))) * np.sin(np.pi * tt / d))
def thunder(v=1.):
    d = 1.6; return norm(lp(brown(d), 350) * env_exp(d, .45) + hp(noise(d), 2000) * env_exp(d, .02) * .3) * v
def whir(d):
    tt = t_(d); x = np.sin(2 * np.pi * (90 + 20 * tt) * tt) * .4 + bp(noise(d), 500, 1500) * .3; return norm(x) * np.sin(np.pi * tt / d) ** 2
def rating():
    d = .9; tt = t_(d); x = sum(np.sin(2 * np.pi * f * tt) * env_exp(d, .25) * (tt > k * .07) for k, f in enumerate([1047, 1319, 1568, 2093])); return norm(x)
G = dict(snap=.55, pop=.32, fold=.25, page=.42, tap=.28, tink=.3, string=.25, click=.4, whir=.18, roll=.3, rumble=.5, thunder=.55, flap=.45, slide=.35, rating=.4, creak=.22, drop=.22, whoosh=.3)
for e in EV:
    ty, t, g = e['type'], e['t'], G.get(e['type'], .3); pan = float(np.clip(e.get('pan', 0), -.7, .7))
    if ty == 'snap': add(fx, snap(), t, g * e.get('big', 1))
    elif ty == 'pop': add(fx, snap(.6) if not e.get('small') else crinkle(.08), t, g * (.6 if e.get('small') else 1), (rng.random() - .5) * .6)
    elif ty == 'fold': add(fx, crinkle(.15), t, g, (rng.random() - .5) * .6)
    elif ty == 'page': add(fx, page(e['d']), t - .3, g)   # J-cut: the swish starts before the leaf moves
    elif ty == 'tap': add(fx, tap(), t, g, pan)
    elif ty in ('tink', 'string'): add(fx, tink(), t, g, .2)
    elif ty == 'click': add(fx, click(.6), t, g)
    elif ty == 'whir': add(fx, whir(e['d']), t, g, -.5)
    elif ty == 'roll': add(fx, roll(e['d']), t, g, .5)
    elif ty == 'rumble': add(fx, rumble(e['d']), t, g)
    elif ty == 'thunder': add(fx, thunder(), t, g)
    elif ty == 'flap': add(fx, flap(), t, g, -.1); add(fx, wood(), t, .3, -.1)
    elif ty == 'slide': add(fx, bp(noise(.4), 500, 3000) * np.sin(np.pi * t_(.4) / .4), t, g)
    elif ty == 'rating': add(fx, rating(), t, g)
    elif ty == 'creak':
        for k in range(int(e['d'] / .7)): add(fx, creak(), t + k * .7, g, -.6 + k * .3)
    elif ty == 'drop': add(fx, crinkle(.1), t, g, pan); add(fx, tap(.5), t, g * .6, pan)
    elif ty == 'whoosh': add(fx, whoosh(.8), t, g)
for c in range(2): fx[:, c] = limit(fx[:, c], .5)

# ================= ambience =================
amb = np.zeros((N, 2), np.float32)
room = lp(brown(DUR + 1), 400) * .025; room = room[:N] if len(room) >= N else np.pad(room, (0, N - len(room)))
amb[:, 0] += room; amb[:, 1] += np.roll(room, 2000)
def bed(x, t0, t1, fi=.6, fo=.6, gain=1.):
    a, b = int(t0 * SR), int(t1 * SR); n_ = b - a; e = np.minimum(1, np.minimum(np.arange(n_) / (fi * SR), (n_ - np.arange(n_)) / (fo * SR)))
    seg = x[:n_] * e * gain; amb[a:b, 0] += seg; amb[a:b, 1] += np.roll(seg, 900)
bed(bp(noise(8), 120, 900) * (.6 + .4 * np.sin(np.linspace(0, 9, int(8 * SR)))), 22.8, 30.4, 1.0, .4, .05)      # storm wind (L-cut over the 30 s cut)
bed(lp(brown(6.5), 900) * .5, 8.4, 14.4, .8, .8, .05)                                                           # murmuring audience
for k in range(6): add(amb, tap(.4), 30.2 + k * .5, .06, .4)                                                   # clock ticks in the silence
bed(bp(noise(11), 200, 1500), 43.4, 53.8, 1.2, 1.0, .015)                                                       # light island wind
for k in range(6): add(amb, tap(.4), 55.0 + k * .5, .04, .4)

# ================= voice =================
vo = np.zeros(N, np.float32); speech = np.zeros(N, np.float32)
for vid, t0 in VO:
    x, sr = sf.read(f'{HERE}/voices/{vid}.wav', dtype='float32')
    if x.ndim > 1: x = x.mean(1)
    if sr != SR: x = soxr.resample(x, sr, SR)
    s = int(t0 * SR); e = min(N, s + len(x)); vo[s:e] += x[:e - s]; speech[max(0, s - int(.15 * SR)):min(N, e + int(.3 * SR))] = 1
vo = hp(vo, 90); vo = compress(vo / (np.abs(vo).max() + 1e-9) * .9, thr=.2, ratio=3); vo = limit(vo, .9)

# duck music under speech (smoothed), balance voice ~10 dB above music by RMS
from scipy.ndimage import uniform_filter1d
duck = 1 - .42 * uniform_filter1d(speech, int(.3 * SR))
music *= duck[:, None]
rms = lambda x, m: np.sqrt(np.mean(x[m > .5] ** 2) + 1e-12)
mv = rms(music.mean(1), speech); vv = rms(vo, speech)
music *= (vv / mv) * 10 ** (-10 / 20)
mix = music + fx * .9 + amb
mix[:, 0] += vo; mix[:, 1] += vo
mix = mix[:int(DUR * SR)]
for c in range(2): mix[:, c] = limit(mix[:, c], .95)
mix *= .89 / np.abs(mix).max()
os.makedirs(f'{HERE}/out', exist_ok=True)
sf.write(f'{HERE}/out/mix.wav', mix.astype(np.float32), SR)
# low-end check
f = np.fft.rfft(mix.mean(1)); fr = np.fft.rfftfreq(len(mix), 1 / SR); P = np.abs(f) ** 2
lo = P[(fr > 20) & (fr < 120)].sum(); rest = P[(fr >= 120) & (fr < 8000)].sum()
print('wrote out/mix.wav', round(len(mix) / SR, 2), 's; low/rest dB', round(10 * np.log10(lo / rest), 1))
