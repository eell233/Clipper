"""All audio generated with numpy: SFX, ambience and an original piano/synth score.
No voice anywhere. The mix is built to loop: tails past the end fold back to the start."""
import math
import numpy as np

SR = 48000
DUR = 60.0
N = int(SR * DUR)
TAU = 2 * math.pi
rng = np.random.default_rng(77)


# ------------------------------------------------------------------ dsp helpers
def tt(d):
    return np.arange(int(d * SR)) / SR


def noise(d):
    return rng.standard_normal(int(d * SR))


def bp(x, lo=20, hi=20000, order=4):
    if len(x) < 8:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-3
    g = 1 / (1 + (lo / f) ** order) * 1 / (1 + (f / hi) ** order)
    return np.fft.irfft(X * g, len(x))


def env(d, a=0.003, decay=10.0):
    t = tt(d)
    e = np.exp(-t * decay)
    na = max(1, int(a * SR))
    e[:na] *= np.linspace(0, 1, na)
    return e


def sweep(f0, f1, d, curve='exp'):
    t = tt(d)
    if curve == 'exp':
        f = f0 * (f1 / f0) ** (t / d)
    else:
        f = f0 + (f1 - f0) * t / d
    return np.sin(TAU * np.cumsum(f) / SR)


def norm(x, p=1.0):
    m = np.max(np.abs(x)) + 1e-9
    return x / m * p


def echo(x, delays=((0.09, 0.35), (0.19, 0.18), (0.31, 0.08))):
    out = np.zeros(len(x) + int(max(d for d, _ in delays) * SR) + 1)
    out[:len(x)] += x
    for d, g in delays:
        k = int(d * SR)
        out[k:k + len(x)] += x * g
    return out


# ------------------------------------------------------------------ sound effects
def s_step(mat='grass', v=0.7):
    if mat == 'grass':
        d = 0.09
        x = bp(noise(d), 250, 2600) * env(d, 0.004, 35)
        grains = (rng.random(len(x)) < 0.004) * rng.standard_normal(len(x)) * 3
        x = x + bp(grains, 800, 4000) * env(d, 0.001, 30)
        return norm(x, 0.35 * v)
    if mat == 'sand':
        d = 0.11
        x = bp(noise(d), 1400, 7500) * env(d, 0.01, 28)
        g = (rng.random(len(x)) < 0.01) * rng.standard_normal(len(x))
        x += bp(g, 2000, 9000) * 2 * env(d, 0.001, 20)
        return norm(x, 0.3 * v)
    if mat == 'wood':
        d = 0.12
        t = tt(d)
        x = (np.sin(TAU * 240 * t) + 0.5 * np.sin(TAU * 480 * t) + 0.3 * np.sin(TAU * 710 * t)) * env(d, 0.001, 38)
        x += bp(noise(d), 1500, 5000) * env(d, 0.0005, 120) * 0.6
        return norm(x, 0.42 * v)
    # stone: short click with cave echo
    d = 0.05
    x = bp(noise(d), 700, 4500) * env(d, 0.0005, 70)
    x += np.sin(TAU * 160 * tt(d)) * env(d, 0.001, 50) * 0.5
    return norm(echo(x, ((0.11, 0.4), (0.23, 0.22), (0.37, 0.1))), 0.38 * v)


def s_land(mat='grass', v=0.9):
    d = 0.22
    t = tt(d)
    th = np.sin(TAU * np.cumsum(120 * np.exp(-t * 6) + 50) / SR) * env(d, 0.002, 14)
    st = s_step(mat, 1.0)
    out = np.zeros(max(len(th), len(st)))
    out[:len(th)] += th * 0.7
    out[:len(st)] += st
    return norm(out, 0.5 * v)


def s_hit(mat='wood'):
    d = 0.1
    t = tt(d)
    if mat == 'wood':
        x = np.sin(TAU * 190 * t) * env(d, 0.001, 30) + bp(noise(d), 300, 2200) * env(d, 0.001, 50) * 0.7
    elif mat == 'stone':
        x = bp(noise(d), 1500, 7000) * env(d, 0.0005, 60) + np.sin(TAU * 300 * t) * env(d, 0.001, 40) * 0.5
    elif mat == 'glass':
        x = np.sin(TAU * 2600 * t) * env(d, 0.001, 30)
    elif mat == 'sand':
        x = bp(noise(d), 800, 6000) * env(d, 0.002, 40)
    else:
        x = bp(noise(d), 300, 2000) * env(d, 0.002, 40)
    return norm(x, 0.45)


