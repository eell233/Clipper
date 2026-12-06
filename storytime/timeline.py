"""Master timeline: voice-over placement, word-level caption timing, sound effects.

Word timings for the voice clips come from the TTS alignment (seconds within each source clip).
Lines that "me" says out loud in-scene use a synthesized cartoon blip voice instead (see audio.py),
with hand-set word timings.
"""

DURATION = 58.6

# word alignments of the source clips (start, end, text)
WORDS = {
    "a1": [(0.08, .24, "Being"), (.32, .4, "a"), (.48, .72, "sub"), (.88, 1.12, "five"), (1.24, 1.36, "is"),
           (1.44, 2.4, "crazy."), (2.64, 2.8, "My"), (2.88, 3.12, "phone"), (3.2, 3.52, "hates"),
           (3.6, 4.04, "me."), (4.32, 4.72, "Pigeons"), (4.8, 5.04, "rob"), (5.12, 5.52, "me."),
           (5.76, 6.16, "Automatic"), (6.24, 6.48, "doors"), (6.56, 6.8, "open"), (6.88, 6.96, "for"),
           (7.04, 8.0, "squirrels..."), (8.04, 8.08, "but"), (8.16, 8.32, "not"), (8.4, 9.12, "me."),
           (9.24, 9.6, "Like,"), (9.68, 9.72, "the"), (9.76, 10.16, "universe"), (10.24, 10.48, "just"),
           (10.6, 10.88, "doesn't"), (11.0, 11.12, "see"), (11.2, 11.6, "me.")],
    "a2": [(.08, .24, "So"), (.32, .4, "me"), (.44, .48, "and"), (.56, .64, "my"), (.72, .88, "boy"),
           (1.04, 1.36, "Chad"), (1.44, 1.52, "are"), (1.64, 1.76, "just"), (1.84, 2.56, "chilling."),
           (2.8, 2.96, "He"), (3.08, 3.24, "walks"), (3.28, 3.36, "in"), (3.44, 3.52, "like"), (3.6, 3.68, "a"),
           (3.72, 4.16, "shampoo"), (4.24, 5.0, "commercial."), (5.28, 5.36, "I"), (5.44, 5.6, "lose"),
           (5.68, 5.76, "a"), (5.88, 6.0, "fight"), (6.08, 6.16, "to"), (6.24, 6.32, "a"), (6.4, 7.16, "doormat."),
           (7.44, 7.52, "Then"), (7.6, 7.76, "this"), (7.84, 8.08, "girl"), (8.2, 8.4, "walks"),
           (8.48, 9.12, "up..."), (9.16, 9.2, "and"), (9.28, 9.52, "looks"), (9.68, 9.84, "right"),
           (9.92, 10.08, "at"), (10.2, 10.6, "me."), (11.013, 11.04, "And"), (11.12, 11.2, "for"),
           (11.28, 11.36, "the"), (11.52, 11.68, "first"), (11.8, 11.92, "time"), (11.96, 12.0, "in"),
           (12.08, 12.24, "my"), (12.44, 13.12, "life..."), (13.2, 13.28, "a"), (13.44, 13.6, "girl"),
           (13.68, 14.16, "finally"), (14.24, 14.64, "notices"), (14.72, 15.12, "me.")],
    "g1": [(.16, .72, "Hey!"), (.8, .88, "Can"), (.96, 1.0, "I"), (1.04, 1.12, "get"), (1.2, 1.28, "your"),
           (1.36, 1.6, "friend's"), (1.68, 2.32, "number?")],
    "g2": [(.32, 1.28, "So..."), (1.36, 1.44, "the"), (1.6, 2.48, "number?")],
    "c1": [(.32, 1.04, "Sorry."), (1.28, 1.44, "I'm"), (1.48, 1.76, "hanging"), (1.84, 1.92, "with"),
           (2.0, 2.08, "my"), (2.2, 2.32, "boy"), (2.4, 3.12, "today.")],
    "a3": [(.24, .48, "Sub"), (.64, .88, "five"), (.96, 1.72, "face."), (2.0, 2.16, "Ten"), (2.24, 2.32, "out"),
           (2.4, 2.48, "of"), (2.6, 2.72, "ten"), (2.8, 3.04, "best"), (3.12, 3.76, "friend."),
           (4.08, 4.32, "...Then"), (4.36, 4.4, "the"), (4.48, 4.8, "flower"), (4.88, 5.12, "pot"),
           (5.28, 5.68, "finally"), (5.76, 5.92, "got"), (6.0, 6.48, "me.")],
}

