"""Procedural sound effects (numpy). Writes sfx_*.wav at 44.1k mono."""
import numpy as np, wave, sys
SR = 44100
rng = np.random.default_rng(7)

def save(name, x):
    x = x / (np.max(np.abs(x)) + 1e-9) * 0.9
    d = (x * 32767).astype(np.int16)
    with wave.open(name, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())

def lowpass(x, a):  # one-pole
    y = np.zeros_like(x); acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc); y[i] = acc
    return y

def env(n, att, rel):
    e = np.ones(n); a = int(att*SR); r = int(rel*SR)
    if a: e[:a] = np.linspace(0, 1, a)
    if r: e[-r:] *= np.linspace(1, 0, r)
    return e

t = lambda d: np.arange(int(d*SR)) / SR

# rocket rumble: 6 s, brown-ish noise + low sine, swelling
d = 6.0; n = int(d*SR)
noise = rng.standard_normal(n)
r = lowpass(noise, 0.02) * 6 + lowpass(noise, 0.15) * 0.6
r += 0.4*np.sin(2*np.pi*42*t(d)) * (1+0.3*np.sin(2*np.pi*7*t(d)))
r *= env(n, 0.8, 2.0)
save('sfx_rumble.wav', r)

# whoosh: 1.2 s band-swept noise
d = 1.2; n = int(d*SR); tt = t(d)
noise = rng.standard_normal(n)
a = 0.03 + 0.25*np.sin(np.pi*tt/d)**2
y = np.zeros(n); acc = 0.0
for i in range(n):
    acc += a[i]*(noise[i]-acc); y[i] = acc
y = y - lowpass(y, 0.01)
y *= np.sin(np.pi*tt/d)**2
save('sfx_whoosh.wav', y)

# jingle: 2.5 s cluster of metallic pings
d = 2.5; n = int(d*SR); y = np.zeros(n)
for k in range(60):
    st = rng.uniform(0, d-0.35); i = int(st*SR); L = int(0.35*SR); tt = np.arange(L)/SR
    f = rng.uniform(2500, 6500)
    p = (np.sin(2*np.pi*f*tt) + 0.5*np.sin(2*np.pi*f*2.76*tt) + 0.3*np.sin(2*np.pi*f*5.4*tt)) * np.exp(-tt*18)
    y[i:i+L] += p * rng.uniform(0.3, 1)
save('sfx_jingle.wav', y)

# chomp: short low thud + click
d = 0.18; tt = t(d)
y = np.sin(2*np.pi*(180 - 500*tt)*tt) * np.exp(-tt*30) + 0.4*rng.standard_normal(len(tt))*np.exp(-tt*80)
save('sfx_chomp.wav', y)

# twinkle: soft chime arpeggio 2 s
d = 2.0; n = int(d*SR); y = np.zeros(n)
for j, f in enumerate([1046, 1318, 1568, 2093, 1568, 2637]):
    i = int(j*0.22*SR); L = n - i; tt = np.arange(L)/SR
    y[i:] += np.sin(2*np.pi*f*tt) * np.exp(-tt*3.5) * 0.5
save('sfx_twinkle.wav', y)

# pencil scribble: 1.5 s filtered noise bursts
d = 1.5; n = int(d*SR); tt = t(d)
y = rng.standard_normal(n); y = y - lowpass(y, 0.3)
y *= (0.5+0.5*np.sin(2*np.pi*6*tt))**2 * env(n, 0.05, 0.2)
save('sfx_scribble.wav', y)

# click (seatbelt/helmet)
d = 0.08; tt = t(d)
y = np.sin(2*np.pi*2200*tt)*np.exp(-tt*120) + 0.5*rng.standard_normal(len(tt))*np.exp(-tt*200)
save('sfx_click.wav', y)

# thud (landing)
d = 0.8; tt = t(d)
y = np.sin(2*np.pi*(70-30*tt)*tt)*np.exp(-tt*6) + lowpass(rng.standard_normal(len(tt)),0.05)*3*np.exp(-tt*8)
save('sfx_thud.wav', y)
print('ok')
