"""Narration script. Every fact is taken verbatim from the brief.

Token syntax: plain words are spoken as written; {DISPLAY|spoken words} shows DISPLAY on screen
while the TTS speaks the spoken form (used for numbers and acronyms).
"""

SCENES = [
    dict(key="hook", sentences=[
        "Scientists mapped EVERY neuron in this fly's brain.",
    ]),
    dict(key="scale", sentences=[
        "A brain smaller than a poppy seed…",
        "with {139,255|one hundred thirty-nine thousand, two hundred fifty-five} neurons.",
    ]),
    dict(key="slicing", sentences=[
        "They sliced one female fruit fly's brain into {7,000+|seven thousand plus} ultra-thin sections",
        "and imaged each one with an electron microscope.",
    ]),
    dict(key="tracing", sentences=[
        "Then machine learning traced each neuron through every slice,",
        "and a worldwide team, including volunteers, checked and corrected the map.",
    ]),
    dict(key="connectome", sentences=[
        "The result: {54.5 MILLION|fifty-four point five million} connections.",
        "A full wiring diagram called a “connectome.”",
    ]),
    dict(key="compare", sentences=[
        "A worm: about {300|three hundred} neurons.",
        "An earlier partial fly map: about {25,000|twenty-five thousand}.",
        "{FlyWire|Fly Wire}: about {140,000|one hundred forty thousand}.",
        "The biggest complete brain map ever made.",
    ]),
    dict(key="simulation", sentences=[
        "Scientists even built a computer model of the whole brain.",
        "It helped predict which neurons make a fly start eating when it tastes sugar.",
    ]),
    dict(key="outro", sentences=[
        "Fun fact: just TWO neurons called {CT1|C T one} make over {140,000|one hundred forty thousand} connections each.",
        "Next step: mapping bigger brains…",
        "maybe one day, ours.",
        "Follow for more mind-blowing science!",
    ]),
]

import re

def tokenize(sentence):
    """Return list of (display, spoken) tokens."""
    out = []
    for m in re.finditer(r"\{([^|}]+)\|([^}]+)\}(\S*)|(\S+)", sentence):
        if m.group(4):
            w = m.group(4)
            out.append((w, w))
        else:
            out.append((m.group(1) + m.group(3), m.group(2) + m.group(3)))
    return out

def spoken_text(sentence):
    return " ".join(sp for _, sp in tokenize(sentence))
