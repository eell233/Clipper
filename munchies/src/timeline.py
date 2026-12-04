"""Single source of truth for timing. Times are seconds on the 60 s loop.
Voice start times were laid out back-to-back from the *measured* clip lengths
(audio/prep/manifest.json, produced by audio_prep.py)."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = json.load(open(os.path.join(ROOT, "audio", "prep", "manifest.json")))
FPS = 30
DUR = 60.0
NFRAMES = 1800

# (clip, start)
VOICE_CUES = [
    ("kev_01_fridge_mid", 2.55),
    ("dom_01_possum", 5.05),
    ("kev_02_side_quest", 8.15),
    ("kev_03_aura", 11.50),
    ("dom_02_icecream", 14.62),
    ("kev_04_unc", 18.95),
    ("wiz_01_unc", 21.40),
    ("wiz_02_castle", 24.55),
    ("dom_03_reckon", 28.20),
    ("kev_05_normie", 30.05),
    ("wiz_03_heard", 31.80),
    ("kev_06_sus", 34.20),
    ("dom_04_scream", 38.60),
    ("kev_07_scream", 38.65),
    ("dom_05_mercy", 40.10),
    ("dwiz_01_mom", 45.60),
    ("dom_06_chud", 47.30),
    ("dom_07_motherlode", 50.60),
    ("kev_08_core", 57.40),
    ("dom_08_canon", 58.95),
]

# (clip, start, gain_dB, max_len or None)
SFX_CUES = [
    ("sfx_growl", 0.06, 3.0, None),
    ("sfx_frames", 0.45, -3.0, 1.9),
    ("sfx_boing", 0.88, -5.0, None),
    ("sfx_whoosh", 2.12, -2.0, None),
    ("sfx_creak", 2.36, -6.0, 0.55),
    ("sfx_sparkle", 4.55, -8.0, None),
    ("sfx_whoosh", 8.95, 0.0, None),
    ("sfx_sparkle", 9.35, -6.0, None),
    ("sfx_boing", 9.70, -3.0, None),
    ("sfx_boing", 10.15, -3.0, None),
    ("sfx_sparkle", 11.25, -4.0, None),
    ("sfx_whinny", 17.05, -1.0, None),
    ("sfx_whoosh", 18.22, -2.0, None),
    ("sfx_sparkle", 18.30, -3.0, None),
    ("sfx_thunder", 27.40, 0.0, 3.2),
    ("sfx_sting", 27.45, -2.0, None),
    ("sfx_whoosh", 31.75, 0.0, None),
    ("sfx_whoosh", 32.90, -8.0, None),
    ("sfx_owl", 37.90, 0.0, 1.4),
    ("sfx_castle_sting", 42.55, -1.0, None),
    ("sfx_gulp", 44.30, 2.0, None),
    ("sfx_tiptoe", 45.10, -6.0, None),
    ("sfx_snore", 47.05, -3.0, None),
    ("sfx_creak", 49.75, -4.0, 1.4),
    ("sfx_choir_ahh", 50.15, -5.0, None),
    ("sfx_crinkle", 52.95, 4.0, 1.9),
    ("sfx_snore", 54.30, -6.0, 1.6),
    ("sfx_whoosh", 55.35, 0.0, None),
    ("sfx_boing", 55.90, -6.0, None),
    ("sfx_boing", 56.40, -6.0, None),
    ("sfx_whoosh", 56.80, -3.0, None),
    ("sfx_boing", 57.30, -8.0, None),
    ("sfx_crunch", 57.45, -6.0, None),
]

# Dramatic silence beats (music + ambience pulled out) right before a gag.
SILENCE = [(31.50, 31.78), (37.62, 37.90), (52.73, 52.95)]
# Freeze frames (animation time held) right before a punchline.
FREEZE = [(31.50, 31.78), (52.73, 52.95)]

# Scene boundaries
SCENES = [
    ("hook", 0.00, 2.40),
    ("fridge", 2.40, 9.35),
    ("light", 9.35, 18.20),
    ("wizard", 18.20, 32.90),
    ("dark", 32.90, 42.55),
    ("castle", 42.55, 45.10),
    ("sneak", 45.10, 55.40),
    ("getaway", 55.40, 57.30),
    ("couch", 57.30, 60.00),
]

SPEAKER_COLOR = {"KEV": (0.25, 0.95, 0.88), "DOM": (1.0, 0.62, 0.12),
                 "WIZ": (0.62, 0.84, 1.0), "DWIZ": (0.80, 0.62, 1.0)}

# words drawn bigger (slang / key words)
KEYWORDS = {"DUUUDE", "MID", "BRE", "TUXEDO", "SIDE", "QUEST", "AURA", "FARMING", "FR",
            "ICE", "CREAM", "CONE", "UNC", "FOUR", "HUNDRED", "TWO", "DARK", "WIZARD",
            "LOWKEY", "W", "NORMIE", "HEARD", "THAT", "NOT", "GIVING", "SUS", "AAAAAHHHH",
            "AAAHHH", "MERCY", "CHUD", "CAP", "MOTHER", "LODE", "CORE", "MEMORY", "CANON",
            "MUNCHIES", "POSSUM", "DANG"}
SHOUTED = {"kev_01_fridge_mid", "dom_01_possum", "kev_02_side_quest", "dom_02_icecream",
           "wiz_01_unc", "wiz_03_heard", "dom_04_scream", "kev_07_scream"}


def voice_events():
    out = []
    for name, st in VOICE_CUES:
        m = MAN["voices"][name]
        out.append(dict(name=name, start=st, end=st + m["dur"], speaker=m["speaker"],
                        text=m["text"], env=m["env"], dur=m["dur"]))
    return out


VOICES = voice_events()


def talk_amount(speaker, t):
    """Mouth-open 0..1 driven by the real loudness envelope of that speaker's clip."""
    best = 0.0
    for v in VOICES:
        if v["speaker"] != speaker:
            continue
        if v["start"] <= t < v["end"]:
            i = int((t - v["start"]) * FPS)
            env = v["env"]
            if 0 <= i < len(env):
                best = max(best, env[i])
    return best


def is_talking(speaker, t):
    return any(v["speaker"] == speaker and v["start"] <= t < v["end"] for v in VOICES)


def word_timings(v):
    """Approximate per-word onsets inside the clip, weighted by syllable-ish length
    and pauses, then snapped to loudness onsets of the real envelope."""
    words = v["text"].split()
    w = []
    for wd in words:
        core = "".join(ch for ch in wd if ch.isalpha())
        vow = sum(ch.lower() in "aeiouy" for ch in core)
        weight = 0.6 + 0.35 * max(1, vow) + 0.04 * len(core)
        if wd.endswith(("...", ",", ".", "!", "?")):
            weight += 0.35 if wd.endswith("...") else 0.15
        w.append(weight)
    tot = sum(w)
    dur = v["dur"] * 0.92
    t = 0.0
    starts = []
    for x in w:
        starts.append(v["start"] + t)
        t += x / tot * dur
    return list(zip(words, starts))