def s_rustle(d=0.35, v=1.0):
    x = bp(noise(d), 1800, 8500)
    am = np.abs(bp(noise(d), 5, 40))
    am /= am.max() + 1e-9
    return norm(x * am * env(d, 0.02, 6), 0.4 * v)


def s_break(mat='wood'):
    if mat == 'wood':
        d = 0.35
        t = tt(d)
        thock = np.sin(TAU * np.cumsum(170 * np.exp(-t * 5) + 70) / SR) * env(d, 0.001, 11)
        crunch = bp(noise(d), 300, 2500) * env(d, 0.001, 18)
        cr = (rng.random(len(t)) < 0.002) * rng.standard_normal(len(t)) * 4
        x = thock + 0.6 * crunch + bp(cr, 1000, 5000) * env(d, 0.001, 9)
        return norm(x, 0.85)
    if mat == 'stone':
        d = 0.45
        t = tt(d)
        crack = bp(noise(d), 1200, 9000) * env(d, 0.0005, 22)
        low = np.sin(TAU * np.cumsum(140 * np.exp(-t * 7) + 60) / SR) * env(d, 0.001, 12)
        gr = (rng.random(len(t)) < 0.004) * rng.standard_normal(len(t)) * 3
        x = crack + 0.8 * low + bp(gr, 1500, 6000) * env(d, 0.01, 7)
        return norm(echo(x, ((0.12, 0.3), (0.25, 0.15))), 0.85)
    if mat == 'glass':
        d = 0.7
        x = bp(noise(d), 3000, 12000) * env(d, 0.0005, 18) * 0.6
        for _ in range(28):
            f = rng.uniform(1800, 6500)
            st = rng.uniform(0, 0.25)
            dd = 0.25
            k = int(st * SR)
            ping = np.sin(TAU * f * tt(dd)) * env(dd, 0.0005, rng.uniform(12, 30))
            x[k:k + len(ping)] += ping * rng.uniform(0.2, 0.5)
        return norm(x, 0.8)
    if mat == 'leaf':
        return s_rustle(0.4, 1.2)
    if mat == 'sand':
        d = 0.3
        x = bp(noise(d), 900, 8000) * env(d, 0.002, 12)
        g = (rng.random(len(x)) < 0.01) * rng.standard_normal(len(x))
        x += bp(g, 1500, 8000) * 2 * env(d, 0.002, 9)
        return norm(x, 0.7)
    d = 0.25
    x = bp(noise(d), 200, 2500) * env(d, 0.002, 14)
    return norm(x, 0.7)


def s_place(mat='wood', v=0.8):
    d = 0.2
    t = tt(d)
    thud = np.sin(TAU * np.cumsum(130 * np.exp(-t * 14) + 70) / SR) * env(d, 0.001, 20)
    if mat == 'wood':
        click = np.sin(TAU * 620 * t) * env(d, 0.0005, 55) + bp(noise(d), 1500, 5000) * env(d, 0.0003, 120) * 0.5
    elif mat == 'glass':
        click = np.sin(TAU * 3100 * t) * env(d, 0.0005, 25) * 0.8 + np.sin(TAU * 4700 * t) * env(d, 0.0005, 35) * 0.4
    elif mat == 'leaf':
        click = s_rustle(d, 0.8)[:len(t)]
    else:
        click = bp(noise(d), 1500, 7000) * env(d, 0.0003, 70)
    return norm(thud + 0.7 * click, 0.75 * v)


def s_pickup(n=0):
    f = 560 * 2 ** (min(n, 12) * 2 / 12)
    d = 0.11
    t = tt(d)
    x = sweep(f, f * 1.6, d) * env(d, 0.002, 28) + 0.3 * sweep(2 * f, 3.2 * f, d) * env(d, 0.002, 40)
    return norm(x, 0.55)


def s_blip(p=1.0):
    d = 0.07
    return norm(np.sin(TAU * 900 * p * tt(d)) * env(d, 0.002, 40), 0.35)


def bell(f, d=1.2, decay=3.0, amp=1.0):
    t = tt(d)
    x = (np.sin(TAU * f * t) + 0.45 * np.sin(TAU * f * 2.76 * t) * np.exp(-t * 4) +
         0.25 * np.sin(TAU * f * 5.4 * t) * np.exp(-t * 8))
    return x * env(d, 0.002, decay) * amp


