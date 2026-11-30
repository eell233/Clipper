"""Original score for "One Long Video": clockwork minimalism, 120 BPM, G major.
One instrument joins per stage of the pipeline: marimba (hook) → pizzicato bass (listen) → woodblock (measure)
→ glockenspiel pings (scores) → vibraphone + soft bass drum (reframe, subtitles, sound) → full stop for the turn
→ everything back with the glockenspiel theme → resolve on the circled answer.
Writes music/score.wav (stereo 48 kHz)."""
import sys, os, json, numpy as np, soundfile as sf
LIB = os.environ['LIB']; sys.path.insert(0, LIB)
from core.audio import sampler as S
from core.audio.sfx import SR
HERE = os.path.dirname(os.path.abspath(__file__))
ev = json.load(open(os.path.join(HERE, 'events.json'))); E = ev['ev']; DUR = ev['dur']
C = next(e for e in E if e['type'] == 'cues'); B = C['BEAT']
S.seed(23)
N = []
def n(t, inst, p, d, v=.7, pan=0., g=1., **kw): N.append(dict(t=t, inst=inst, pitch=p, dur=d, vel=v, pan=pan, gain=g, **kw))
bt = lambda b: b * B
def up(p, k): return S.name(S.midi(p) + k)
CH = {'G': ['G', 'B', 'D'], 'Em': ['E', 'G', 'B'], 'C': ['C', 'E', 'G'], 'D': ['D', 'F#', 'A'], 'Am': ['A', 'C', 'E']}
ROOT = {'G': 'G1', 'Em': 'E2', 'C': 'C2', 'D': 'D2', 'Am': 'A1'}
PROG = ['G', 'Em', 'C', 'D']
def chord_at(bar): return PROG[bar % 4]
def arp(ch, o=4):
    r = S.midi(CH[ch][0] + str(o)); t3 = S.midi(CH[ch][1] + str(o)); f5 = S.midi(CH[ch][2] + str(o))
    if t3 < r: t3 += 12
    if f5 < r: f5 += 12
    return [r, f5, t3 + 12, f5, r + 12, f5, t3 + 12, f5]
SIL0, SIL1 = C['silence']

def bar_music(bar, layers, level=1.):
    t0 = bt(bar * 4); ch = chord_at(bar)
    if t0 >= SIL0 - .05 and t0 < SIL1 - .1: return
    if 'mar1' in layers:                                   # the hook: an open fifth, two notes a beat
        r = S.midi(CH[ch][0] + '4'); f = S.midi(CH[ch][2] + '4') + (12 if S.midi(CH[ch][2] + '4') < r else 0)
        for i in range(4): n(t0 + bt(i), 'marimba', r if i % 2 == 0 else f, .4, .55 * level, -.15, .9)
    if 'mar' in layers:
        for i, m in enumerate(arp(ch)):
            t = t0 + bt(i * .5)
            if SIL0 - .05 <= t < SIL1 - .1: continue
            n(t, 'marimba', m, .3, (.6 if i % 2 == 0 else .47) * level, -.15, .9)
    if 'pizz' in layers:
        n(t0, 'contrabass_pizz', ROOT[ch], .5, .72 * level, 0, 1.0)
        n(t0, 'cellos_pizz', up(ROOT[ch], 12), .5, .65 * level, .05, 1.0)
        n(t0 + bt(2.5), 'cellos_pizz', up(ROOT[ch], 19), .3, .5 * level, .1, .9)
    if 'wood' in layers:
        for i in range(4): n(t0 + bt(i), 'woodblock', 'a' if i % 2 == 0 else 'b', None, .34 * level, .35, .5)
    if 'vib' in layers:
        for k, nm in enumerate(CH[ch]): n(t0, 'vibraphone', nm + ('4' if k else '3'), 1.9, .42 * level, -.2 + .2 * k, .7)
    if 'kick' in layers:
        n(t0, 'bass_drum', None, None, .4 * level, 0, .45); n(t0 + bt(2), 'bass_drum', None, None, .28 * level, 0, .35)
    if 'shaker' in layers:
        for i in range(8): n(t0 + bt(i * .5), 'shaker', 'down' if i % 2 == 0 else 'up', None, .22 * level, -.3, .3)

nbars = int(DUR / (4 * B)) + 1
for bar in range(nbars):
    t = bt(bar * 4)
    if t < 5.5: L = ['mar1']
    elif t < 10.5: L = ['mar']
    elif t < 15.5: L = ['mar', 'pizz']
    elif t < 20.5: L = ['mar', 'pizz', 'wood']
    elif t < 32.4: L = ['mar', 'pizz', 'wood']
    elif t < SIL0: L = ['mar', 'pizz', 'wood', 'vib', 'kick']
    elif t < 56: L = ['mar', 'pizz', 'wood', 'vib', 'kick', 'shaker']
    elif t < 58.5: L = ['mar', 'pizz', 'vib']
    else: L = []
    bar_music(bar, L, .9 if t < 10 else 1.)

# glockenspiel pings on the circled moments (mickey-mousing), pitched up the scale
for e in E:
    if e['type'] == 'ping' and e.get('k', 0) < 9:
        p = ['B5', 'D6', 'E6', 'G6', 'A6'][e['k']]; n(e['t'], 'glockenspiel', p, .8, .62, .25, .8)
n(9.25, 'glockenspiel', 'G6', 1.0, .55, .2, .7)            # "one command"

# the turn: a single low bell after the silence starts, then the theme returns with the shorts

THEME = [(0, 'B5', 1), (1, 'D6', .5), (1.5, 'B5', .5), (2, 'A5', 1), (3, 'G5', 1), (4, 'E5', 1), (5, 'G5', .5), (5.5, 'A5', .5), (6, 'B5', 2),
         (8, 'B5', 1), (9, 'D6', .5), (9.5, 'E6', .5), (10, 'D6', 1), (11, 'B5', 1), (12, 'A5', 1.5), (13.5, 'G5', .5), (14, 'A5', 2)]
th0 = 48.5
for (o, p, d) in THEME: n(th0 + bt(o), 'glockenspiel', p, d * B, .5, .2, .75)
n(SIL1 - bt(1), 'sus_cymbal', 'cresc', None, .3, 0, .3)

# the answer: circled on the beat, resolve on G
ping = next(e['t'] for e in E if e['type'] == 'ping' and e.get('k') == 9)
for p in ['G2', 'D3', 'G3', 'B3', 'D4', 'G4', 'B4']: n(ping, 'harp', p, 3.5, .55, 0, .6)
for p, pan in [('G3', -.2), ('B3', 0), ('D4', .2)]: n(ping, 'vibraphone', p, 3.5, .45, pan, .7)
n(ping, 'glockenspiel', 'G6', 2.5, .6, .25, .7); n(ping, 'glockenspiel', 'D6', 2.5, .5, .25, .6)
n(ping, 'contrabass', 'G1', 3, .4, 0, .6, attack=.2)

N.sort(key=lambda e: e['t'])
mix = S.render(N, dur=DUR + 1, master=False)
mix = S.room(mix, size=.4, mix=.15)
os.makedirs(os.path.join(HERE, 'music'), exist_ok=True)
sf.write(os.path.join(HERE, 'music/score.wav'), mix.astype(np.float32), SR)
print('notes', len(N), 'peak', float(np.abs(mix).max()))
open(os.path.join(HERE, 'music/credits.txt'), 'w').write('\n'.join(S.credits(sorted({e['inst'] for e in N}))) + '\n')
