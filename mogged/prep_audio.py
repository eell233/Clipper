"""Prepare voice/SFX clips: trim silence, tempo/pitch, measure, export envelopes.
Reads audio/*.mp3 (cached ElevenLabs output), writes build/*.wav + build/clips.json"""
import subprocess, json, os, numpy as np
ROOT = os.path.dirname(os.path.abspath(__file__))
A, B = os.path.join(ROOT, 'audio'), os.path.join(ROOT, 'build')
SR = 48000

def decode(path, filt=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', path]
    if filt: cmd += ['-af', filt]
    cmd += ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()

def trim(x, thr_db=-38, pad=0.02):
    env = np.sqrt(np.convolve(x**2, np.ones(480)/480, 'same'))
    idx = np.where(env > 10**(thr_db/20))[0]
    if len(idx) == 0: return x, 0.0
    a = max(0, idx[0] - int(pad*SR)); b = min(len(x), idx[-1] + int(pad*SR))
    return x[a:b], a/SR

def fades(x, ms=6):
    n = int(SR*ms/1000); w = np.linspace(0, 1, n)
    x[:n] *= w; x[-n:] *= w[::-1]; return x

def write(name, x):
    p = os.path.join(B, name + '.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', p],
                   input=x.astype(np.float32).tobytes(), check=True)

# voice: (file, speaker, tempo filter, effective tempo factor)
MILO2 = 'asetrate=%d,aresample=%d,atempo=1.1,aecho=0.8:0.5:40:0.12' % (int(SR*0.88), SR)
VOICES = {
 'milo_vo_01_hook':      ('milo', 'atempo=1.15', 1.15),
 'milo_vo_02_party':     ('milo', 'atempo=1.18', 1.18),
 'milo_03_huss':         ('milo', 'aecho=0.8:0.7:180|360:0.35|0.2', 1.0),
 'milo_vo_04_neighbor':  ('milo', 'atempo=1.18', 1.18),
 'jaz_05_whosthat':      ('jaz',  'atempo=1.12', 1.12),
 'milo2_06_sup':         ('milo2', MILO2, 1.1*0.88),
 'milo_vo_07_montage':   ('milo', 'atempo=1.18', 1.18),
 'milo2_08_yougood':     ('milo2', MILO2, 1.1*0.88),
 'milo_vo_09_nonchalant':('milo', 'atempo=1.18', 1.18),
 'milo_10_whoareyou':    ('milo', 'atempo=1.08', 1.08),
 'milo2_11_imyou':       ('milo2', MILO2, 1.1*0.88),
 'milo2_12_onetime':     ('milo2', MILO2, 1.1*0.88),
 'milo2_13_breno':       ('milo2', MILO2, 1.1*0.88),
 'milo_vo_14_stayedin':  ('milo', 'atempo=1.15', 1.15),
 'milo_15_huss_quiet':   ('milo', 'atempo=1.05', 1.05),
}
SFX = [f[:-4] for f in sorted(os.listdir(A)) if f.startswith('sfx_')]

out = {}
for name, (spk, filt, k) in VOICES.items():
    raw = decode(os.path.join(A, name + '.mp3'))
    _, lead_raw = trim(raw)                  # lead silence in raw seconds (for word-time mapping)
    x = decode(os.path.join(A, name + '.mp3'), filt)
    x, lead = trim(x)
    x = x / (np.abs(x).max() + 1e-9) * 0.89
    x = fades(x)
    write(name, x)
    hop = SR // 30
    env = np.array([np.sqrt(np.mean(x[i:i+hop]**2)) for i in range(0, len(x), hop)])
    env = env / (env.max() + 1e-9)
    out[name] = dict(speaker=spk, dur=len(x)/SR, lead_raw=lead_raw, tempo=k, env=env.round(3).tolist())
    print(f'{name:24s} {len(x)/SR:6.3f}s lead_raw={lead_raw:.3f}')
for name in SFX:
    x = decode(os.path.join(A, name + '.mp3'))
    if name != 'sfx_party_wall':
        x, _ = trim(x, -45, 0.005)
    x = x / (np.abs(x).max() + 1e-9) * 0.89
    x = fades(x, 4)
    write(name, x)
    out[name] = dict(speaker='sfx', dur=len(x)/SR)
    print(f'{name:28s} {len(x)/SR:6.3f}s')
json.dump(out, open(os.path.join(B, 'clips.json'), 'w'))
