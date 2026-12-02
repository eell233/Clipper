"""Script, delivery and emphasis data for "What To Do When Goblins Attack Your Village".

Each phrase is synthesised separately so we control pacing: dramatic pauses after
ellipses, quick-fire punch words, speed-ups on the frantic bits.

Markup: *word* marks the emphasised (yellow) caption word. Punctuation stays in the
spoken text; captions strip it (except apostrophes).

(line_id, text, speed, pause_after_seconds)
"""

PHRASES = [
    # 1 HOOK
    (1, "If goblins ever attack your *village*...", 1.08, 0.24),
    (1, "do *NOT* run!", 0.92, 0.30),
    # 2
    (2, "Step one:", 1.05, 0.08),
    (2, "ring the *bell!*", 1.08, 0.12),
    (2, "Nice and *loud.*", 1.12, 0.24),
    # 3
    (3, "*Problem* is...", 1.0, 0.30),
    (3, "the goblins *hear* it too.", 1.04, 0.24),
    # 4
    (4, "*Fifty* of 'em.", 1.12, 0.06),
    (4, "*Tiny.*", 1.15, 0.04),
    (4, "*Screaming!*", 1.12, 0.06),
    (4, "Holding spears made from *YOUR* fence!", 1.18, 0.28),
    # 5
    (5, "Step two:", 1.05, 0.08),
    (5, "shut the *gate!*", 1.06, 0.30),
    (5, "*Bonk.*", 0.95, 0.30),
    # 6
    (6, "They *climb* over it.", 1.12, 0.14),
    (6, "Of *course* they climb over it.", 0.98, 0.30),
    # 7
    (7, "Step three:", 1.05, 0.08),
    (7, "call the *knights!*", 1.02, 0.28),
    # 8
    (8, "*Shiny* armor. Big *swords*...", 1.04, 0.30),
    (8, "and the goblins *steal* their *horses!*", 1.16, 0.30),
    # 9 TV cutaway
    (9, "*This* just in...", 0.98, 0.20),
    (9, "goblins. On. *Horses.*", 1.0, 0.18),
    (9, "Experts are *baffled.*", 1.1, 0.30),
    # 10
    (10, "Step four:", 1.05, 0.08),
    (10, "you need *BIGGER* help.", 1.02, 0.16),
    (10, "*Stomp* three times.", 0.98, 0.32),
    # 11
    (11, "The hill *opens* up...", 1.02, 0.30),
    (11, "and the *giant* wakes up.", 0.98, 0.30),
    # 12
    (12, "One *kick.*", 1.0, 0.10),
    (12, "*Twenty* goblins.", 1.08, 0.12),
    (12, "*Gone.*", 0.95, 0.36),
    # 13
    (13, "But *then*...", 0.98, 0.32),
    (13, "the Goblin *King* shows up.", 0.98, 0.16),
    (13, "Tiny crown. *HUGE* attitude.", 1.02, 0.30),
    # 14
    (14, "That's when *Grandma* puts down her *tea.*", 1.0, 0.32),
    # 15
    (15, "And the *WHOLE* village grabs *pans*, *brooms*, and *pitchforks!*", 1.12, 0.30),
    # 16
    (16, "*Goblins?*", 1.05, 0.04),
    (16, "*Running!*", 1.1, 0.12),
    (16, "*Village?*", 1.05, 0.04),
    (16, "*Saved!*", 1.1, 0.16),
    (16, "*Party* all night!", 1.1, 0.40),
    # 17 LOOP LINE -> leads back into line 1
    (17, "Until the next *morning*...", 0.98, 0.30),
    (17, "you hear *drums* in the forest.", 1.0, 0.26),
    (17, "So *listen* to me...", 1.06, 0.0),
]

# Silence after the final word before the loop wraps to frame 0 (seconds).
TAIL_GAP = 0.12
SPEED_MUL = 0.95
PAUSE_MUL = 1.4
