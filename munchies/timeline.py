"""Shared timeline for MUNCHIES LOOP: dialogue, sound effects and on-screen SFX words.

All times are in seconds on the 60 s loop. The audio build writes the *actual* line timings
(after TTS + fitting) to build/dialogue.json; the renderer reads that, so captions and mouth
flaps always match the real audio.
"""

FPS = 30
DURATION = 60.0
NFRAMES = 1800
W, H = 1080, 1920

# Caption colours per speaker (bright, saturated, game-style)
SPEAKER_COLORS = {
    "KEV": (45, 240, 220),
    "DOM": (255, 150, 40),
    "WIZ": (120, 200, 255),
    "DWIZ": (205, 140, 255),
    "SFX": (255, 230, 60),
}

# Caption markup:  *word* = key word (bigger)   !word! = shouted (bigger + shaking)
# style: shout | normal | whisper | sleepy | squeak | crack
DIALOGUE = [
    # id   speaker start  slot_end caption                                                   tts text                                                    style
    ("L1", "KEV", 3.75, 5.35, "!DUUUDE.! This fridge is *MID,* *bre.*",                    "Duuuuude! This fridge is mid, breh.",                       "shout"),
    ("L2", "DOM", 5.40, 7.40, "*Y'all,* I'm so hungry I'd eat a *possum* in a *tuxedo!*",  "Yawl, I'm so hungry, I'd eat a possum in a tuxeedo!",        "shout"),
    ("L3", "KEV", 7.42, 7.98, "!SIDE! !QUEST!!",                                             "Side quest!",                                               "shout"),
    ("L4", "KEV", 10.55, 12.40, "Bro, that unicorn is !AURA! !FARMING! *fr.*",             "Bro, that unicorn is aura farming, for real.",              "shout"),
    ("L5", "DOM", 12.45, 14.55, "That horse got a *dang* *ICE* *CREAM* *CONE* on its head!", "That horse got a dang ice cream cone, on its head!",       "shout"),
    ("L6", "KEV", 16.65, 18.30, "Yo *UNC,* where can we get *munchies,* bro?",              "Yo unk, where can we get munchies, bro?",                   "shout"),
    ("L7", "WIZ", 18.60, 19.15, "!UNC?!!",                                                   "UNK?",                                                      "crack"),
    ("L8", "WIZ", 19.20, 20.30, "I am !FOUR! !HUNDRED! !AND! !TWO!!",                        "I am four hundred and two!",                                "shout"),
    ("L9", "WIZ", 20.70, 22.40, "The only munchies lie in the castle... of the !DARK! !WIZARD.!", "The only munchies lie in the castle. Of the dark wizard.", "normal"),
    ("L10", "DOM", 22.85, 24.00, "I reckon that's *lowkey* a *W.*",                         "I reckon that's low key a dubya.",                          "shout"),
    ("L11", "KEV", 24.05, 25.05, "High tier *normie,* bre.",                                "High tier normie, breh.",                                   "whisper"),
    ("L12", "WIZ", 25.15, 25.90, "!I! !HEARD! !THAT.!",                                      "I heard that!",                                             "crack"),
    ("L13", "KEV", 27.25, 29.45, "Dude... this forest is *NOT* *giving.* Lowkey *SUS.*",   "Dude. This forest is not giving. Low key suss.",            "whisper"),
    ("L14", "DOM", 32.00, 33.80, "*Lord* have mercy... that weren't *me.*",                 "Lord have mercy. That weren't me.",                         "normal"),
    ("L15", "DWIZ", 40.00, 41.60, "...five more minutes, *mom...*",                         "five more minutes, mom.",                                   "squeak"),
    ("L16", "DOM", 41.80, 43.50, "Look at this *CHUD,* sleepin' on the job.",               "Look at this chud, sleepin on the job.",                    "whisper"),
    ("L17", "DOM", 45.50, 47.10, "*No* *cap,* that's the *mother* *lode,* y'all.",          "No cap, that's the mother lode, yawl.",                     "whisper"),
    ("L18", "KEV", 56.90, 58.00, "*Core* *memory,* bre.",                                    "Core memory, breh.",                                        "sleepy"),
    ("L19", "DOM", 58.10, 58.90, "*Canon.*",                                                 "Canon.",                                                    "sleepy"),
]

# Big onomatopoeia words that slam onto the screen (time, text, duration, x, y, size, color, rot)
SFX_WORDS = [
    (0.14, "GRRRMBLE!!", 1.55, 520, 520, 150, (255, 80, 60), -6),
    (3.80, "*cough*", 0.6, 700, 640, 60, (230, 230, 230), 8),
    (7.70, "ZOOM!", 0.5, 640, 700, 120, (255, 230, 60), -8),
    (10.25, "*wink*", 0.7, 700, 560, 70, (255, 150, 220), 6),
    (14.70, "HMPH!", 0.8, 620, 560, 110, (255, 120, 200), 7),
    (16.00, "KA-BOOM!", 0.9, 520, 520, 130, (255, 210, 70), -5),
    (22.45, "KRAKOOM!", 0.9, 520, 470, 130, (220, 240, 255), 4),
    (30.00, "HOOT.", 0.6, 680, 420, 110, (255, 230, 120), 5),
    (30.25, "AAAAAAAH!!", 1.0, 500, 520, 130, (255, 90, 90), -4),
    (35.90, "GULP.", 0.8, 500, 560, 130, (190, 255, 160), 0),
    (39.20, "SNOOORE", 0.8, 560, 470, 90, (205, 140, 255), -6),
    (42.00, "SNOOORE", 0.8, 560, 470, 90, (205, 140, 255), 6),
    (44.60, "AHHHHH~", 1.3, 520, 420, 110, (255, 225, 110), 0),
    (47.60, "CRIIINKLE!!!", 1.3, 520, 500, 150, (255, 230, 60), -5),
    (49.00, "*snort*", 0.6, 600, 450, 70, (205, 140, 255), -6),
    (55.00, "FLOP!", 0.5, 560, 560, 110, (255, 200, 90), 6),
    (55.50, "CRUNCH", 0.45, 330, 620, 80, (255, 200, 90), -8),
    (56.05, "MUNCH", 0.45, 760, 600, 80, (255, 200, 90), 8),
]

