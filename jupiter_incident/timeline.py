"""Shared timeline for the "2011 Jupiter Incident" short: video and audio both read from here
so every caption, glitch and sound effect lands on the same frame."""

W, H, FPS = 1080, 1920, 30
DUR = 60.0
NF = int(DUR * FPS)  # 1800 frames
SR = 48000

# Typed "black box log" captions: (start, end, text, colour).  Scene 1 draws its own
# countdown caption (it must look identical at 0.0s and in the loop tail at 59.5s+).
GREEN = (178, 255, 170)
RED = (255, 90, 90)
AMBER = (255, 200, 90)
CAPTIONS = [
    (5.25, 8.50, "MISSION: OBSERVE JUPITER.", GREEN),
    (8.80, 12.0, "REAL MISSION: EUROPA.", RED),
    (12.15, 18.0, "CAMERA ROOM.", GREEN),
    (18.10, 20.0, 'JOE: "SPEED??"', AMBER),
    (20.25, 27.9, "MATEO: ...THEY'RE KEYS. THE KEYS ARE HERE.", RED),
    (28.05, 30.0, "KREEKCRAFT HAS LEFT THE GAME.", AMBER),
    (40.25, 44.6, "QUESO: NOPE. NOPE. NOPE.", AMBER),
    (46.05, 46.6, "LAUNCH!", RED),
    (46.65, 48.0, "ESCAPE POD AWAY", GREEN),
    (48.75, 51.4, "BLACK BOX RECOVERED — PACIFIC OCEAN.", GREEN),
    (51.50, 54.0, "SOLE SURVIVOR: CASEOH.", AMBER),
    (54.45, 59.75, "HE WENT BACK.", GREEN),
]
TYPE_CPS = 22.0  # typewriter characters per second

# Montage (30-40s): one-second cuts, captions shown instantly.
MONTAGE = [
    ("closet", "SUPPLY CLOSET"),
    ("multiply", "THEY'RE MULTIPLYING"),
    ("flicker", "LIGHTS FAILING"),
    ("joe_radio", 'JOE: "MATEO, COME IN—"'),
    ("static", "SIGNAL LOST"),
    ("mateo_gone", "MATEO?"),
    ("swarm", "THEY'RE EVERYWHERE"),
    ("blast", "PEW PEW PEW"),
    ("joe_gone", "JOE BARTOLOZZI HAS LEFT THE GAME."),
    ("queso_turn", 'QUESO: "UH OH."'),
]

# Glitch frames: (start, duration, intensity).  Each one also gets a glitch/stutter sound.
GLITCHES = [
    (4.98, 0.10, 0.6),
    (8.50, 0.30, 1.0),
    (11.95, 0.10, 0.6),
    (18.05, 0.10, 0.5),
    (19.95, 0.12, 0.7),
    (27.95, 0.12, 0.7),
] + [(30.0 + i, 0.07, 0.6) for i in range(10) if i != 5] + [
    (34.93, 0.06, 0.4),
    (39.98, 0.10, 0.6),
    (46.58, 0.10, 0.6),
    (47.95, 0.12, 0.8),
    (53.95, 0.12, 0.7),
    (59.48, 0.14, 0.9),
]

ALARM_START, ALARM_END, ALARM_PERIOD = 21.5, 47.95, 1.0

# Queso's heavy stomps while running (40-44.6s): one landing every STEP seconds.
QUESO_STEP = 0.36
QUESO_RUN = (40.0, 44.55)
POOF_TIMES = [27.45, 38.55]

# ---------------------------------------------------------------- v2: school flashback + voiced cast
# The film is now 83 s: 0-5 launch (cold open), 5-28 school flashback, 28-83 = the original 5-60 mission
# shifted by SHIFT.  Mission scenes and their sound effects still use the original ("old") times above.
TOTAL = 83.0
NF_TOTAL = int(TOTAL * FPS)
FLASH = (5.0, 28.0)
SHIFT = FLASH[1] - FLASH[0]

FLASH_CAPTIONS = [
    (5.35, 7.0, "YEARS EARLIER...", AMBER),
    (7.05, 12.0, "2ND GRADE.", GREEN),
    (12.10, 17.5, "LUNCH.", GREEN),
    (17.60, 22.5, "RECESS.", GREEN),
]
FLASH_GLITCHES = [(4.98, 0.45, 1.0), (11.97, 0.08, 0.5), (17.47, 0.08, 0.5), (22.47, 0.08, 0.5),
                  (27.85, 0.15, 0.9)]

