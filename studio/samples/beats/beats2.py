"""Second round: five faster, punchier original beats built on short repeating hooks. usage: beats2.py <video_dir> <out_dir>"""
import sys
from beats import *
def stab(m, d, cut=4200): t = tt(d); return lp(A.saw(hz(m), d, 18, (-10, 0, 10)), cut) * np.exp(-t * 7) * att(t, .003) * rel(t, d, .03)          # bright synth pluck
def square(m, d, duty=.25): t = tt(d); f = hz(m); return sum(np.sin(np.pi * k * duty) / k * np.cos(2 * np.pi * f * k * t) for k in range(1, 22) if f * k < 14000) * np.exp(-t * 2.2) * att(t, .002) * rel(t, d, .02) * .8
def flute(m, d, r): t = tt(d); f = hz(m); v = .005 * np.clip((t - .15) / .2, 0, 1); ph = np.cumsum(f * (1 + v * sin(5.2 * t))) / SR; b = lp(hp(r.standard_normal(len(t)), 1500), 6000) * (.05 + .28 * np.exp(-t * 28)); return (sin(ph) + .38 * sin(2 * ph) + .12 * sin(3 * ph) + b) * att(t, .018) * rel(t, d, .05) * .75
def horns(ms, d): t = tt(d); x = sum(A.saw(hz(m) , d, 16, (-7, 0, 6)) for m in ms) / len(ms); e = att(t, .018) * rel(t, d, .06); return (lp(x, 1500) * .7 + lp(hp(x, 900), 4200) * np.exp(-t * 2.5)) * e
def stomp(r): t = tt(.4); return sin(62 * t + 2.6 * (1 - np.exp(-t * 30))) * np.exp(-t * 12) + .7 * lp(r.standard_normal(len(t)), 900) * np.exp(-t * 28)
def hey(r, root=57, d=.26):                                    # a synthetic crowd shout: many buzzing tones through vowel filters
    t = tt(d); x = sum(A.saw(hz(root + q) * (1 + .06 * np.exp(0)) , d, 24, (int(c),)) for q, c in ((0, -30), (0, 22), (4, -14), (7, 9), (12, 35), (12, -25))) + .8 * r.standard_normal(len(t))
    return (lp(hp(x, 420), 760) * 1.2 + lp(hp(x, 1700), 2500) * .8 + lp(hp(x, 2700), 3400) * .4) * att(t, .02) * np.exp(-t * 7) * rel(t, d, .06) * .5
def roll(m, q, n, step, g0, g1): [m.put(snare(m.r), q + i * step, g0 + (g1 - g0) * i / n, 0, "dry") for i in range(n)]
def four(m, o, g=.95): [m.kick(o + q, g) for q in range(4)]