# Sound effects: (time, name, gain_db, pan[-1..1])
SFX = [
    (0.10, "growl", 3.0, 0.0),
    (0.30, "boing_low", -2.0, 0.0),
    (0.55, "pop", -1.0, -0.3),
    (0.60, "pop", -1.0, 0.3),
    (0.78, "crash", -3.0, 0.4),
    (0.92, "crash", -5.0, -0.5),
    (1.02, "thud", -2.0, 0.0),
    (2.72, "whoosh", -3.0, 0.3),
    (3.05, "fridge", -2.0, 0.2),
    (3.50, "flutter", -6.0, 0.2),
    (3.80, "cough", -4.0, 0.3),
    (4.12, "bling", -5.0, 0.3),
    (7.40, "quest", -4.0, 0.0),
    (7.68, "whoosh_big", -1.0, 0.4),
    (8.15, "sparkle", -8.0, -0.2),
    (8.22, "boing", -5.0, -0.4),
    (8.55, "boing", -5.0, -0.1),
    (8.88, "boing", -5.0, 0.2),
    (9.05, "shimmer", -6.0, 0.3),
    (10.25, "twinkle", -4.0, 0.3),
    (14.65, "huff", -3.0, 0.3),
    (15.00, "whinny", -3.0, 0.3),
    (15.55, "whoosh", -5.0, 0.6),
    (16.00, "boom", 0.0, 0.0),
    (16.15, "sparkle", -5.0, 0.0),
    (18.35, "scratch", -3.0, 0.0),
    (18.60, "sting_short", -5.0, 0.0),
    (22.45, "lightning", 1.0, 0.0),
    (25.10, "whoosh_zoom", -2.0, 0.0),
    (25.90, "whoosh", -4.0, -0.3),
    (26.00, "wind", -10.0, 0.0),
    (28.60, "plink", -10.0, -0.5),
    (29.10, "plink", -10.0, 0.5),
    (30.00, "hoot", 0.0, 0.3),
    (30.25, "scream", 0.0, 0.0),
    (31.35, "thud", -4.0, 0.0),
    (31.55, "whistle", -8.0, 0.2),
    (34.00, "choir_dark", -2.0, 0.0),
    (34.00, "rumble", -4.0, 0.0),
    (35.90, "gulp", 0.0, 0.0),
    (44.00, "creak", -3.0, 0.2),
    (44.60, "choir", -2.0, 0.0),
    (47.60, "crinkle", 3.0, 0.0),
    (49.00, "snort", -2.0, 0.0),
    (49.30, "rustle", -6.0, 0.0),
    (50.15, "phew", -3.0, 0.0),
    (51.00, "whoosh_big", -4.0, 0.0),
    (51.60, "boing", -6.0, -0.3),
    (52.10, "whoosh", -5.0, 0.4),
    (52.45, "boing", -6.0, 0.3),
    (52.90, "whoosh", -5.0, -0.4),
    (53.30, "boing", -6.0, -0.2),
    (53.80, "whoosh", -5.0, 0.4),
    (54.30, "boing", -6.0, 0.2),
    (55.00, "thud", 0.0, 0.0),
    (55.02, "boing_low", -4.0, 0.0),
    (57.40, "rustle", -10.0, 0.3),
    (58.20, "click", -8.0, 0.4),
]
# tiptoe plinks through the hall montage
for _i in range(8):
    SFX.append((37.0 + _i * 0.25, "plink", -7.0, -0.4 + 0.11 * _i))
# snores (exhale) in the throne room and after the near-miss
for _t in (39.2, 42.0, 43.4, 49.8):
    SFX.append((_t, "snore", -2.0, 0.0))
# crunches while stuffing faces on the couch
for _i, _t in enumerate((55.45, 55.75, 56.05, 56.35, 56.65, 57.0, 57.45)):
    SFX.append((_t, "crunch", -6.0 - _i * 1.2, -0.3 if _i % 2 == 0 else 0.3))

# Silence beats (music muted) right before big sound gags: (start, end)
MUSIC_MUTES = [
    (22.15, 22.45),   # before lightning
    (29.55, 30.00),   # before the owl
    (47.15, 50.00),   # before + during the crinkle freeze
]

# Screen-shake events: (time, duration, amplitude in px)
SHAKES = [
    (0.12, 1.2, 26), (0.95, 0.25, 14), (16.0, 0.5, 22), (18.6, 0.5, 14), (19.2, 1.0, 10),
    (22.45, 0.6, 24), (25.15, 0.6, 16), (30.0, 0.15, 8), (30.25, 0.9, 20),
    (34.0, 0.5, 8), (47.6, 1.0, 30), (49.0, 0.2, 8), (55.0, 0.3, 16),
]
