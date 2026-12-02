"""Word-timestamp-driven timeline: shot boundaries and caption chunks (pure python, no bpy)."""
import json, os, re

FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')
_d = json.load(open(os.path.join(BUILD, 'words.json')))
WORDS = _d['words']
BACKEND = _d['backend']
NFRAMES = int(round(_d['duration'] * FPS))
DURATION = NFRAMES / FPS

BY_LINE = {}
for w in WORDS:
    BY_LINE.setdefault(w['line'], []).append(w)


def wt(line, idx, key='start'):
    return BY_LINE[line][idx][key]


# (shot name, (line, word index) that the shot starts on)
ANCHORS = [
    ('face_hook', (1, 0)), ('heads_pop', (1, 6)),
    ('tower_bell', (2, 0)),
    ('goblin_ear', (3, 0)),
    ('horde_wide', (4, 0)), ('plank_pull', (4, 5)),
    ('gate_bonk', (5, 0)),
    ('climb_deadpan', (6, 0)),
    ('knights_gallop', (7, 0)),
    ('knight_hero', (8, 0)), ('horses_stolen', (8, 4)),
    ('tv_wide', (9, 0)), ('tv_close', (9, 6)),
    ('farmer_bigger', (10, 0)), ('stomp', (10, 6)),
    ('hill_opens', (11, 0)), ('giant_rises', (11, 4)),
    ('kick', (12, 0)),
    ('king_low', (13, 0)), ('king_attitude', (13, 7)),
    ('grandma', (14, 0)),
    ('charge_track', (15, 0)), ('epic_wide', (15, 6)),
    ('goblins_flee', (16, 0)), ('saved_cheer', (16, 2)), ('party_night', (16, 4)),
    ('wake_up', (17, 0)), ('drums_forest', (17, 4)), ('face_loop', (17, 10)),
]
LEAD_FRAMES = 2  # cut lands just before the word

SHOTS = []
for i, (name, (ln, wi)) in enumerate(ANCHORS):
    f0 = 0 if i == 0 else max(0, int(round(wt(ln, wi) * FPS)) - LEAD_FRAMES)
    SHOTS.append(dict(name=name, f0=f0))
for i, s in enumerate(SHOTS):
    s['f1'] = SHOTS[i + 1]['f0'] if i + 1 < len(SHOTS) else NFRAMES
    s['t0'] = s['f0'] / FPS
    s['dur'] = (s['f1'] - s['f0']) / FPS
SHOT_BY_NAME = {s['name']: s for s in SHOTS}


def shot_at(f):
    for s in SHOTS:
        if s['f0'] <= f < s['f1']:
            return s
    return SHOTS[-1]


def local(name, line, idx, key='start'):
    """Time of a word relative to the start of a shot."""
    return wt(line, idx, key) - SHOT_BY_NAME[name]['t0']


DRUM_BEATS = [0.0, 0.18, 0.5, 0.75]


def drum_beats(t0_global, t1_global):
    """Global times of forest drum hits (pattern repeats every 1.0s) - shared by shots and audio."""
    out, n = [], 0
    while True:
        for b in DRUM_BEATS:
            g = t0_global + n * 1.0 + b
            if g >= t1_global:
                return out
            out.append(g)
        n += 1


def whip_window_global():
    tthe = local('king_low', 13, 2)
    return SHOT_BY_NAME['king_low']['t0'] + tthe - 0.42, SHOT_BY_NAME['king_low']['t0'] + tthe - 0.12


# ----------------------------------------------------------------------------- captions
STOP = {'the', 'a', 'of', 'to', 'it', 'in', 'is', 'and', 'on', 'you', 'your', 'their', 'her', 'they', 'from',
        'if', 'so', 'me', 'up', 'at', 'all', 'one', 'two', 'that\'s', 'when', 'but', 'then'}


def build_chunks():
    """2-3 word chunks, never spanning a phrase boundary. One yellow word per chunk."""
    chunks = []
    phrases = {}
    for i, w in enumerate(WORDS):
        phrases.setdefault(w['phrase'], []).append(i)
    for p in sorted(phrases):
        idx = phrases[p]
        n = len(idx)
        sizes = []
        while n > 0:
            if n <= 3:
                sizes.append(n); n = 0
            elif n == 4:
                sizes += [2, 2]; n = 0
            else:
                sizes.append(3); n -= 3
        k = 0
        for sz in sizes:
            ids = idx[k:k + sz]; k += sz
            ws = [WORDS[j] for j in ids]
            em = [j for j, w in zip(ids, ws) if w['emph']]
            if em:
                hi = em[0]
            else:
                cand = [(len(WORDS[j]['word']) if WORDS[j]['word'].lower() not in STOP else 0, j) for j in ids]
                hi = max(cand)[1]
            chunks.append(dict(words=[WORDS[j]['word'].upper() for j in ids], hi=ids.index(hi),
                               start=ws[0]['start'], end=ws[-1]['end'], wstarts=[w['start'] for w in ws]))
    for i, c in enumerate(chunks):  # display until next chunk (or hold a little after speech)
        nxt = chunks[i + 1]['start'] if i + 1 < len(chunks) else DURATION
        c['show_end'] = min(nxt, c['end'] + 0.45) if nxt - c['end'] > 0.6 else nxt
    return chunks


CHUNKS = build_chunks()

if __name__ == '__main__':
    print(BACKEND, NFRAMES, DURATION)
    for s in SHOTS:
        flag = '' if 1.2 <= s['dur'] <= 3.05 else '  <-- check'
        print(f"{s['name']:16s} {s['t0']:6.2f}  {s['dur']:.2f}s{flag}")
    print(len(CHUNKS), 'chunks')
    for c in CHUNKS[:12]:
        print(c['start'], c['words'], c['hi'])