def seq(notes, gap=0.07, d=1.0, decay=4.0):
    out = np.zeros(int((gap * len(notes) + d) * SR) + 10)
    for i, f in enumerate(notes):
        b = bell(f, d, decay)
        k = int(i * gap * SR)
        out[k:k + len(b)] += b * (0.85 ** i)
    return out


def s_chime(p=1.0):
    return norm(seq([1320 * p, 1760 * p], 0.06, 0.9, 4), 0.45)


def s_chime_small(v=0.6):
    return norm(seq([1568, 2093, 2637], 0.08, 1.0, 4), 0.35 * v)


def s_finish(v=1.0):
    x = seq([784, 1047, 1319, 1568, 2093], 0.06, 1.4, 3)
    sh = np.zeros(len(x))
    for _ in range(14):
        f = rng.uniform(3000, 7000)
        k = int(rng.uniform(0.05, 0.8) * SR)
        b = bell(f, 0.3, 14, 0.25)
        sh[k:k + len(b)] += b[:len(sh) - k]
    return norm(x + sh, 0.6 * v)


def s_whoosh(v=1.0, d=0.5):
    t = tt(d)
    n_ = noise(d)
    out = np.zeros(len(t))
    for k, (lo, hi) in enumerate(((200, 900), (600, 2500), (1500, 6000))):
        c = 0.3 + 0.2 * k
        e = np.exp(-((t / d - c) / 0.2) ** 2)
        out += bp(n_, lo, hi) * e * (1.0 - 0.2 * k)
    return norm(out, 0.4 * v)


def s_craft():
    w = s_whoosh(0.8, 0.35)
    c = seq([1047, 1319, 1568, 2093], 0.05, 1.0, 4)
    out = np.zeros(len(w) + len(c))
    out[:len(w)] += w
    k = int(0.07 * SR)
    out[k:k + len(c)] += c * 0.7
    return norm(out, 0.6)


def s_thud(v=1.0):
    d = 0.45
    t = tt(d)
    x = np.sin(TAU * np.cumsum(90 * np.exp(-t * 5) + 40) / SR) * env(d, 0.002, 7)
    x += bp(noise(d), 60, 600) * env(d, 0.002, 12) * 0.7
    return norm(x, 0.9 * v)


def s_jump(v=0.6):
    return norm(s_whoosh(1, 0.18) + 0.2 * bp(noise(0.18), 2000, 6000) * env(0.18, 0.01, 25), 0.25 * v)


def s_pethop(v=0.6):
    d = 0.09
    return norm(sweep(600, 950, d) * env(d, 0.003, 25), 0.18 * v)


def s_pawstep(mat='grass', v=0.6):
    d = 0.025
    return norm(bp(noise(d), 1500, 6000) * env(d, 0.001, 120), 0.1 * v)


def s_yip(p=1.0):
    d = 0.14
    t = tt(d)
    f = 950 * p * (1 + 0.45 * np.sin(np.pi * t / d)) * (1 + 0.03 * np.sin(TAU * 38 * t))
    ph = TAU * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph)) * env(d, 0.005, 12) * np.sin(np.pi * t / d) ** 0.5
    return norm(x, 0.42)


def s_chirp(p=1.0, v=1.0):
    out = np.zeros(int(0.16 * SR))
    for k in range(2):
        d = 0.055
        c = sweep(1150 * p, 1750 * p, d) * env(d, 0.004, 20)
        s0 = int(k * 0.075 * SR)
        out[s0:s0 + len(c)] += c
    return norm(out, 0.32 * v)


def s_bubbles():
    d = 0.7
    out = np.zeros(int(d * SR))
    for _ in range(9):
        f0 = rng.uniform(300, 700)
        dd = 0.05
        b = sweep(f0, f0 * 2.2, dd) * env(dd, 0.003, 30)
        k = int(rng.uniform(0, d - dd) * SR)
        out[k:k + len(b)] += b * rng.uniform(0.4, 1)
    return norm(out, 0.3)


def s_splash(v=1.0):
    d = 0.6
    x = bp(noise(d), 400, 7000) * env(d, 0.004, 7)
    x += bp(noise(d), 100, 500) * env(d, 0.002, 12) * 0.8
    b = s_bubbles()
    out = np.zeros(max(len(x), len(b) + int(0.1 * SR)))
    out[:len(x)] += x
    k = int(0.1 * SR)
    out[k:k + len(b)] += b * 0.6
    return norm(out, 0.75 * v)


