"""Build the 60.000 s loopable soundtrack from cached clips (no API calls).

music: two ElevenLabs tracks (both measured at 120.00 BPM, bar = 2 s) cut on bar lines:
  0-32 s   bright  (src 0-32)
  32-34 s  bright  (src 16-18, repeated bar)
  34-56 s  spooky  (src 0-22)  -- dark forest + castle
  56-60 s  bright  (src 0-4), low-passed + softer = cozy ending; it lands on the same
           downbeat material that starts the loop again at 0 s.
voices/SFX placed from timeline.py, music ducked by a sidechain from the dialogue,
then two-pass ffmpeg loudnorm to -14 LUFS / -1 dBTP.
"""
import json, os, subprocess, sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, resample_poly

sys.path.insert(0, os.path.dirname(__file__))
import timeline as TL

SR = 48000
N = int(TL.DUR * SR)
ROOT = TL.ROOT
PREP = os.path.join(ROOT, "audio", "prep")
BUILD = os.path.join(ROOT, "build")
os.makedirs(BUILD, exist_ok=True)


def load_mp3(p, ch=2):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", str(ch), "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy()


def db(x):
    return 10 ** (x / 20)


def place(buf, clip, start, gain=1.0, max_len=None, fade=0.008):
    clip = clip.copy()
    if max_len:
        clip = clip[: int(max_len * SR)]
        f = min(len(clip), int(0.12 * SR))
        clip[-f:] *= np.linspace(1, 0, f)[:, None] if clip.ndim == 2 else np.linspace(1, 0, f)
    f = int(fade * SR)
    r = np.linspace(0, 1, f)
    if clip.ndim == 2:
        clip[:f] *= r[:, None]; clip[-f:] *= r[::-1, None]
    else:
        clip[:f] *= r; clip[-f:] *= r[::-1]
    a = int(round(start * SR))
    b = min(N, a + len(clip))
    if clip.ndim == 1:
        clip = np.stack([clip, clip], 1)
    buf[a:b] += clip[: b - a] * gain


def seg(src, s0, s1):
    return src[int(s0 * SR): int(s1 * SR)]


def build_music():
    br = load_mp3(os.path.join(ROOT, "audio", "music_bright.mp3"))
    sp = load_mp3(os.path.join(ROOT, "audio", "music_spooky.mp3"))
    # spooky track came out quieter; match its RMS to the bright one
    sp = sp * (np.sqrt(np.mean(br ** 2)) / np.sqrt(np.mean(sp ** 2))) * 0.9
    sos = butter(2, 900, "low", fs=SR, output="sos")
    br_lp = (sosfilt(sos, br, axis=0) * 0.75).astype(np.float32)
    # (out_start, source, src_start, src_end, crossfade_in)
    parts = [(0, br, 0, 32, 0.0), (32, br, 16, 18, 0.03), (34, sp, 0, 22, 0.6), (56, br_lp, 0, 4, 0.25)]
    out = np.zeros((N + SR, 2), np.float32)
    for i, (t0, src, s0, s1, xin) in enumerate(parts):
        xout = parts[i + 1][4] if i + 1 < len(parts) else 0.0
        p = src[int(s0 * SR): int((s1 + xout) * SR)].copy()
        if len(p) < int((s1 + xout - s0) * SR):  # source ran out: pad
            p = np.pad(p, ((0, int((s1 + xout - s0) * SR) - len(p)), (0, 0)))
        if xin > 0:
            n = int(xin * SR); r = np.linspace(0, 1, n)[:, None]
            p[:n] *= np.sqrt(r)
        if xout > 0:
            n = int(xout * SR); r = np.linspace(1, 0, n)[:, None]
            p[-n:] *= np.sqrt(r)
        a = int(t0 * SR)
        out[a: a + len(p)] += p
    out = out[:N]
    # loop point: 12 ms fades so first and last samples are both 0
    f = int(0.012 * SR)
    out[:f] *= np.linspace(0, 1, f)[:, None]
    out[-f:] *= np.linspace(1, 0, f)[:, None]
    return out


def envelope_follow(x, att=0.02, rel=0.30):
    a = np.exp(-1 / (att * SR)); r = np.exp(-1 / (rel * SR))
    env = np.zeros_like(x)
    e = 0.0
    # vectorised enough: work on 1 ms blocks
    blk = SR // 1000
    n = len(x) // blk
    xb = np.abs(x[: n * blk]).reshape(n, blk).max(1)
    a = np.exp(-1 / (att * 1000)); r = np.exp(-1 / (rel * 1000))
    eb = np.zeros(n)
    for i in range(n):
        v = xb[i]
        e = a * e + (1 - a) * v if v > e else r * e + (1 - r) * v
        eb[i] = e
    return np.repeat(eb, blk)[: len(x)].tolist() + [eb[-1]] * (len(x) - n * blk)


