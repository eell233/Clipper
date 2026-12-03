"""Shared timing for picture and sound.

90 BPM at 30 fps = exactly 20 frames per beat. 60 s = 90 beats.
Bars are 4/4 from beat 0, except one 2/4 "stop" bar at beats 72-74
(the hallway creak), so the 90 beats close on a full bar and the
loop lands back on the downbeat of bar 1.
"""
FPS = 30
DUR = 60.0
NF = int(FPS * DUR)          # 1800
BPM = 90
FPB = 20                     # frames per beat
SPB = 60.0 / BPM             # seconds per beat


def B(b):
    """beat -> frame"""
    return b * FPB


def T(b):
    """beat -> seconds"""
    return b * SPB


# ---- scene boundaries (frames) ----
S_HOOK = (0, 90)            # 0-3 s
S_ROOM = (90, 300)          # 3-10 s
S_HALL = (300, 510)         # 10-17 s
S_FRIDGE = (510, 800)       # 17-26.67 s (incl. shhh, beats 36-40)
S_ROUTINE = (800, 1440)     # beats 40-72 (26.67-48 s)
S_CREAK = (1440, 1530)      # 48-51 s
S_BACK = (1530, 1600)       # hallway return, 51-53.33 s
S_BED = (1600, 1800)        # 53.33-60 s

# ---- event beats ----
GROWL = 0.75                 # stomach growl start (beat)
EYES_SNAP = 3                # eyes snap open
ROLL_START, ROLL_LAND = 9.6, 11
HALL_STEPS = [16, 17, 18, 19, 20, 21, 22, 23]
SLIDE = (23.5, 25.4)
FRIDGE_OPEN = 26
GRABS = [27, 28, 29, 30, 31]           # bread cheese meat mac chips
BOTTLE_FALL = 31.5
CATCHES = [32, 33, 34]
STACK = 35
CONFETTI = 36
FRIDGE_CLOSE = 39.25

# routine
R_INTRO = [40, 41, 42, 43, 43.5]
INGR = [44, 48, 52, 56, 60, 62]         # bread cheese meat mac chips top
HUSS = [45, 49, 53, 57, 61, 63]
FLOURISH = [46, 46.5, 47, 47.5, 50, 50.5, 51, 51.5, 54, 54.5, 55, 55.5,
            58, 58.5, 59, 59.5, 60.5, 62.5, 64, 64.5, 65, 65.5]
FINALE = 66
SPARKLE = 66.5

CREAK = (72.25, 73.75)
STOP_BAR = (72, 74)
BACK_STEPS = [77, 77.5, 78, 78.5, 79, 79.5]
BED_SLIDE = 81
BITE = 82
EXHALE = 83
PHONE_UP = 85
PUSH = (85.2, 89.1)          # slow push into the eyes