def s_shake():
    d = 0.4
    t = tt(d)
    am = 0.5 + 0.5 * np.sin(TAU * 24 * t)
    return norm(bp(noise(d), 1000, 6000) * am * env(d, 0.02, 4), 0.25)


def s_plop():
    d = 0.12
    x = sweep(750, 220, d) * env(d, 0.002, 25) + bp(noise(d), 800, 3000) * env(d, 0.001, 60) * 0.3
    return norm(x, 0.45)


def s_torch():
    d = 0.4
    t = tt(d)
    e = np.minimum(t / 0.08, 1) * np.exp(-t * 6)
    x = bp(noise(d), 400, 4000) * e
    cr = (rng.random(len(t)) < 0.003) * rng.standard_normal(len(t)) * 5
    x += bp(cr, 1500, 8000) * np.exp(-t * 4)
    return norm(x, 0.45)


def s_slimeland(p=1.0):
    d = 0.18
    t = tt(d)
    f = 140 * p * (1 + 0.3 * np.sin(TAU * 25 * t))
    x = np.sin(TAU * np.cumsum(f) / SR) * env(d, 0.003, 18) + bp(noise(d), 200, 1200) * env(d, 0.002, 30) * 0.5
    return norm(x, 0.45)


def s_boing(p=1.0, v=1.0):
    d = 0.45
    t = tt(d)
    f = (140 + 260 * (1 - np.exp(-t * 12))) * p * (1 + 0.18 * np.exp(-t * 4) * np.sin(TAU * 16 * t))
    ph = TAU * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.25 * np.sin(2 * ph)) * env(d, 0.003, 5)
    return norm(x, 0.6 * v)


def s_bonk(v=1.0):
    d = 0.3
    t = tt(d)
    x = np.sin(TAU * np.cumsum(110 * np.exp(-t * 10) + 70) / SR) * env(d, 0.001, 13)
    x += np.sin(TAU * 420 * t) * env(d, 0.0005, 45) * 0.6 + bp(noise(d), 1000, 5000) * env(d, 0.0003, 90) * 0.5
    return norm(x, 0.95 * v)


def s_dust():
    out = np.zeros(int(0.35 * SR))
    for k in range(3):
        d = 0.04
        x = bp(noise(d), 800, 4000) * env(d, 0.001, 70)
        s0 = int(k * 0.11 * SR)
        out[s0:s0 + len(x)] += x
    return norm(out, 0.2)


def s_pop(p=1.0, v=1.0):
    d = 0.08
    return norm(sweep(500 * p, 900 * p, d) * env(d, 0.002, 32), 0.4 * v)


SFX = dict(step=s_step, pawstep=s_pawstep, land=s_land, hit=s_hit, leaf=lambda v=1: s_rustle(0.35, v),
           brk=s_break, place=s_place, pickup=s_pickup, blip=s_blip, chime=s_chime,
           chime_small=s_chime_small, finish=s_finish, whoosh=s_whoosh, craft=s_craft, thud=s_thud,
           jump=s_jump, pethop=s_pethop, yip=s_yip, chirp=s_chirp, bubbles=s_bubbles, splash=s_splash,
           shake=s_shake, plop=s_plop, torch_light=s_torch, slimeland=s_slimeland, boing=s_boing,
           bonk=s_bonk, dust=s_dust, pop=s_pop)
SFX['break'] = s_break


def add(buf, x, t, gain=1.0, pan=0.0):
    """Add mono x at time t into stereo buf, wrapping past the end (loop)."""
    k = int(t * SR) % len(buf)
    n = len(x)
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    idx = (np.arange(n) + k) % len(buf)
    np.add.at(buf[:, 0], idx, x * gain * l * 1.414)
    np.add.at(buf[:, 1], idx, x * gain * r * 1.414)


def add_fast(buf, x, t, gain=1.0, pan=0.0):
    k = int(t * SR) % len(buf)
    n = len(x)
    l, r = math.cos((pan + 1) * math.pi / 4) * 1.414, math.sin((pan + 1) * math.pi / 4) * 1.414
    end = min(k + n, len(buf))
    buf[k:end, 0] += x[:end - k] * gain * l
    buf[k:end, 1] += x[:end - k] * gain * r
    if k + n > len(buf):
        rem = k + n - len(buf)
        buf[:rem, 0] += x[end - k:] * gain * l
        buf[:rem, 1] += x[end - k:] * gain * r


