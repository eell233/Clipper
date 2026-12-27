"""Third round: five original Jersey-club-style beats. The bounce is the five-kick bar (1, 2, 3, the "a" of 3, the "and" of 4) with triplet kick rolls; every sound, "voices" included, is synthesised.
usage: beats3.py <video_dir> <out_dir>"""
import sys
from scipy.signal import iirpeak, lfilter
from beats import *
from beats2 import stab, flute, horns
def jkick(big=1): t = tt(.24); return np.tanh(1.8 * (sin(56 * t + 5.2 * (1 - np.exp(-t * 38))) * np.exp(-t * 12) + .45 * sin(190 * t) * np.exp(-t * 48) + .35 * np.exp(-t * 330) * sin(2300 * t))) * rel(t, .24, .03) * big
def squeak(up=1): t = tt(.085); f = np.where(np.ones_like(t) > 0, 1150 + (520 if up else -380) * np.sin(np.pi * t / .085 * .9), 0); ph = np.cumsum(f) / SR; return (sin(ph) + .5 * sin(2.02 * ph) + .28 * sin(3.4 * ph)) * np.sin(np.pi * t / .085) ** .6 * (.8 + .2 * sin(95 * t)) * .6
VOW = {"ah": ((760, 1.), (1180, .7), (2600, .28)), "oh": ((480, 1.), (860, .55), (2500, .14)), "eh": ((560, 1.), (1800, .6), (2550, .3)), "ee": ((320, 1.), (2250, .5), (3000, .35)), "oo": ((340, 1.), (780, .28), (2300, .08))}
def chop(m, d, v="ah", r=None, slide=0):                        # a sung syllable, chopped
    t = tt(d); g = hz(m) * 2 ** (slide / 12 * np.exp(-t * 28)) * (1 + .005 * sin(5.8 * t) * np.clip(t / .15, 0, 1)); ph = np.cumsum(g) / SR; x = sum(np.sin(2 * np.pi * k * (ph * c + k * .07)) / k ** 1.05 for c in (.996, 1.004) for k in range(1, 26) if hz(m) * k < 9000); y = .12 * lp(x, 600)
    for f, a in VOW[v]: b, q = iirpeak(f, 5.5, fs=SR); y = y + a * lfilter(b, q, x)
    if r is not None: y = y + .05 * hp(r.standard_normal(len(t)), 3500) * np.exp(-t * 26)
    return y / (np.abs(y).max() + 1e-9) * att(t, .008) * rel(t, d, .025)
def piano(m, d): t = tt(d); f = hz(m); return sum(sin(f * k * (1 + .0002 * k * k) * t) * np.exp(-t * (2.2 + 1.5 * k)) / k ** 1.05 for k in range(1, 11) if f * k < 13000) * att(t, .002) * rel(t, d, .05) * .6
BOUNCE = (0, 1, 2, 2.75, 3.5); ROLL = (0, 1, 2, 2.75, 3, 3 + 1 / 3, 3 + 2 / 3); TRIP = (0, 2 / 3, 4 / 3, 2, 2.75, 3.5)
def club(m, b, roots, sq=.30, hats=1, bass=.62):                # drums and bass shared by the whole style
    o = b * 4; K = ROLL if b % 4 == 3 else TRIP if b % 8 == 5 else BOUNCE; k = roots[b % len(roots)]
    for i, q in enumerate(K): m.put(jkick(), o + q, .95 if q in (0, 1, 2) else .82, 0, "dry"); m.k.append(m.at(o + q)); nx = (K[i + 1] if i + 1 < len(K) else 4) - q; m.put(b808(k, min(nx, .9) * m.b), o + q, bass, 0, "duck"); m.put(upright(k + 12, min(nx, .5) * m.b), o + q, bass * .5, 0, "duck")
    for q in (1, 3): m.put(clap(m.r), o + q, .72, 0, "dry")
    for q in (2.75, 3.5): m.put(clap(m.r), o + q, .28, .25, "dry")
    if sq: [m.put(squeak(i % 2), o + q, sq, (-.35, .35)[i % 2]) for i, q in enumerate((.5, .75, 1.5, 1.75, 2.5, 3.25))]
    if hats: [m.put(hat(m.r, q == 7), o + q / 2, .32 if q % 2 else .16, .2, "dry") for q in range(8)]
    if b % 8 == 0: m.put(A.crash(m.r), o, .7, 0, "dry")
