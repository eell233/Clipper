"""Script, scene windows and the shot list derived from the voice timing."""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
DUR = 60.0
FPS = 30
NFRAMES = int(DUR * FPS)

# (scene, sentence id, text). The user's lines are kept verbatim; a few bridging
# lines were added so the narration fills the minute (~130 words).
SCRIPT = [
    (1, "s1",  "That one kid in every class who has never said a normal sentence in his life."),
    (2, "s2a", "Brayden walks in, and the whole room goes quiet."),
    (2, "s2b", "Teacher says good morning."),
    (2, "s2c", "He says, 'skibidi.'"),
    (2, "s2d", "Nobody laughs."),
    (2, "s2e", "He laughs for all of us."),
    (2, "s2f", "For like, ten seconds."),
    (3, "s3a", "Then it's group project time."),
    (3, "s3b", "We need one idea."),
    (3, "s3c", "Just one."),
    (3, "s3d", "He gives us, 'sigma grindset.'"),
    (3, "s3e", "That's not an idea, Brayden."),
    (3, "s3f", "That's a hoodie."),
    (4, "s4a", "At lunch, he tells the same 'Ohio' joke four times."),
    (4, "s4b", "Each time, louder."),
    (4, "s4c", "Each time, worse."),
    (4, "s4d", "By the fourth one, we're at a different table."),
    (5, "s5a", "Test day."),
    (5, "s5b", "Total silence."),
    (5, "s5c", "Somebody drops a pencil."),
    (5, "s5d", "Then, from the back row... 'rizz.'"),
    (5, "s5e", "Even the teacher put her head down."),
    (6, "s6a", "The bell rings."),
    (6, "s6b", "Everybody groans."),
    (6, "s6c", "And tomorrow?"),
    (6, "s6d", "It all starts over."),
    (6, "s6e", "Because every class has..."),
]

# scene windows (seconds); the hook line is long, so scene 1 runs a little past 3 s
SCENES = {1: (0.0, 4.4), 2: (4.4, 15.6), 3: (15.6, 27.6), 4: (27.6, 40.0), 5: (40.0, 52.0), 6: (52.0, 60.0)}
FACE_BACK = 58.25  # the closing cut back to the opening face shot (loop point)


def scene_text(scene):
    return " ".join(t for s, _, t in SCRIPT if s == scene)


def clean_word(w):
    return re.sub(r"[\"'‘’“”]", "", w).replace("…", "...")


def estimate_timing():
    """Rough timing (2.6 words/s, evenly spread) used before real TTS exists."""
    sents = []
    for scene, (a, b) in SCENES.items():
        items = [(sid, t) for s, sid, t in SCRIPT if s == scene]
        words_total = sum(len(t.split()) for _, t in items)
        speech = words_total / 2.6
        gap = max(0.15, (b - a - speech) / (len(items) + 1))
        cur = a if scene == 1 else a + gap
        for sid, t in items:
            ws = t.split()
            words = []
            for w in ws:
                words.append({"w": w, "s": cur, "e": cur + 1 / 2.6 - 0.05})
                cur += 1 / 2.6
            sents.append({"id": sid, "scene": scene, "text": t, "start": words[0]["s"], "end": words[-1]["e"],
                          "words": words})
            cur += gap
    return {"sentences": sents}


def load_timing():
    p = os.path.join(BUILD, "timing.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    return estimate_timing()


class Timeline:
    def __init__(self, timing=None):
        self.timing = timing or load_timing()
        self.sent = {s["id"]: s for s in self.timing["sentences"]}
        self.words = [w for s in self.timing["sentences"] for w in s["words"]]
        self.shots = self._build_shots()

    def st(self, sid):
        return self.sent[sid]["start"]

    def en(self, sid):
        return self.sent[sid]["end"]

    def word_t(self, sid, needle):
        for w in self.sent[sid]["words"]:
            if needle.lower() in clean_word(w["w"]).lower():
                return w["s"]
        return self.st(sid)

    def _build_shots(self):
        S = self.st
        lead = 0.12  # cut slightly before the line starts
        cuts = [
            ("face_hook", 0.0),
            ("brainrot", self.word_t("s1", "never") - lead),
            ("walk_in", SCENES[2][0]),
            ("teacher", S("s2b") - lead),
            ("skibidi", S("s2c") - lead),
            ("crickets", S("s2d") - lead),
            ("laugh", S("s2e") - lead),
            ("laugh_wide", S("s2f") - lead),
            ("project_wide", SCENES[3][0]),
            ("project_poster", S("s3b") - lead),
            ("sigma", S("s3d") - lead),
            ("sigma_react", S("s3e") - lead),
            ("hoodie", S("s3f") - lead),
            ("lunch1", SCENES[4][0]),
            ("lunch2", S("s4b") - lead),
            ("lunch3", S("s4c") - lead),
            ("lunch_wide", S("s4d") - lead),
            ("test_wide", SCENES[5][0]),
            ("test_rows", S("s5b") - lead),
            ("pencil", S("s5c") - lead),
            ("rizz", S("s5d") - lead),
            ("teacher_down", S("s5e") - lead),
            ("bell", SCENES[6][0]),
            ("groan", S("s6b") - lead),
            ("tomorrow", S("s6c") - lead),
            ("walk_back", S("s6d") - lead),
            ("face_loop", FACE_BACK),
        ]
        shots = []
        for i, (name, t0) in enumerate(cuts):
            t1 = cuts[i + 1][1] if i + 1 < len(cuts) else DUR
            shots.append({"name": name, "t0": t0, "t1": t1})
        return shots

    def shot_at(self, t):
        for sh in self.shots:
            if sh["t0"] <= t < sh["t1"]:
                return sh
        return self.shots[-1]