# (clip, src_start, src_end, dst_start, caption chunks ('|' splits pop-in groups), style)
VO = [
    ("a1", 0.00, 2.52, 0.10, "Being a|sub five|is crazy.", "n"),
    ("a1", 2.56, 4.16, 2.80, "My phone|hates me.", "n"),
    ("a1", 4.24, 5.64, 4.75, "Pigeons|rob me.", "n"),
    ("a1", 5.68, 9.18, 6.45, "Automatic doors|open for|squirrels...|but not me.", "n"),
    ("a1", 9.18, 11.55, 10.05, "Like, the|universe just|doesn't see me.", "n"),
    ("a2", 0.00, 2.68, 12.60, "So me and|my boy Chad|are just chilling.", "n"),
    ("a2", 2.72, 5.14, 15.35, "He walks in|like a shampoo|commercial.", "n"),
    ("a2", 5.20, 7.30, 17.85, "I lose a|fight to a|doormat.", "n"),
    ("a2", 7.36, 10.80, 20.15, "Then this|girl walks up...|and looks|right at me.", "n"),
    ("a2", 10.82, 15.08, 23.75, "And for the|first time|in my life...|a girl finally|notices me.", "n"),
    ("g1", 0.00, 2.28, 28.25, "Hey!|Can I get|your friend's|number?", "girl"),
    ("g2", 0.00, 2.51, 44.75, "So...|the number?", "girl"),
    ("c1", 0.00, 3.16, 47.45, "Sorry.|I'm hanging|with my boy|today.", "chad"),
    ("a3", 0.00, 1.80, 50.95, "Sub five|face.", "n"),
    ("a3", 1.85, 3.88, 52.90, "Ten out of ten|best friend.", "n"),
    ("a3", 3.95, 6.43, 55.20, "...Then the|flower pot|finally got me.", "n"),
]

# in-scene lines without TTS: (text with '|' chunks, [word start times], end, style, voice)
# voice: 'me' = cartoon blip voice, None = silent caption (sfx carries it)
MANUAL = [
    ("*CRACK*", [30.95], 31.35, "sfx", None),
    ("bonk.|bonk.|bonk.", [31.45, 31.85, 32.25], 32.75, "sfx", None),
    ("Cool|cool|cool.", [33.10, 33.45, 33.80], 34.35, "me", "me"),
    ("So I|shoot|my shot.", [34.55, 34.75, 35.10, 35.30, 35.45], 36.05, "n", None),
    ("Are you|my acne?", [36.30, 36.55, 36.85, 37.05], 37.85, "me", "me"),
    ("'Cause I|can't get you|off my mind...", [38.05, 38.30, 38.55, 38.80, 39.00, 39.25, 39.45, 39.70], 40.25, "me", "me"),
    ("...or|my face.", [40.45, 40.75, 41.00], 41.55, "me", "me"),
    ("Silence.", [41.95], 42.95, "n", None),
    ("Even the|pigeon left.", [43.05, 43.30, 43.60, 43.95], 44.55, "n", None),
    ("THE END", [58.0], 58.6, "end", None),
]

# sound effects: (time, name, gain)
SFX = [
    (0.02, "whoosh", 0.5), (0.72, "pat", 0.9), (0.8, "pop", 0.4),
    (3.35, "slip", 0.8), (3.95, "crack", 0.9),
    (4.95, "flap", 0.9), (5.25, "chomp", 0.7),
    (6.40, "step", 0.4), (6.70, "step", 0.4), (7.60, "wave", 0.5), (8.45, "ding", 0.8), (8.45, "slide", 0.6),
    (9.45, "slide", 0.6), (9.60, "bonk", 0.9),
    (10.0, "whoosh", 0.5), (11.05, "fall", 0.6), (11.45, "smash", 0.9),
    (12.5, "whoosh", 0.4), (14.3, "pat", 0.7),
    (15.3, "choir", 0.6), (15.3, "wind", 0.6), (16.6, "sparkle", 0.6),
    (18.35, "trip", 0.9), (18.55, "thud", 1.0),
    (20.0, "whoosh", 0.4), (22.0, "zoom", 0.6), (22.9, "alert", 0.7),
    (23.75, "harp", 0.8), (24.6, "sparkle", 0.5), (26.3, "swish", 0.6), (27.25, "boing", 0.9),
    (28.12, "scratch", 0.9), (29.65, "zoom", 0.5),
    (30.95, "glass", 1.0), (31.45, "bonk", 0.8), (31.85, "bonk", 0.8), (32.25, "bonk", 0.9),
    (34.45, "whoosh", 0.6), (34.6, "dun", 0.8),
    (40.45, "zoom", 0.5), (41.15, "rimshot", 0.9),
    (41.7, "crickets", 0.8), (43.25, "flap", 0.8),
    (44.6, "whoosh", 0.3),
    (47.45, "ding", 0.5), (47.6, "sparkle", 0.7), (49.9, "aww", 0.0),
    (50.8, "harp", 0.5), (53.55, "fistbump", 0.9), (53.6, "sparkle", 0.6),
    (55.1, "whoosh", 0.3), (56.6, "fall", 0.7), (57.75, "bonk_big", 1.0), (57.8, "smash", 0.7),
    (58.0, "pop", 0.6),
]

# music sections: (start, end, kind)
MUSIC = [
    (0.0, 23.7, "bouncy"),
    (23.7, 28.1, "romance"),
    (33.0, 41.6, "awkward"),
    (44.6, 47.4, "awkward"),
    (47.4, DURATION, "bouncy"),
]