def pop_rocket(bars=16):                                       # dance-pop: A A B A hook, off-beat bass
    m = Mix(bars, 124, 0, 21); RT = [45, 41, 48, 43]; CH = [[69, 72, 76], [69, 72, 77], [67, 72, 76], [67, 71, 74]]
    H = [(0, 76, .5), (.5, 76, .25), (.75, 79, .5), (1.5, 81, .5), (2.25, 79, .25), (2.5, 76, .5), (3.25, 74, .25), (3.5, 72, .5)]; E = [(0, 76, .5), (.5, 76, .25), (.75, 79, .5), (1.5, 81, .5), (2.25, 84, .25), (2.5, 83, .5), (3.25, 79, .25), (3.5, 74, .5)]
    for b in range(bars):
        o = b * 4; c = CH[b % 4]; four(m, o)
        for q in (1, 3): m.put(clap(m.r), o + q, .55, 0, "dry"); m.put(snare(m.r), o + q, .22, 0, "dry")
        for q in range(4): m.put(hat(m.r, 1), o + q + .5, .34, .2, "dry"); m.put(upright(RT[b % 4], .28), o + q + .5, .75, 0, "duck"); m.put(upright(RT[b % 4] + 12, .16), o + q + .75, .4, 0, "duck")
        for q in range(16): m.put(shaker(m.r), o + q / 4, .30 if q % 4 == 2 else .14, -.3)
        for q in (0, .75, 1.5, 2.5, 3.25): m.put(saws(c, .3, 3000, 12), o + q, .30, 0, "duck")
        for q, n, d in (E if b % 4 == 3 else H):
            m.put(stab(n, .34), o + q, .50, .08); m.put(stab(n + 12, .25, 6000), o + q, .16, -.3); (b // 4 % 2) and m.put(A.bell(n + 12, .5), o + q, .13, .35)
        if b % 8 == 7: roll(m, o + 2, 8, .25, .10, .38)
        if b % 8 == 0: m.put(A.crash(m.r), o, .8, 0, "dry")
    return m.done(.03)
def brass_party(bars=16):                                      # marching-band funk: call from the horns, answer from the crowd
    m = Mix(bars, 118, .08, 23); RT = [43, 43, 48, 50]; UP = [[67, 71, 74], [67, 71, 74], [67, 72, 76], [66, 69, 74]]
    H = [(0, 74, .22), (.5, 74, .22), (.75, 76, .22), (1.25, 79, .45), (2, 76, .22), (2.5, 74, .4)]; T = [(0, 74, .22), (.5, 74, .22), (.75, 76, .22), (1.25, 81, .45), (2, 79, .22), (2.5, 78, .22), (3, 74, .22), (3.5, 78, .22)]
    for b in range(bars):
        o = b * 4; k = RT[b % 4]
        for q in (0, .75, 2, 2.75): m.kick(o + q, .95 if q % 2 == 0 else .7)
        for q in (1, 3): m.put(snare(m.r), o + q, .6, 0, "dry"); m.put(clap(m.r), o + q, .5)
        for q in range(16): m.put(snare(m.r), o + q / 4, (.05, .10, .07, .12)[q % 4], .15, "dry"); m.put(hat(m.r), o + q / 4, .2 if q % 2 == 0 else .1, .3, "dry")
        for q, n in ((0, 0), (.75, 0), (1.5, 7), (2, 12), (2.75, 7), (3.5, 5 if b % 4 != 3 else -2)): m.put(saws([k + n], .24, 900, 6), o + q, .8, 0, "duck"); m.put(upright(k + n, .24), o + q, .45, 0, "duck")
        L = T if b % 4 == 3 else H
        for q, n, d in L: m.put(horns([n, n - 12], d * m.b * 1.35), o + q, .62, .1); m.put(horns([UP[b % 4][0], UP[b % 4][1]], d * m.b * 1.2), o + q, .25, -.35)
        if b % 4 != 3: m.put(hey(m.r, 55), o + 3, .55, -.1); m.put(hey(m.r, 55), o + 3.5, .65, .1)
        if b % 8 == 7: roll(m, o + 3, 4, .25, .2, .5)
        if b % 8 == 0: m.put(A.crash(m.r), o, .9, 0, "dry")
    return m.done(.035)
def arcade_run(bars=16):                                       # video-game chase
    m = Mix(bars, 144, 0, 25); RT = [48, 43, 45, 41]; CH = [[72, 76, 79], [71, 74, 79], [72, 76, 81], [72, 77, 81]]
    H = [[(0, 84, .5), (.5, 79, .5), (1, 76, .5), (1.5, 79, .5), (2, 84, .5), (2.5, 86, .5), (3, 88, 1)], [(0, 86, .5), (.5, 83, .5), (1, 79, .5), (1.5, 83, .5), (2, 86, .5), (2.5, 88, .5), (3, 86, 1)], [(0, 84, .5), (.5, 81, .5), (1, 76, .5), (1.5, 81, .5), (2, 84, .5), (2.5, 88, .5), (3, 91, 1)], [(0, 89, .5), (.5, 88, .5), (1, 86, .5), (1.5, 84, .5), (2, 81, .5), (2.5, 83, .5), (3, 84, .5), (3.5, 86, .5)]]
    for b in range(bars):
        o = b * 4; k = RT[b % 4]; c = CH[b % 4]
        for q in (0, 1.5, 2): m.kick(o + q, .9)
        for q in (1, 3): m.put(snare(m.r), o + q, .62, 0, "dry")
        for q in range(8): m.put(hat(m.r, q == 7), o + q / 2, .26 if q % 2 else .34, .2, "dry"); m.put(square(k + (12 if q % 2 else 0), .5 * m.b, .5), o + q / 2, .42, 0, "duck")
        for q in range(16): m.put(square(c[q % 3] , .22 * m.b, .125), o + q / 4, .13, -.45 if q % 2 else .45)
        for q, n, d in H[b % 4]: m.put(square(n, d * m.b * .95, .25), o + q, .42, .05); (b // 4 % 2) and m.put(square(n - 12, d * m.b * .95, .5), o + q, .2, -.2)
        if b % 4 == 3: roll(m, o + 3, 4, .25, .2, .5)
        if b % 8 == 0: m.put(A.crash(m.r), o, .7, 0, "dry")
    return m.done(.02, 7)
def flute_flex(bars=12):                                       # trap with a cheeky flute riff
    m = Mix(bars, 148, 0, 27); RT = [40, 40, 36, 35]
    H = [(0, 83, .5), (.75, 83, .25), (1, 86, .5), (1.75, 83, .25), (2, 81, .5), (2.5, 79, .5), (3, 76, .75), (4, 79, .5), (4.75, 79, .25), (5, 81, .5), (5.75, 79, .25), (6, 76, 1.2)]; E = [(0, 83, .5), (.75, 83, .25), (1, 86, .5), (1.75, 88, .25), (2, 86, .5), (2.5, 83, .5), (3, 79, .75), (4, 78, .5), (4.75, 78, .25), (5, 81, .5), (5.75, 78, .25), (6, 75, 1.2)]
    for b in range(bars):
        o = b * 4; k = RT[b % 4]
        for q, d in (((0, 1.4), (1.75, .5), (2.5, 1.2)) if b % 2 == 0 else ((0, 1), (1.25, .5), (3.25, .6))): m.kick(o + q, .95); m.put(b808(k, d * m.b * 1.2), o + q, .85, 0, "duck"); m.put(b808(k + 12, d * m.b), o + q, .28, 0, "duck")
        m.put(clap(m.r), o + 2, .75, 0, "dry"); m.put(snare(m.r), o + 2, .5, 0, "dry")
        for q in range(8): m.put(hat(m.r), o + q / 2, .42, .15, "dry")
        for i in range(6 if b % 2 else 3): m.put(hat(m.r), o + (3 if b % 2 else 1.5) + i / 6, .22 + .03 * i, -.2, "dry")
        m.put(hat(m.r, 1), o + 3.5, .22, .3, "dry")
        for q in (0, 1.5, 3): [m.put(string(n, .3, .8, .98, i), o + q, .14, (-.4, 0, .4)[i]) for i, n in enumerate([[64, 67, 71], [64, 67, 71], [64, 67, 72], [63, 66, 71]][b % 4])]
        if b % 4 == 3: m.put(hey(m.r, 52), o + 3, .4)
        if b % 8 == 0: m.put(A.crash(m.r), o, .5, 0, "dry")
    for two in range(bars // 2):
        for q, n, d in (E if two % 2 else H): m.put(flute(n, d * m.b, m.r), two * 8 + q, .52, .05); two % 4 > 1 and m.put(A.bell(n, .5), two * 8 + q, .15, -.4)
    return m.done(.04)
def stomp_shout(bars=16):                                      # festival folk: stomps, claps, shouts and a singable tune
    m = Mix(bars, 128, .05, 29); CH = [[62, 66, 69], [59, 62, 66], [55, 59, 62], [57, 61, 64]]; RT = [38, 47, 43, 45]
    A1 = [(0, 78, .5), (.5, 78, .5), (1, 81, .5), (1.5, 78, .5), (2, 76, .5), (2.5, 74, 1)]; B1 = [(0, 74, .5), (.5, 76, .5), (1, 78, .5), (1.5, 74, .5), (2, 71, .5), (2.5, 74, 1)]; C1 = [(0, 78, .5), (.5, 78, .5), (1, 81, .5), (1.5, 83, .5), (2, 81, .5), (2.5, 78, 1)]; D1 = [(0, 76, .5), (.5, 78, .5), (1, 76, .5), (1.5, 73, .5), (2, 74, .5), (2.5, 76, .5), (3, 73, .5)]
    for b in range(bars):
        o = b * 4; c = CH[b % 4]
        for q in range(4): m.put(stomp(m.r), o + q, .9 if q % 2 == 0 else .6, 0, "dry"); m.k.append(m.at(o + q))
        for q in (1, 3): m.put(clap(m.r), o + q, .7, .1); m.put(clap(m.r), o + q + .02, .4, -.3)
        for q in range(8): m.put(shaker(m.r), o + q / 2, .5 if q % 2 else .25, .35)
        for q in range(8): n = c[(0, 1, 2, 1)[q % 4]] + 12 * (q % 4 == 2); m.put(string(n + 12, .3, .9, .985, q), o + q / 2, .34, -.3); m.put(string(c[q % 3] + 12, .22, .8, .98, q + 3), o + q / 2 + .25, .16, -.45)
        for q, n in ((0, 0), (1.5, 0), (2, 7), (3, 0)): m.put(upright(RT[b % 4] + (n if RT[b % 4] < 45 else -5 * (n > 0)), .4), o + q, .7, 0, "duck")
        for q, n, d in (A1, B1, C1, D1)[b % 4]: m.put(whistle(n, d * m.b, m.r), o + q, .34, .1); m.put(string(n, d * m.b + .2, .8, .994), o + q, .30, .2); (b // 4 % 2) and m.put(A.bell(n, .6), o + q, .15, -.2)
        if b % 2: m.put(hey(m.r, 57), o + 3.5 if b % 4 != 3 else o + 3.75, .7)
        if b % 8 == 0: m.put(A.crash(m.r), o, .8, 0, "dry")
    return m.done(.04)
BEATS = [("6", "Pop Rocket", pop_rocket), ("7", "Brass Party", brass_party), ("8", "Arcade Run", arcade_run), ("9", "Flute Flex", flute_flex), ("10", "Stomp and Shout", stomp_shout)]
if __name__ == "__main__": export(BEATS, sys.argv[1], sys.argv[2])