# ------------------------------------------------------------------ ambience
def curve(keys, n=N):
    t = np.arange(n) / SR
    return np.interp(t, [k[0] for k in keys], [k[1] for k in keys])


def ambience():
    buf = np.zeros((N, 2))
    # birdsong: phrases of quick FM chirps; wraps across the loop point
    bird = [(0, 1), (25.8, 1), (26.2, 0.7), (31.6, 0.6), (33.0, 0), (42.7, 0), (43.3, 0.45),
            (45.6, 0.45), (46.2, 0.2), (50.0, 0.1), (50.6, 0), (57.4, 0), (58.6, 1), (60, 1)]
    bt = np.array([k[0] for k in bird])
    bv = np.array([k[1] for k in bird])
    t = 0.0
    while t < DUR:
        dens = np.interp(t, bt, bv)
        t += rng.uniform(0.35, 1.2)
        if rng.random() > dens or t >= DUR:
            continue
        f0 = rng.uniform(2600, 4800)
        pan = rng.uniform(-0.7, 0.7)
        nch = rng.integers(2, 6)
        for c in range(nch):
            d = rng.uniform(0.04, 0.09)
            tt_ = tt(d)
            f = f0 * (1 + 0.25 * np.sin(np.pi * tt_ / d)) * rng.choice([0.9, 1.0, 1.15])
            x = np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * tt_ / d) ** 2
            add_fast(buf, x * 0.13 * np.interp(t, bt, bv) ** 0.5, t + c * rng.uniform(0.08, 0.13), pan=pan)
    # crickets
    ce = curve([(0, 0), (50.4, 0), (51.6, 1), (55.6, 1), (57.4, 0), (60, 0)])
    tN = np.arange(N) / SR
    pulse = (np.sin(TAU * 32 * tN) > 0.3) * (np.sin(TAU * 1.6 * tN) > 0.1)
    cr = np.sin(TAU * 4300 * tN) * pulse * 0.035 * ce
    pulse2 = (np.sin(TAU * 29 * tN + 1) > 0.3) * (np.sin(TAU * 1.25 * tN + 2) > 0.2)
    cr2 = np.sin(TAU * 4700 * tN) * pulse2 * 0.025 * ce
    buf[:, 0] += cr + cr2 * 0.5
    buf[:, 1] += cr * 0.5 + cr2
    # wind (periodic noise so it loops)
    we = curve([(0, 0.35), (26, 0.35), (33, 0.15), (34, 0.0), (43, 0.0), (43.5, 0.3), (46, 0.45),
                (52.6, 0.55), (55, 0.55), (58, 0.35), (60, 0.35)])
    wn = bp(rng.standard_normal(N), 70, 520, 2)
    lfo = 0.6 + 0.4 * np.sin(TAU * tN * 3 / DUR) * np.sin(TAU * tN * 7 / DUR)
    w = norm(wn) * 0.09 * lfo * we
    buf[:, 0] += w
    buf[:, 1] += np.roll(w, 2000)
    # cave drone, rumble and drips
    cv = curve([(0, 0), (33.1, 0), (33.8, 1), (41.4, 1), (43.2, 0.35), (45.6, 0.2), (46.0, 0), (60, 0)])
    drone = (np.sin(TAU * 55 * tN) * 0.5 + np.sin(TAU * 82.4 * tN) * 0.3) * (0.7 + 0.3 * np.sin(TAU * 0.3 * tN))
    rum = norm(bp(rng.standard_normal(N), 30, 160, 2)) * 0.6
    c = (drone * 0.05 + rum * 0.05) * cv
    buf[:, 0] += c
    buf[:, 1] += c
    t = 33.6
    while t < 41.5:
        d = 0.12
        x = sweep(1900, 1200, d) * env(d, 0.001, 30)
        add_fast(buf, echo(x, ((0.15, 0.5), (0.31, 0.3), (0.5, 0.15), (0.72, 0.07))) * 0.12, t,
                 pan=rng.uniform(-0.8, 0.8))
        t += rng.uniform(0.7, 1.4)
    # water lapping near the river and at the dock
    we2 = curve([(0, 0), (27.0, 0), (27.6, 0.8), (29.6, 0.8), (30.6, 0), (45.8, 0), (46.2, 1),
                 (52.4, 1), (52.8, 0), (60, 0)])
    wl = norm(bp(rng.standard_normal(N), 180, 1400, 2)) * (0.5 + 0.5 * np.sin(TAU * 0.55 * tN) ** 2)
    buf[:, 0] += wl * 0.045 * we2
    buf[:, 1] += np.roll(wl, 3000) * 0.045 * we2
    # torch crackle when torches are on screen
    te = [(0, 0), (21.7, 0), (22.2, 1), (25.8, 1), (26.3, 0), (34.0, 0), (34.3, 1), (41.5, 1),
          (42.0, 0), (52.6, 0), (52.9, 0.8), (55.6, 0.8), (56.0, 0), (60, 0)]
    tk = np.array([k[0] for k in te])
    tv = np.array([k[1] for k in te])
    t = 0.0
    while t < DUR:
        t += rng.exponential(0.06)
        a = np.interp(t, tk, tv)
        if a <= 0.01 or t >= DUR:
            continue
        d = 0.01
        x = bp(noise(d), 1500, 9000) * env(d, 0.0003, 400)
        add_fast(buf, x * 0.05 * a * rng.uniform(0.3, 1.0), t, pan=rng.uniform(-0.5, 0.5))
    return buf


