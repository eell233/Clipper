"""Shared timeline for audio + video. All times in seconds; loop length T = 60."""
T = 60.0
FPS = 30
NFRAMES = 1800
SR = 48000

# Dialogue clip start times (clip lengths are measured from audio/vo/*.wav)
VO_START = {
    'c_dont':     1.15,
    'c_sign':     5.75,
    'z_looking':  8.55,
    'z_seefine': 15.30,
    'c_this':    27.20,
    'z_unpress': 33.00,
    'c_youdont': 35.00,
    'z_itsfine': 50.60,
    'c_sighdont': 53.10,
}
VO_SPEAKER = {k: ('zip' if k.startswith('z_') else 'comp') for k in VO_START}
VO_TEMPO = {'c_sighdont': 1.08, 'z_itsfine': 1.10}  # default 1.15

# ElevenLabs word timestamps (raw clip time, spoken words only): (text, start, end)
VO_WORDS_RAW = {
    'c_dont':     [("Zip.", 0.32, 0.96), ("Don't.", 1.28, 2.08)],
    'c_sign':     [("The", 0.08, 0.24), ("sign", 0.32, 0.64), ("literally", 0.80, 1.36), ("says", 1.56, 1.76),
                   ("DO", 1.92, 2.08), ("NOT", 2.16, 2.48), ("PRESS.", 2.56, 3.36)],
    'z_looking':  [("I'm", 0.32, 0.56), ("just", 0.64, 0.88), ("LOOKING", 1.04, 1.36), ("at", 1.52, 1.60), ("it!", 1.68, 2.24)],
    'z_seefine':  [("...See?", 1.104, 1.68), ("Totally", 1.92, 2.40), ("fine.", 2.48, 3.28)],
    'c_this':     [("Oh,", 0.16, 0.76), ("so", 0.96, 1.20), ("THIS", 1.28, 1.52), ("is", 1.60, 1.76), ("what", 1.84, 1.92),
                   ("it", 2.00, 2.08), ("does.", 2.16, 2.88)],
    'z_unpress':  [("HOW", 0.24, 0.40), ("DO", 0.48, 0.64), ("I", 0.72, 0.80), ("UNPRESS", 0.96, 1.44), ("IT?!", 1.60, 2.16)],
    'c_youdont':  [("You", 0.288, 0.32), ("don't.", 0.40, 0.96)],
    'z_itsfine':  [("...it's", 0.232, 0.48), ("fine.", 0.56, 1.32), ("It's", 1.68, 1.92), ("fine.", 2.00, 2.72)],
    'c_sighdont': [("Zip.", 1.20, 1.76), ("Don't.", 2.40, 3.36)],
}
# words emphasised in captions (bigger); SHOUT words shake
KEY_WORDS = {'ONE', 'LOOKING', 'NOT', 'THIS', 'UNPRESS', "DON'T.", 'PRESS.', 'DO', 'IT?!', 'HOW'}
SHOUT_CLIPS = {'z_unpress', 'z_looking'}

# Story beats
HOOK_ZOOM = (0.55, 0.95)          # smash zoom out
WALK_AWAY = (3.0, 4.4)
MOONWALK = (4.4, 5.55)
BLOCK1 = 5.45                     # computer pops in front
SHOE = (6.1, 7.25)
BLOCK2 = 7.15
TRIP = (7.55, 8.2)
CATCH = 8.15
FREEZE = (10.25, 12.8)
PRESS = 13.30
BOOP = 13.36
CRICKET = (14.3, 15.25)
POP = 18.25
FLIP = 20.0
WHY = 22.0
MOONFALL = 24.0
BONK = 24.75
SPROUT = 26.0
CRACK = 30.0
SIREN = (30.5, 40.95)
COUNT = [(31.8, '10'), (32.8, '9'), (33.8, '8'), (34.8, '7'), (35.8, '6'), (36.8, '5'), (37.8, '4'),
         (38.8, '3'), (39.5, '2'), (40.2, '1')]
SHATTER = 41.20
REWIND = (44.6, 49.4)
NORMAL = 49.6
DRIFT = 56.0
