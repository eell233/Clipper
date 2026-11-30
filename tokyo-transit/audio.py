"""Score, sound and narration for "Two Rings" -> out/mix.wav (48 kHz stereo, exactly DUR seconds).
    node core/render/events.mjs <project>      (events.json from the picture)
    LIB=<library> .venv/bin/python <project>/audio.py
120 BPM (beat 0.5 s), F major. The station chime (C6 -> A5) is the motif: the first ring, the first subway, the second
ring closing, the end. Each new line adds one voice to the groove; the score drops away before the second ring closes."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.environ['LIB']; sys.path.insert(0, LIB)
import numpy as np, soundfile as sf, soxr
from core.audio import sampler as S
from core.audio.sfx import SR, add, limit, whoosh, click, clack, pop, thump, noise, bp, hp, lp, t_, norm, brown, compress, crash

S.seed(31)
EV = json.load(open(os.path.join(HERE, 'events.json')))
DUR = EV['dur']; ev = EV['ev']; N = int(round(DUR * SR))
cue = {}
for e in ev:
    if e['type'] not in ('stop', 'x', 'minor', 'depart', 'vo', 'yearland', 'chime'): cue.setdefault(e['type'], e['t'])
VO = {e['id']: e['t'] for e in ev if e['type'] == 'vo'}
used = set(); mus = []
def n(t, inst, pitch, dur, vel, pan=0, gain=1.0, **kw):
    if t < 0 or t >= DUR: return
    used.add(inst); mus.append(dict(t=float(t), inst=inst, pitch=pitch, dur=dur, vel=vel, pan=pan, gain=gain, **kw))
M = S.midi
CH = {'F': ['F2', 'C3', 'F3', 'A3'], 'Dm': ['D3', 'A3', 'D4', 'F4'], 'Bb': ['Bb2', 'F3', 'Bb3', 'D4'], 'C': ['C3', 'G3', 'C4', 'E4']}
ROOT = {'F': 'F1', 'Dm': 'D2', 'Bb': 'Bb1', 'C': 'C2'}
PROG = ['F', 'Dm', 'Bb', 'C']
def chord_at(t, t0=0.0): return PROG[int((t - t0) // 2.0) % 4]
def chime(t, v=.7, pan=0, g=.7):
    n(t, 'vibraphone_hard', 'C6', 1.4, v, pan, g); n(t + .32, 'vibraphone_hard', 'A5', 2.2, v * .92, pan, g)
    n(t, 'glockenspiel', 'C7', .8, v * .5, pan, g * .5); n(t + .32, 'glockenspiel', 'A6', 1.2, v * .45, pan, g * .5)
tClose = cue['close']; tKm = cue['kmland']

# ---------------------------------------------------------------- 0–16  the first ring, the first subway
n(0.2, 'vibraphone_bowed', 'F4', 6.0, .3, 0, .35, attack=1.2, release=1.2); n(0.2, 'cellos', 'F2', 6.0, .25, .2, .3, attack=1.5, release=1.2)
chime(2.6, .62, -.1, .6)
SCALE = ['F5', 'G5', 'A5', 'C6', 'D6', 'F6']
k = 0
for e in sorted([e for e in ev if e['type'] == 'stop' and e['t'] < 16.2 and e['tier'] <= 3], key=lambda e: e['t']):
    p = SCALE[k % 6]; k += 1
    n(e['t'], 'marimba', p, .45, .5, e['pan'], .42)
    if e['line'] == 'G': n(e['t'], 'glockenspiel', S.name(M(p) + 12), .8, .5, e['pan'], .45)
n(VO['v02'], 'vibraphone_bowed', 'A4', 7.0, .3, 0, .35, attack=1.0, release=1.0); n(VO['v02'], 'contrabass', 'F2', 7.0, .25, 0, .3, attack=1.0, release=1.0)
chime(cue['callout'] - .4, .55, .2, .5)
for k2, p in enumerate(['F5', 'A5', 'C6', 'F6']): n(cue['callout'] + k2 * .07, 'harp', p, 2.0, .5, -.3 + k2 * .2, .45)

# ---------------------------------------------------------------- 14.3–28.6  groove; each new line adds a voice
def groove(a, b, gain=1.0, kick=True, snare=False):
    t = np.ceil(a / .25) * .25; i = int(round(t / .25))
    while t < b - 1e-6:
        ch = chord_at(t); tones = CH[ch]
        n(t, 'marimba', M(tones[[0, 2, 1, 3, 2, 1, 3, 2][i % 8]]) + 12, .3, (.42 + .1 * (i % 2 == 0)), -.25 + .5 * (i % 2), .48 * gain)
        if i % 2 == 0: n(t, 'contrabass_pizz', ROOT[ch], .45, .68 if i % 4 == 0 else .5, 0, .8 * gain)
        if kick and i % 8 == 0: n(t, 'bass_drum', None, None, .4, 0, .45 * gain)
        if snare and i % 8 == 4: n(t, 'snare2', 'stick', None, .42, .12, .28 * gain)
        t += .25; i += 1
groove(14.3, 28.6)
LAYERS = {'M': ('flute_stac', 12), 'A': ('xylophone', 12), 'H': ('violins_spic', 12), 'T': ('clarinet_stac', 0), 'I': ('harp', 12),
          'C': ('horn_stac', 0), 'Y': ('oboe_stac', 12), 'Z': ('vibraphone', 12), 'S': ('trumpet_stac', 0), 'N': ('glass', 12)}
first_dep = {}
for e in ev:
    if e['type'] == 'depart' and e['line'] not in first_dep: first_dep[e['line']] = e
for j, (t0, key) in enumerate(sorted((first_dep[k]['t'], k) for k in LAYERS if k in first_dep)):
    inst, oc = LAYERS[key]; pan = [-.6, .6, -.35, .35, -.8, .8, -.15, .15, -.5, .5][j % 10]
    pat = [[0, 2, 3], [1, 3, 2, 0], [2, 1, 0, 3], [3, 2], [0, 3, 1]][j % 5]
    t = np.ceil(t0 / .25) * .25; i = 0
    while t < 28.4:
        if (i + j) % [2, 4, 3, 2, 4][j % 5] == 0:
            p = M(CH[chord_at(t)][pat[i % len(pat)]]) + oc + 12
            if inst in ('glass', 'vibraphone', 'harp'): n(t, inst, p, .8, .4, pan, .36)
            else: n(t, inst, p, .22, .42 + .05 * (i % 2 == 0), pan, .33)
        t += .25; i += 1
    n(t0, 'glockenspiel', 'C7', .6, .42, pan, .32)
# Marunouchi meets the Ginza: the capsule falls on Akasaka-mitsuke
drops = sorted(e['t'] for e in ev if e['type'] == 'drop')
dAKM = drops[0]
n(dAKM, 'timpani', 'F2', 1.6, .8, 0, .7); n(dAKM, 'gran_cassa', None, None, .6, 0, .5)
for p, pan in (('F3', -.2), ('C4', .2), ('A4', 0)): n(dAKM, 'horn', p, 1.2, .6, pan, .42, release=.6)
n(cue['dive'], 'vibraphone_bowed', 'D4', 1.4, .42, 0, .42, attack=.3, release=.6)
for t in np.arange(24.2, 28.0, 1.0): n(float(t), 'snare2', 'stick', None, .4, .1, .28)

# ---------------------------------------------------------------- 28.6–40.4  the turn: the second ring
n(28.5, 'vibraphone_bowed', 'F4', 4.0, .34, -.1, .4, attack=.8, release=1.2); n(28.5, 'cellos', 'D3', 4.0, .3, .2, .35, attack=1.0, release=1.2)
ring = sorted([e for e in ev if e['type'] == 'stop' and 31.3 < e['t'] < tClose - .7 and e['line'] == 'E'], key=lambda e: e['t'])
for k3, e in enumerate(ring): n(e['t'], 'marimba', ['D5', 'F5', 'G5', 'A5', 'C6', 'D6'][k3 % 6], .4, .38, e['pan'], .35)
n(31.4, 'vibraphone_bowed', 'D4', tClose - 31.4 - .7, .32, 0, .38, attack=1.0, release=.4)
n(31.4, 'violins', 'A4', tClose - 31.4 - .7, .22, -.3, .28, attack=1.5, release=.4)
# one beat of silence, then the ring closes: chime, timpani, horns, harp
chime(tClose + .02, .75, 0, .7)
n(tClose, 'timpani', 'F2', 2.4, .9, 0, .85); n(tClose, 'bass_drum', None, None, .9, 0, .8); n(tClose, 'sus_cymbal', None, None, .4, .2, .3)
for p, pan in (('F3', -.25), ('C4', .25), ('A4', 0), ('F4', -.1)): n(tClose, 'horn', p, 2.2, .62, pan, .45, release=1.2)
n(tClose, 'violins', 'C6', 3.0, .4, -.3, .42, release=1.2); n(tClose, 'cellos', 'F2', 3.0, .45, .3, .45, release=1.2)
for k4, p in enumerate(['F4', 'A4', 'C5', 'F5', 'A5', 'C6']): n(tClose + .5 + k4 * .08, 'harp', p, 2.5, .45, -.3 + k4 * .12, .4)
n(tClose + 1.2, 'vibraphone_bowed', 'A4', 40.4 - tClose - 1.2, .3, 0, .34, attack=.8, release=.6)

# ---------------------------------------------------------------- 40.4–53  the last line, then everything runs
groove(40.6, 43.6, gain=.75, kick=False)
for t in np.arange(40.6, 43.4, .5): n(float(t), 'trumpet_mute', M(CH[chord_at(t)][3]) + 12, .25, .35, .4, .25)
n(43.0, 'snare', 'roll', 1.4, .45, 0, .38); n(43.0, 'violins', 'F5', 1.5, .3, -.3, .35, attack=1.0)
groove(44.4, 52.6, gain=1.0, kick=True, snare=True)
for t in np.arange(44.4, 52.6, 2.0):
    tones = CH[chord_at(t)]
    n(t, 'violins', M(tones[3]) + 12, 1.9, .4, -.35, .38, attack=.15); n(t, 'cellos', ROOT[chord_at(t)], 1.9, .42, .35, .42, attack=.1)
    n(t, 'horn', M(tones[1]), 1.8, .36, .2, .28, attack=.1)
    for k5 in range(3): n(t + k5 * .5 + .25, 'violins_spic', M(tones[k5 + 1]) + 12, .15, .42, -.2, .28)
n(44.4, 'crash', None, None, .4, -.2, .3); n(44.4, 'timpani', 'F2', 1.5, .6, 0, .55)
chime(tKm + .05, .6, -.2, .5)

# ---------------------------------------------------------------- 52.6–61  rise, end
n(52.6, 'violins', 'A5', 2.4, .38, -.3, .4, attack=.1, release=1.2); n(52.6, 'cellos', 'F2', 2.4, .4, .3, .42, release=1.2)
n(52.6, 'horn', 'C4', 2.2, .36, 0, .3, release=1.2)
E = cue['end']
n(E, 'vibraphone_bowed', 'F4', 6.0, .32, 0, .36, attack=1.0, release=1.5); n(E, 'cellos', 'F2', 6.2, .28, .2, .3, attack=1.5, release=1.5)
n(E + .4, 'harp', 'F3', 3.0, .5, -.2, .45); n(E + .48, 'harp', 'C4', 3.0, .48, 0, .42); n(E + .56, 'harp', 'A4', 3.0, .46, .2, .42)
chime(57.0, .55, .1, .5)

music = S.render(mus, dur=DUR + 3, master=False)[:N]
def sweep_lp(x, a, b, lo=520):
    out = x.copy(); i0, i1 = int((a - .25) * SR), int((b + .25) * SR); blk = 1200
    for i in range(i0, i1, blk):
        tt = i / SR; d = min(1, max(0, (tt - (a - .25)) / .35)) * min(1, max(0, ((b + .25) - tt) / .35))
        fc = np.exp(np.log(12000) * (1 - d) + np.log(lo) * d)
        seg_ = x[max(0, i - 4000):i + blk]
        y = np.stack([lp(seg_[:, c], fc, 2) for c in range(2)], 1)[-(min(blk, len(x) - i)):]
        out[i:i + len(y)] = y
    return out
music = sweep_lp(music, cue['dive'], cue['surface'])
g = np.ones(N, np.float32); a, b = int((tClose - .75) * SR), int(tClose * SR); g[a:b] = np.linspace(1, .03, b - a) ** 2   # the beat of silence
music *= g[:, None]
music = S.room(music, size=.4, mix=.15)

# ---------------------------------------------------------------- sound effects
fx = np.zeros((N, 2), np.float32)
def pen(d):
    x = lp(hp(noise(d), 1100), 3800) * (1 + .25 * np.sin(2 * np.pi * 7 * t_(d)))
    e = np.minimum(1, t_(d) / .12) * np.minimum(1, (d - t_(d)) / .15); return norm(x * e)
def falling(d):
    tt = t_(d); f = 1800 * np.exp(-tt * 3.2) + 180; ph = 2 * np.pi * np.cumsum(f) / SR
    return norm(np.sin(ph) * .25 * (tt / d) + lp(noise(d), 900) * (tt / d) ** 2)
room = hp(lp(brown(DUR + .5), 300), 40, 2); room = norm(room)[:N] * .012
fx[:, 0] += room; fx[:, 1] += np.roll(room, 997)
last_click = -1
for e in ev:
    t, ty, pan = e['t'], e['type'], e.get('pan', 0)
    if ty == 'depart' and e.get('t1', t) > t:
        dd = e['t1'] - t + .1
        if dd > .15: add(fx, pen(dd), t, .06, pan)
    elif ty == 'stop' and e.get('vis') and t > 2.0:
        if t - last_click > .045: add(fx, click(1.1 + .4 * ((sum(map(ord, e['id'])) % 7) / 7), 1), t, .09 if t < 16 else .045, pan); last_click = t
    elif ty == 'x' and e.get('vis'):
        add(fx, pop(1), t, .07, pan); add(fx, thump(1, 95), t, .1, pan)
    elif ty == 'drop':
        add(fx, falling(.42), t - .42, .3, 0); add(fx, thump(1, 58), t, .6, 0); add(fx, pop(1), t, .25, 0); add(fx, crash(.6), t, .1, .1)
    elif ty == 'yearland':
        for k6 in range(7): add(fx, click(2.2, .6), t - .3 + k6 * .045, .045, -.7)
add(fx, whoosh(.5), cue['dive'] - .15, .22, -.2)
wat = lp(noise(1.4), 380) * np.sin(np.linspace(0, np.pi, int(1.4 * SR))); add(fx, norm(wat), cue['dive'], .1, 0)
add(fx, pop(1), cue['surface'], .15, .3)
for t0, d, v in [(4.0, 1.2, .22), (15.0, 1.0, .18), (28.4, 1.4, .2), (43.4, 1.4, .22), (52.6, 1.6, .26)]: add(fx, whoosh(d), t0, v, 0)
for k7, t in enumerate(np.arange(43.6, 53.4, .25)):                                    # every line running: rail clacks in pairs
    v = .05 * min(1, (t - 43.6) / .8) * min(1, (53.4 - t) / 1.0)
    add(fx, clack(1.0 + .1 * (k7 % 3), .7), float(t), v, [-.7, .5, -.2, .8, -.5, .2][k7 % 6])
for k8 in range(26): add(fx, click(2.4, .5), tKm - 1.3 + k8 * .05, .035, -.7)        # km drums rolling into the landing

# ---------------------------------------------------------------- narration
vo = np.zeros(N, np.float32)
lines = json.load(open(os.path.join(HERE, 'lines.json')))
for L in lines:
    y, sr = sf.read(os.path.join(HERE, 'voices', L['id'] + '.wav')); y = soxr.resample(y.astype(np.float32), sr, SR)
    i = int(VO[L['id']] * SR); vo[i:i + len(y)] += y[:N - i]
vo = hp(vo, 70); vo = compress(vo / (np.abs(vo).max() + 1e-9) * .8, thr=.2, ratio=3.0, att=.004, rel=.1)
vo2 = np.stack([vo, vo], 1); vo2 = vo2 * .88 + S.room(vo2, size=.2, mix=.1) * .12
env = np.convolve(np.abs(vo), np.ones(int(.05 * SR)) / int(.05 * SR), 'same'); on = (env > .02).astype(np.float32)
dk = np.zeros(N, np.float32); gg = 0.
for j in range(0, N, 240):
    tg = on[j]; gg += (tg - gg) * (240 / int(.06 * SR) if tg > gg else 240 / int(.35 * SR)); dk[j:j + 240] = gg
duck = (1 - (1 - 10 ** (-8 / 20)) * dk)[:, None]

def rms(x): m = np.abs(x).max(1) > 1e-4; return float(np.sqrt(np.mean(x[m] ** 2))) if m.any() else 1.
vr, mr, fr = rms(vo2), rms(music), rms(fx)
mix = vo2 + music * duck * (vr / mr) * 10 ** (-8 / 20) + fx * (vr / fr) * 10 ** (-13 / 20)
mix = np.stack([hp(mix[:, c], 38, 4) for c in range(2)], 1)
mix = mix - .45 * np.stack([lp(mix[:, c], 75, 2) for c in range(2)], 1)
fade = np.ones(N, np.float32); f0 = N - int(.9 * SR); fade[f0:] = np.linspace(1, 0, N - f0) ** 1.5; mix *= fade[:, None]
mix = np.stack([limit(mix[:, c], .9) for c in range(2)], 1)
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
sf.write(os.path.join(HERE, 'out/mix.wav'), mix.astype(np.float32), SR, subtype='PCM_24')
open(os.path.join(HERE, 'out/credits.txt'), 'w').write('\n'.join(S.credits(sorted(used))) + '\n')
print('mix', mix.shape[0] / SR, 's; rms vo/music/fx dB', [round(20 * np.log10(v), 1) for v in (vr, mr, fr)], 'peak', float(np.abs(mix).max()))