# ------------------------------------------------------------------ music
BPM = 96
BEAT = 60 / BPM
BAR = 4 * BEAT
E8 = BEAT / 2


def mf(m):
    return 440 * 2 ** ((m - 69) / 12)


CH = {'C': [48, 52, 55], 'G': [43, 47, 50], 'Am': [45, 48, 52], 'F': [41, 45, 48],
      'Em': [40, 43, 47], 'Dm': [38, 41, 45]}
BARS = ['C', 'G', 'Am', 'F', 'C',            # 0-4   gather
        'F', 'G', 'C', 'Am', 'F',            # 5-9   build (bright, 16th arps)
        'C', 'G', 'F',                       # 10-12 explore
        'Am', 'Em',                          # 13-14 cave (mysterious, half-time)
        'Am', 'F', 'G',                      # 15-17 chase (playful)
        'F', 'C', 'Dm',                      # 18-20 chill (warm)
        'Am',                                # 21    night
        'F', 'G']                            # 22-23 loop: ends on G, resolving into bar 0's C
SECTION = (['gather'] * 5 + ['build'] * 5 + ['explore'] * 3 + ['cave'] * 2 + ['chase'] * 3 +
           ['chill'] * 3 + ['night'] + ['loop'] * 2)

THEME = {0: [(0, 76, 2), (2, 79, 2), (4, 84, 3), (7, 83, 1)],
         1: [(0, 86, 2), (2, 83, 2), (4, 79, 4)],
         2: [(0, 84, 2), (2, 81, 2), (4, 76, 2), (6, 79, 2)],
         3: [(0, 77, 2), (2, 81, 2), (4, 84, 2), (6, 81, 2)],
         4: [(0, 79, 4), (4, 76, 3), (7, 74, 1)]}


def piano(f, d, vel=1.0, bright=1.0):
    t = tt(d)
    x = np.zeros(len(t))
    for k in range(1, 7):
        fk = f * k * (1 + 0.0004 * k * k)
        x += np.sin(TAU * fk * t) * (1 / k ** 1.3) * np.exp(-t * (1.2 + k * 0.9 / bright))
    a = int(0.004 * SR)
    x[:a] *= np.linspace(0, 1, a)
    r = int(0.05 * SR)
    x[-r:] *= np.linspace(1, 0, r)
    return x * vel * 0.25


def pluck(f, d, vel=1.0):
    t = tt(d)
    x = (np.sin(TAU * f * t) + 0.4 * np.sin(TAU * 2 * f * t) * np.exp(-t * 18) +
         0.2 * np.sin(TAU * 4 * f * t) * np.exp(-t * 30)) * np.exp(-t * 9)
    a = int(0.002 * SR)
    x[:a] *= np.linspace(0, 1, a)
    return x * vel * 0.22


def pad(freqs, d, vel=1.0, att=0.4):
    t = tt(d)
    x = np.zeros(len(t))
    for f in freqs:
        for det in (-0.25, 0.25):
            x += np.sin(TAU * (f + det) * t) + 0.25 * np.sin(TAU * 2 * (f + det) * t)
    e = np.minimum(t / att, 1) * np.minimum((d - t) / 0.5, 1)
    return x * np.clip(e, 0, 1) * vel * 0.03 * (1 + 0.15 * np.sin(TAU * 0.25 * t))