def fillstop(m, b):                                              # the half-bar of nothing before the hook drops back in
    if b % 8 == 7: a, z = int(m.at(b * 4 + 3.0) * SR), int(m.at(b * 4 + 4) * SR); m.x["wet"][a:z] *= .25
def notes(m, o, L, f, g, p=0.): [m.put(f(n, d, i), o + q, g, p) for i, (q, n, d) in enumerate(L)]

def club_classic(bars=16):                                      # raw and vocal: the chops are the tune
    m = Mix(bars, 138, 0, 31); RT = [45, 45, 41, 43]; V = ("ah", "ah", "eh", "oh", "ah", "ee", "oh")
    H = [(0, 69, .3), (.5, 69, .2), (.75, 72, .3), (1.5, 76, .3), (2, 74, .2), (2.5, 72, .3), (3.25, 69, .4)]; E = [(0, 69, .3), (.5, 69, .2), (.75, 72, .3), (1.5, 76, .3), (2, 79, .2), (2.5, 76, .3), (3.25, 74, .4)]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .34); L = E if b % 4 == 3 else H
        notes(m, o, L, lambda n, d, i: chop(n, d * m.b * 1.5, V[i], m.r, 2 if i in (2, 5) else 0), .62, .05)
        if b // 4 % 2: notes(m, o, L, lambda n, d, i: chop(n + 12, d * m.b * 1.2, V[i], m.r), .20, -.4)
        for q in (0, 1.5, 2.75): m.put(saws([[57, 60, 64], [57, 60, 64], [53, 57, 60], [55, 59, 62]][b % 4], .22, 2200), o + q, .34, .3, "duck")
        fillstop(m, b)
    return m.done(.03)
def sweet_jersey(bars=16):                                      # smooth chords with the same bounce
    m = Mix(bars, 134, 0, 33); RT = [41, 43, 40, 45]; CH = [[65, 69, 72, 76], [67, 71, 74, 77], [64, 67, 71, 74], [64, 69, 72, 79]]
    H = [[(0, 84, .5), (.75, 81, .4), (1.5, 79, .4), (2, 81, .5), (2.75, 76, .8)], [(0, 83, .5), (.75, 81, .4), (1.5, 79, .4), (2, 77, .5), (2.75, 79, .8)], [(0, 79, .5), (.75, 81, .4), (1.5, 83, .4), (2, 79, .5), (2.75, 74, .8)], [(0, 76, .5), (.75, 79, .4), (1.5, 81, .4), (2, 84, .5), (2.75, 81, .5), (3.5, 79, .3)]]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .20, bass=.56)
        for q, d in ((0, .7), (.75, .6), (1.5, .9), (2.75, .9)): [m.put(rhodes(n, d * m.b), o + q, .20, (-.4, -.1, .2, .4)[i], "duck") for i, n in enumerate(CH[b % 4])]
        notes(m, o, H[b % 4], lambda n, d, i: chop(n - 12, d * m.b, ("oo", "ah", "oh", "ah", "oo", "ah")[i], m.r, 1.5 if i == 0 else 0), .54, .05); notes(m, o, H[b % 4], lambda n, d, i: A.bell(n, .8), .24, -.3)
        if b // 4 % 2: notes(m, o, H[b % 4], lambda n, d, i: kalimba(n + 12, .6), .13, .4)
    return m.done(.05, 4)
def flute_club(bars=16):                                        # a cheeky flute over the bounce
    m = Mix(bars, 140, 0, 35); RT = [40, 40, 48, 47]
    H = [(0, 83, .4), (.75, 83, .2), (1, 86, .4), (1.75, 83, .2), (2, 81, .3), (2.5, 79, .3), (2.75, 76, .5), (3.5, 79, .4)]; E = [(0, 84, .4), (.75, 84, .2), (1, 88, .4), (1.75, 84, .2), (2, 83, .3), (2.5, 79, .3), (2.75, 76, .5), (3.5, 79, .4)]; X = [(0, 83, .4), (.75, 83, .2), (1, 87, .4), (1.75, 83, .2), (2, 81, .3), (2.5, 78, .3), (2.75, 75, .5), (3.5, 78, .4)]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .28); L = (H, H, E, X)[b % 4]; notes(m, o, L, lambda n, d, i: flute(n, d * m.b * 1.1, m.r), .60, .05)
        if b // 4 % 2: notes(m, o, L, lambda n, d, i: stab(n - 12, .22), .20, -.35)
        for q, v in ((.5, "ah"), (1.5, "ah"), (3.25, "eh")): m.put(chop(64 if b % 4 < 3 else 63, .12, v, m.r), o + q, .34, .4)
        fillstop(m, b)
    return m.done(.035)
