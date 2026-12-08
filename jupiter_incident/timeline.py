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

# Narrator: (start, latest end, spoken text).  Spelled for the TTS engine, so names read right:
# "Keis" -> "Keys", "CaseOh" -> "Case-oh", "Queso" -> "Kay-so".  Lines are sped up if they would
# run past their latest end, and never overlap the radio chatter (20.3-22.6s, 33.05-33.95s).
NARRATOR_VOICE = "am_michael"
NARRATOR_SPEED = 0.95
NARRATION = [
    (0.30, 4.80, "In twenty eleven, five streamers launched for Jupiter."),
    (5.40, 8.40, "Officially, they were only there to observe it."),
    (8.90, 11.90, "But the real mission... was Europa."),
    (12.30, 15.80, "Then I Show Speed saw something on camera five."),
    (16.60, 19.90, "He went to check it out. He never came back."),
    (23.10, 27.20, "They weren't aliens. They were keys. The Keys."),
    (27.90, 29.95, "Kreek Craft was the first to go."),
    (30.15, 32.95, "Joe armed up. The keys multiplied."),
    (35.10, 36.90, "Then Mateo went quiet."),
    (38.60, 39.70, "Then Joe."),
    (40.60, 44.40, "Only Kay-so made it to the escape pod. Barely."),
    (48.70, 51.40, "Years later, the black box washed ashore."),
    (51.70, 53.90, "The sole survivor? Case-oh."),
    (54.70, 56.90, "But Kay-so never forgot his crew."),
    (57.30, 59.20, "So he went back."),
]