def bass(f, d, vel=1.0):
    t = tt(d)
    x = (np.sin(TAU * f * t) + 0.3 * np.sin(TAU * 2 * f * t)) * np.exp(-t * 2.5)
    a = int(0.005 * SR)
    x[:a] *= np.linspace(0, 1, a)
    r = int(0.03 * SR)
    x[-r:] *= np.linspace(1, 0, r)
    return x * vel * 0.3


def tick(vel=1.0):
    d = 0.04
    return bp(noise(d), 3000, 9000) * env(d, 0.0005, 120) * vel * 0.08


def music():
    buf = np.zeros((N, 2))
    mrng = np.random.default_rng(9)

    def put(x, t, g=1.0, pan=0.0):
        add_fast(buf, x, t, g, pan)

    for b, (ch, sec) in enumerate(zip(BARS, SECTION)):
        t0 = b * BAR
        root, third, fifth = CH[ch]
        tones = [root, third, fifth]
        # pads everywhere (soft bed), quieter in chase
        pv = {'cave': 1.3, 'chase': 0.6, 'night': 1.2, 'chill': 1.1}.get(sec, 0.9)
        put(pad([mf(m + 12) for m in tones], BAR + 0.6, pv), t0)
        if sec in ('gather', 'loop', 'explore'):
            put(bass(mf(root - 12), BAR * 0.5), t0, 0.9)
            put(bass(mf(fifth - 12), BAR * 0.5), t0 + BAR / 2, 0.7)
            for k, m in enumerate([root + 12, fifth + 12, third + 24, fifth + 12] * 2):
                put(piano(mf(m), 0.9, 0.38), t0 + k * E8, pan=-0.25)
        if sec in ('gather',):
            for (s, m, ln) in THEME.get(b, []):
                put(piano(mf(m), ln * E8 + 0.6, 0.85, 1.4), t0 + s * E8, pan=0.15)
        if sec == 'build':
            put(bass(mf(root - 12), BEAT * 1.5), t0, 1.0)
            put(bass(mf(root - 12), BEAT * 1.5), t0 + BEAT * 2, 0.8)
            arp = [root + 24, third + 24, fifth + 24, third + 24]
            for k in range(16):
                put(pluck(mf(arp[k % 4] + (12 if k % 8 >= 4 else 0)), 0.25, 0.7 if k % 4 else 1.0),
                    t0 + k * BEAT / 4, pan=0.3 if k % 2 else -0.3)
                put(tick(1.0 if k % 4 == 0 else 0.5), t0 + k * BEAT / 4)
            th = THEME.get(b - 5, [])
            for (s, m, ln) in th:
                put(piano(mf(m + (2 if ch == 'F' and b == 5 else 0)), ln * E8 + 0.5, 0.75, 1.5), t0 + s * E8)
        if sec == 'explore':
            mel = [(0, fifth + 24, 2), (2, third + 24, 1), (3, root + 24, 1), (4, third + 24, 2), (6, fifth + 24, 2)]
            for (s, m, ln) in mel:
                put(piano(mf(m), ln * E8 + 0.4, 0.6, 1.3), t0 + s * E8, pan=0.2)
        if sec == 'cave':
            put(bass(mf(root - 24), BAR, 0.9), t0)
            for (s, m) in ((0, fifth + 24), (3, root + 36), (5, third + 24), (6, root + 24)):
                x = bell(mf(m), 2.0, 1.6, 0.25)
                put(echo(x, ((0.47, 0.45), (0.94, 0.25), (1.41, 0.12))), t0 + s * BEAT * 0.66, pan=mrng.uniform(-0.5, 0.5))
        if sec == 'chase':
            for k in range(8):
                m = root - 12 if k % 2 == 0 else root
                put(pluck(mf(m), 0.18, 1.1), t0 + k * E8)
                put(tick(1.2 if k % 2 == 0 else 0.6), t0 + k * E8)
            mel = [root + 24, third + 24, fifth + 24, third + 24, root + 36, fifth + 24, third + 24, fifth + 24]
            for k, m in enumerate(mel):
                if k in (3, 7) and b == 17:
                    continue
                put(pluck(mf(m), 0.2, 0.75), t0 + k * E8 + (0.04 if k % 2 else 0), pan=0.25)
        if sec == 'chill':
            put(bass(mf(root - 12), BAR, 0.6), t0)
            for k, m in enumerate([root + 12, fifth + 12, third + 24, fifth + 24]):
                put(piano(mf(m), 1.6, 0.42, 0.9), t0 + k * BEAT, pan=-0.2 + 0.13 * k)
            if b == 18:
                for (s, m, ln) in [(0, 81, 3), (4, 79, 4)]:
                    put(piano(mf(m), ln * E8 + 0.8, 0.5, 0.9), t0 + s * E8)
        if sec == 'night':
            put(bass(mf(root - 12), BAR, 0.5), t0)
            for (s, m) in ((0, 76), (3, 79), (6, 84), (10, 83)):
                put(bell(mf(m), 1.6, 2.4, 0.22), t0 + s * E8 * 0.5 + s * 0.05, pan=0.3)
        if sec == 'loop':
            ph = {22: [(0, 81, 2), (2, 84, 2), (4, 89, 2), (6, 88, 2)],
                  23: [(0, 86, 2), (2, 83, 2), (4, 79, 2), (6, 74, 2)]}[b]
            for (s, m, ln) in ph:
                put(piano(mf(m), ln * E8 + 0.6, 0.75, 1.4), t0 + s * E8, pan=0.15)
    # stereo reverb by circular FFT convolution (tails wrap into the start: seamless loop)
    ir_len = int(1.8 * SR)
    t_ir = np.arange(ir_len) / SR
    out = buf.copy()
    for c in range(2):
        ir = np.zeros(N)
        ir[:ir_len] = rng.standard_normal(ir_len) * np.exp(-t_ir * 3.2)
        ir[:ir_len] = bp(ir[:ir_len], 200, 7000)
        ir /= np.sqrt(np.sum(ir ** 2))
        wet = np.fft.irfft(np.fft.rfft(buf[:, c]) * np.fft.rfft(ir), N)
        out[:, c] = buf[:, c] + wet * 0.55
    # comedic dropout as the slime appears, softer in the cave
    g = curve([(0, 1), (38.2, 1), (38.32, 0.05), (38.85, 0.05), (39.0, 1), (60, 1)])
    out *= g[:, None]
    return out