def brass_club(bars=16):                                        # horns and crowd: the loudest one
    m = Mix(bars, 138, 0, 37); RT = [43, 43, 46, 41]; UP = [[67, 70, 74], [67, 70, 74], [65, 70, 74], [65, 69, 72]]
    H = [(0, 74, .25), (.75, 74, .25), (1.5, 77, .3), (2, 74, .25), (2.75, 79, .5), (3.5, 77, .3)]; E = [(0, 74, .25), (.75, 74, .25), (1.5, 77, .3), (2, 82, .25), (2.75, 81, .5), (3.5, 77, .3)]; X = [(0, 72, .25), (.75, 72, .25), (1.5, 74, .3), (2, 77, .25), (2.75, 81, .5), (3.5, 77, .3)]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .24); L = (H, H, E, X)[b % 4]; notes(m, o, L, lambda n, d, i: horns([n, n - 12], d * m.b * 1.5), .66, .05); notes(m, o, L, lambda n, d, i: horns(UP[b % 4], d * m.b * 1.2), .30, -.35)
        for q in (1, 3): m.put(chop(67, .16, "eh", m.r, 3), o + q, .42, -.3); m.put(chop(55, .16, "eh", m.r, 3), o + q, .42, .3)
        if b // 4 % 2: [m.put(stab([79, 82, 86, 82][i % 4] if b % 4 != 3 else [77, 81, 84, 81][i % 4], .16), o + i / 4, .11, .45 if i % 2 else -.45) for i in range(16)]
        fillstop(m, b)
    return m.done(.035)
def piano_club(bars=16):                                        # happy house piano, most sing-along
    m = Mix(bars, 136, 0, 39); RT = [41, 43, 45, 48]; CH = [[65, 69, 72], [67, 71, 74], [69, 72, 76], [67, 72, 76]]
    H = [[(0, 81, .4), (.5, 79, .3), (.75, 81, .5), (1.5, 84, .5), (2.25, 81, .3), (2.75, 79, .5)], [(0, 79, .4), (.5, 77, .3), (.75, 79, .5), (1.5, 83, .5), (2.25, 79, .3), (2.75, 74, .5)], [(0, 76, .4), (.5, 76, .3), (.75, 79, .5), (1.5, 81, .5), (2.25, 79, .3), (2.75, 76, .5)], [(0, 76, .4), (.5, 79, .3), (.75, 84, .5), (1.5, 83, .5), (2.25, 79, .3), (2.75, 76, .5), (3.5, 79, .3)]]
    for b in range(bars):
        o = b * 4; club(m, b, RT, .22)
        for q in (0, .75, 1.5, 2.25, 2.75, 3.5): [m.put(piano(n, .42), o + q, .40, (-.3, 0, .3)[i], "duck") for i, n in enumerate(CH[b % 4])]
        notes(m, o, H[b % 4], lambda n, d, i: stab(n, .3, 5200), .46, .05); notes(m, o, H[b % 4], lambda n, d, i: chop(n - 12, d * m.b * .95, ("ah", "ah", "oh", "ah", "eh", "oh", "ah")[i], m.r), .40, -.1)
        if b // 4 % 2: notes(m, o, H[b % 4], lambda n, d, i: A.bell(n + 12, .5), .10, .4)
        fillstop(m, b)
    return m.done(.04)
BEATS = [("11", "Club Classic", club_classic), ("12", "Sweet Jersey", sweet_jersey), ("13", "Flute Club", flute_club), ("14", "Brass Club", brass_club), ("15", "Piano Club", piano_club)]
if __name__ == "__main__": export(BEATS, sys.argv[1], sys.argv[2])