def limiter(x, ceil_db=-1.6, look=0.0015, rel=0.08):
    """Lookahead peak limiter on 4x-oversampled peaks."""
    ceil = db(ceil_db)
    up = resample_poly(x, 4, 1, axis=0)
    pk = np.abs(up).max(1).reshape(-1, 4).max(1)[: len(x)]
    need = np.minimum(1.0, ceil / np.maximum(pk, 1e-9))
    la = int(look * SR)
    # lookahead: min over the next la samples
    from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(need, size=2 * la + 1, origin=0)
    # smooth release
    out = np.empty_like(g)
    c = 1.0
    rc = np.exp(-1 / (rel * SR))
    for i in range(len(g)):
        c = g[i] if g[i] < c else rc * c + (1 - rc) * g[i]
        out[i] = c
    return x * out[:, None]


def main():
    man = TL.MAN
    vox = np.zeros((N, 2), np.float32)
    sfx = np.zeros((N, 2), np.float32)
    for v in TL.VOICES:
        clip, _ = sf.read(os.path.join(PREP, v["name"] + ".wav"), dtype="float32")
        g = 1.0
        if v["name"] in ("dom_04_scream", "kev_07_scream"):
            g = 0.8
        place(vox, clip, v["start"], g)
    for name, st, gdb, ml in TL.SFX_CUES:
        clip, _ = sf.read(os.path.join(PREP, name + ".wav"), dtype="float32")
        place(sfx, clip, st, db(gdb) * 0.8, ml)

    music = build_music()
    # sidechain duck from dialogue (-11 dB at full speech)
    sc = np.abs(vox).max(1)
    env = np.array(envelope_follow(sc, 0.015, 0.35))[:N]
    duck_db = -11.0 * np.clip(env / 0.25, 0, 1)
    gain = db(duck_db)
    # silence beats
    t = np.arange(N) / SR
    for a, b in TL.SILENCE:
        m = np.clip(np.minimum((t - a) / 0.04, (b - t) / 0.03), 0, 1)
        gain *= 1 - m
    # castle reveal: let the dark sting breathe
    music = music * gain[:, None] * db(-7.5)
    mix = vox * db(0.0) + sfx * db(-2.0) + music
    sf.write(os.path.join(BUILD, "mix_raw.wav"), mix, SR, subtype="FLOAT")

    # pre-gain toward -14 LUFS, then limit, then ffmpeg two-pass loudnorm (linear)
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    for _ in range(3):
        L = meter.integrated_loudness(mix)
        mix = mix * db(-14.0 - L)
        mix = limiter(mix, -1.6)
    L = meter.integrated_loudness(mix)
    print("pre-master LUFS", round(L, 2), "peak", round(20 * np.log10(np.abs(mix).max()), 2))
    f = int(0.004 * SR)
    mix[:f] *= np.linspace(0, 1, f)[:, None]; mix[-f:] *= np.linspace(1, 0, f)[:, None]
    pre = os.path.join(BUILD, "mix_pre.wav")
    sf.write(pre, mix, SR, subtype="FLOAT")

    p1 = subprocess.run(["ffmpeg", "-hide_banner", "-i", pre, "-af",
                         "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    js = json.loads(p1[p1.rindex("{"): p1.rindex("}") + 1])
    print("pass1", js)
    af = ("loudnorm=I=-14:TP=-1:LRA=11:linear=true:"
          f"measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:"
          f"measured_thresh={js['input_thresh']}:offset={js['target_offset']}:print_format=json")
    out = os.path.join(BUILD, "mix_master.wav")
    p2 = subprocess.run(["ffmpeg", "-hide_banner", "-y", "-i", pre, "-af", af, "-ar", str(SR),
                         "-c:a", "pcm_f32le", out], capture_output=True, text=True).stderr
    js2 = json.loads(p2[p2.rindex("{"): p2.rindex("}") + 1])
    print("pass2", js2)
    y, _ = sf.read(out, dtype="float32")
    y = y[:N]
    if len(y) < N:
        y = np.pad(y, ((0, N - len(y)), (0, 0)))
    sf.write(out, y, SR, subtype="FLOAT")
    print("first/last sample", y[0], y[-1], "len", len(y) / SR)


if __name__ == "__main__":
    main()