# ------------------------------------------------------------------ mix
def build_audio(sounds, path):
    sfx = np.zeros((N, 2))
    for (t, name, kw) in sounds:
        if t >= DUR + 1:
            continue
        kw = dict(kw)
        if name in ('step', 'land'):
            x = SFX[name](kw.get('mat', 'grass'), kw.get('v', 0.7))
        elif name == 'pawstep':
            x = s_pawstep(v=kw.get('v', 0.6))
        elif name in ('hit', 'break', 'place'):
            args = [kw.get('mat', 'wood')]
            if name == 'place':
                args.append(kw.get('v', 0.8))
            x = SFX[name](*args)
        elif name == 'pickup':
            x = s_pickup(kw.get('n', 0))
        elif name in ('yip', 'blip', 'chime'):
            x = SFX[name](kw.get('p', 1.0))
        elif name in ('chirp', 'boing', 'pop'):
            x = SFX[name](kw.get('p', 1.0), kw.get('v', 1.0))
        elif name == 'slimeland':
            x = s_slimeland(kw.get('p', 1.0))
        elif name in ('whoosh', 'thud', 'jump', 'pethop', 'finish', 'chime_small', 'bonk', 'splash', 'leaf'):
            x = SFX[name](kw.get('v', 1.0))
        else:
            x = SFX[name]()
        gain = {'step': 0.8, 'pawstep': 0.7, 'whoosh': 0.8}.get(name, 1.0)
        add_fast(sfx, x, t, gain, pan=rng.uniform(-0.15, 0.15))
    amb = ambience()
    mus = music()
    mix = sfx * 1.0 + amb * 0.9 + mus * 0.55
    # gentle ducking of music/ambience under strong hits
    e = np.abs(sfx).max(axis=1)
    k = int(0.08 * SR)
    sm = np.convolve(e, np.ones(k) / k, 'same')
    duck = 1 - 0.35 * np.clip(sm / 0.25, 0, 1)
    mix = sfx + (amb * 0.9 + mus * 0.55) * duck[:, None]
    mix = mix - mix.mean(axis=0)
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.89          # normalize to about -1 dBFS, no clipping
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return peak


if __name__ == '__main__':
    import sys
    sys.path.insert(0, '.')
    from timeline import Story
    st = Story().build()
    p = build_audio(st.sounds, sys.argv[1] if len(sys.argv) > 1 else 'mix.wav')
    print('raw peak', p)