# Cast voices (local Kokoro TTS, generic voices; not imitations of anyone's real voice).
VOICES = {
    "narrator": ("am_michael", 0.95),
    "speed": ("am_puck", 1.12),
    "queso": ("am_onyx", 0.95),
    "joe": ("am_liam", 1.0),
    "kreek": ("am_echo", 1.02),
    "mateo": ("am_eric", 1.0),
}
KID_PITCH = 1.28  # kid lines: pitched up ~4 semitones

# Dialogue on the NEW timeline: (start, latest end, speaker, spoken text, on-screen text, fx)
# speaker "joe_kid" etc. = kid version.  fx: "" or "radio".  Narrator lines get no bubble.
SCRIPT = [
    (0.30, 3.70, "narrator", "In twenty eleven, five astronauts launched for Jupiter.", None, ""),
    (3.80, 4.95, "speed", "Let's gooo!", "LET'S GOOOO!", ""),
    (5.10, 7.05, "narrator", "It all started in second grade.", None, ""),
    (7.30, 8.85, "speed_kid", "Yo, Kay-so! Sit with us!", "Yo, Queso! Sit with us!", ""),
    (8.95, 9.70, "queso_kid", "Bet!", "Bet!", ""),
    (9.75, 11.00, "joe_kid", "Can I sit with you?", "Can I sit with you?", ""),
    (11.05, 11.98, "kreek_kid", "It's full!", "Sorry, it's full!", ""),
    (12.55, 13.90, "joe_kid", "Is this seat taken?", "Is this seat taken?", ""),
    (14.00, 16.10, "kreek_kid", "It's saved... for Mateo's backpack.", "It's saved... for Mateo's backpack.", ""),
    (16.20, 17.40, "mateo_kid", "Oh, algo.", "...o algo.", ""),
    (17.80, 19.90, "kreek_kid", "When we grow up, we're going to Jupiter!", "When we grow up, we're going to Jupiter!", ""),
    (20.00, 21.00, "joe_kid", "Can I come?", "Can I come?", ""),
    (21.10, 22.45, "queso_kid", "Four seats, bro.", "Only four seats, bro.", ""),
    (22.70, 25.30, "narrator", "They grew up together. Well... most of them.", None, ""),
    (25.70, 27.70, "joe", "Guys, I'm in the photo too!", "Guys, I'm in the photo too!", ""),
    (28.40, 31.40, "narrator", "Officially, they were only there to observe Jupiter.", None, ""),
    (31.90, 34.80, "narrator", "But the real mission... was Europa.", None, ""),
    (35.20, 36.60, "speed", "Chat, cam five is tweaking.", "Chat, camera 5 is tweaking.", ""),
    (36.70, 38.20, "speed", "What is that?!", "WHAT IS THAT?!", ""),
    (38.30, 39.45, "speed", "I'm gonna go check!", "I'm gonna go check!", ""),
    (39.60, 40.95, "narrator", "He never came back.", None, ""),
    (41.10, 42.90, "joe", "Speed? Guys? Hello?", "Speed?? Guys? Hello?", ""),
    (43.30, 45.60, "mateo", "They're keys... the keys are here!", "They're keys... THE KEYS ARE HERE!", "radio"),
    (46.40, 47.90, "kreek", "Why is it... jingling?", "Why is it... jingling?", ""),
    (48.40, 49.90, "kreek", "Guys? Guys!", "GUYS?! GUYS!", ""),
    (50.90, 52.90, "narrator", "Kreek Craft was the first to go.", None, ""),
    (53.15, 54.90, "joe", "Fine. I'll do it myself.", "Fine. I'll do it myself.", ""),
    (54.95, 55.97, "narrator", "They multiplied.", None, ""),
    (56.05, 57.30, "joe", "Mateo, come in!", "Mateo, come in!", "radio"),
    (58.10, 59.90, "narrator", "Then Mateo went quiet.", None, ""),
    (61.40, 62.35, "narrator", "Then Joe.", None, ""),
    (62.40, 63.10, "queso", "Uh oh.", "Uh oh.", ""),
    (63.40, 65.20, "queso", "Nope! Nope! Nope!", "NOPE! NOPE! NOPE!", ""),
    (65.40, 67.40, "narrator", "Only Kay-so made it out.", None, ""),
    (67.65, 68.65, "queso", "I'm not gonna fit...", "I'm not gonna fit...", ""),
    (68.95, 69.60, "queso", "Launch!", "LAUNCH!", ""),
    (71.70, 74.40, "narrator", "Years later, the black box washed ashore.", None, ""),
    (74.70, 76.90, "narrator", "The sole survivor? Case-oh.", None, ""),
    (77.40, 79.45, "narrator", "But Kay-so never forgot his crew.", None, ""),
    (79.70, 82.40, "queso", "I'm coming back for y'all. Even Joe.", "I'm coming back for y'all. Even Joe.", ""),
]
