"""Prepare cached ElevenLabs clips: trim silence, speed up voices, normalise SFX,
measure real lengths and per-frame loudness envelopes (for mouth flaps).

Outputs audio/prep/*.wav (48 kHz mono) and audio/prep/manifest.json.
Never calls any API: it only reads the cached mp3s in audio/.
"""
import json, os, subprocess, sys
import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "audio")
OUT = os.path.join(AUD, "prep")
os.makedirs(OUT, exist_ok=True)
SR = 48000
FPS = 30

# name -> (speaker, tempo, caption text)
VOICES = {
    "kev_01_fridge_mid": ("KEV", 1.28, "DUUUDE. This fridge is MID, bre."),
    "dom_01_possum":     ("DOM", 1.15, "Y'all, I'm so hungry I'd eat a possum in a TUXEDO!"),
    "kev_02_side_quest": ("KEV", 1.20, "SIDE QUEST!"),
    "kev_03_aura":       ("KEV", 1.30, "Bro, that unicorn is AURA FARMING fr."),
    "dom_02_icecream":   ("DOM", 1.15, "That horse got a dang ICE CREAM CONE on its head!"),
    "kev_04_unc":        ("KEV", 1.30, "Yo UNC, where can we get munchies, bro?"),
    "wiz_01_unc":        ("WIZ", 1.22, "UNC?! I am FOUR HUNDRED AND TWO!"),
    "wiz_02_castle":     ("WIZ", 1.28, "The only munchies lie in the castle... of the DARK WIZARD."),
    "dom_03_reckon":     ("DOM", 1.15, "I reckon that's lowkey a W."),
    "kev_05_normie":     ("KEV", 1.25, "High tier normie, bre."),
    "wiz_03_heard":      ("WIZ", 1.12, "I HEARD THAT!"),
    "kev_06_sus":        ("KEV", 1.30, "Dude... this forest is NOT giving. Lowkey SUS."),
    "dom_04_scream":     ("DOM", 1.00, "AAAAAHHHH!"),
    "kev_07_scream":     ("KEV", 1.00, "AAAHHH!"),
    "dom_05_mercy":      ("DOM", 1.18, "Lord have mercy... that weren't me."),
    "dwiz_01_mom":       ("DWIZ", 1.15, "...five more minutes, mom..."),
    "dom_06_chud":       ("DOM", 1.18, "Look at this CHUD, sleepin' on the job."),
    "dom_07_motherlode": ("DOM", 1.18, "No cap, that's the mother lode, y'all."),
    "kev_08_core":       ("KEV", 1.15, "Core memory, bre."),
    "dom_08_canon":      ("DOM", 1.05, "Canon."),
}
SFX = ["sfx_growl", "sfx_boing", "sfx_whoosh", "sfx_sparkle", "sfx_whinny", "sfx_thunder",
       "sfx_sting", "sfx_owl", "sfx_gulp", "sfx_tiptoe", "sfx_snore", "sfx_choir_ahh",
       "sfx_crinkle", "sfx_crunch", "sfx_creak", "sfx_castle_sting", "sfx_frames"]


def decode(path, tempo=1.0):
    af = []
    if tempo != 1.0:
        af.append(f"atempo={tempo:.3f}")
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR)]
    if af:
        cmd += ["-af", ",".join(af)]
    cmd += ["-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def trim(x, thresh_db=-42, pad=0.02):
    """Trim leading/trailing silence using a 10 ms RMS window."""
    win = int(0.01 * SR)
    n = len(x) // win
    rms = np.sqrt(np.mean(x[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-12)
    peak = db.max()
    on = np.where(db > max(thresh_db, peak - 40))[0]
    if len(on) == 0:
        return x
    a = max(0, on[0] * win - int(pad * SR))
    b = min(len(x), (on[-1] + 1) * win + int(pad * SR))
    y = x[a:b].copy()
    f = int(0.006 * SR)  # 6 ms fades on clip edges -> no clicks
    ramp = np.linspace(0, 1, f, dtype=np.float32)
    y[:f] *= ramp
    y[-f:] *= ramp[::-1]
    return y


def envelope(x):
    """Per video-frame loudness 0..1 (for mouth flaps)."""
    hop = SR // FPS
    n = int(np.ceil(len(x) / hop))
    pad = np.zeros(n * hop, dtype=np.float32)
    pad[: len(x)] = x
    rms = np.sqrt(np.mean(pad.reshape(n, hop) ** 2, axis=1))
    db = 20 * np.log10(rms + 1e-9)
    e = np.clip((db + 45) / 35, 0, 1)
    return [round(float(v), 3) for v in e]


def main():
    man = {"voices": {}, "sfx": {}}
    for name, (spk, tempo, text) in VOICES.items():
        x = decode(os.path.join(AUD, name + ".mp3"), tempo)
        x = trim(x)
        x = x / (np.abs(x).max() + 1e-9) * 0.89  # peak -1 dBFS
        sf.write(os.path.join(OUT, name + ".wav"), x, SR, subtype="FLOAT")
        man["voices"][name] = {"speaker": spk, "text": text, "tempo": tempo,
                               "dur": round(len(x) / SR, 4), "env": envelope(x)}
        print(f"{name:20s} {len(x)/SR:6.3f}s")
    for name in SFX:
        x = decode(os.path.join(AUD, name + ".mp3"))
        x = trim(x, thresh_db=-50)
        x = x / (np.abs(x).max() + 1e-9) * 0.89
        sf.write(os.path.join(OUT, name + ".wav"), x, SR, subtype="FLOAT")
        man["sfx"][name] = {"dur": round(len(x) / SR, 4), "env": envelope(x)}
        print(f"{name:20s} {len(x)/SR:6.3f}s")
    with open(os.path.join(OUT, "manifest.json"), "w") as f:
        json.dump(man, f)
    tot = sum(v["dur"] for v in man["voices"].values())
    print("total dialogue", round(tot, 2))


if __name__ == "__main__":
    main()
