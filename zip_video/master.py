"""Master the loop mix to ~-14 LUFS / <= -1 dBTP with a circular (loop-safe) look-ahead limiter,
then a two-pass ffmpeg loudnorm (linear) for the final trim."""
import json, os, re, subprocess
import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from audio_build import read_audio, write_wav, A, SR

TARGET = -14.0


def measure(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af',
                        f'loudnorm=I={TARGET}:TP=-1.0:LRA=11:print_format=json', '-f', 'null', '-'],
                       capture_output=True, text=True)
    js = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    return js


def limit(x, ceil_db=-2.0, look=0.004, release=0.08):
    ceil = 10 ** (ceil_db / 20)
    n = len(x)
    pad = int(SR * 0.3)
    xp = np.concatenate([x[-pad:], x, x[:pad]])          # circular padding -> loop-safe
    up = resample_poly(xp, 4, 1)
    need = np.minimum(1.0, ceil / (np.abs(up) + 1e-12))[:len(xp) * 4].reshape(-1, 4).min(axis=1)
    la = int(SR * look)
    g = minimum_filter1d(need, size=2 * la + 1)
    g = uniform_filter1d(g, size=la)                      # smooth attack
    # release smoothing: one-pole on the gain going up
    rel = np.exp(-1 / (SR * release))
    out = g.copy()
    for i in range(1, len(out)):
        if out[i] > out[i - 1]:
            out[i] = out[i - 1] * rel + out[i] * (1 - rel)
    g = np.minimum(out, g)
    return (xp * g)[pad:pad + n]


def main():
    x = read_audio(os.path.join(A, 'mix_raw.wav'))
    tmp = os.path.join(A, 'mix_tmp.wav')
    for it in range(3):
        write_wav(tmp, x)
        m = measure(tmp)
        I = float(m['input_i'])
        gain = TARGET + 0.3 - I
        print(f'iter {it}: I={I:.2f} TP={m["input_tp"]} -> gain {gain:+.2f} dB')
        x = limit(x * 10 ** (gain / 20))
    write_wav(tmp, x)
    m = measure(tmp)
    print('pre-final', m['input_i'], m['input_tp'])
    out = os.path.join(A, 'mix_master.wav')
    af = (f"loudnorm=I={TARGET}:TP=-1.0:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
          f"linear=true:print_format=json")
    r = subprocess.run(['ffmpeg', '-hide_banner', '-y', '-i', tmp, '-af', af, '-ar', str(SR), '-c:a', 'pcm_f32le', out],
                       capture_output=True, text=True)
    js = json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
    print('pass2 normalization_type:', js['normalization_type'], 'output_i', js['output_i'], 'output_tp', js['output_tp'])
    y = read_audio(out)
    print('samples', len(y), 'peak dBFS', 20 * np.log10(np.max(np.abs(y))),
          'seam jump', abs(y[-1] - y[0]), 'typical step', np.median(np.abs(np.diff(y))))


if __name__ == '__main__':
    main()
