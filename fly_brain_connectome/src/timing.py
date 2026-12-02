"""Shared timeline: scene bounds, word times, camera cuts and sound-effect events (all derived from the
forced-aligned voiceover so visuals, captions and SFX stay in sync)."""
import json, os, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "..", "build")
FPS = 30
TL = json.load(open(os.path.join(BUILD, "timeline.json")))
DUR = TL["duration"]
SC = {s["key"]: s for s in TL["scenes"]}
ORDER = [s["key"] for s in TL["scenes"]]
WORDS = [dict(w, scene=s["key"], sent=si) for s in TL["scenes"] for si, se in enumerate(s["sentences"]) for w in se["words"]]


def _n(x): return re.sub(r"[^a-z0-9]", "", x.lower())


def wt(scene, prefix, n=0, end=False):
    c = [w for w in WORDS if w["scene"] == scene and _n(w["text"]).startswith(_n(prefix))]
    return c[n]["end" if end else "start"]


def sent(scene, i):
    return SC[scene]["sentences"][i]


def scene_at(t):
    for s in TL["scenes"]:
        if t < s["end"]: return s["key"]
    return ORDER[-1]


SHOTS = {
    "hook": [SC["hook"]["start"], 1.6],
    "scale": [SC["scale"]["start"], wt("scale", "with"), wt("scale", "139") + 1.4],
    "slicing": [SC["slicing"]["start"], wt("slicing", "7,000"), wt("slicing", "and")],
    "tracing": [SC["tracing"]["start"], wt("tracing", "and"), wt("tracing", "checked")],
    "connectome": [SC["connectome"]["start"], sent("connectome", 1)["start"], wt("connectome", "called")],
    "compare": [SC["compare"]["start"], wt("compare", "An"), wt("compare", "FlyWire"), sent("compare", 3)["start"]],
    "simulation": [SC["simulation"]["start"], wt("simulation", "It"), wt("simulation", "tastes") - 0.15],
    "outro": [SC["outro"]["start"], wt("outro", "make"), wt("outro", "Next"), wt("outro", "maybe"), wt("outro", "Follow")],
}
CUTS = sorted(t for v in SHOTS.values() for t in v)


def shot(t):
    """returns (scene key, shot index, local time in shot, shot duration, scene-local time)"""
    k = scene_at(t)
    b = SHOTS[k] + [SC[k]["end"]]
    i = max(j for j in range(len(b) - 1) if t >= b[j] - 1e-9) if t >= b[0] else 0
    return k, i, t - b[i], b[i + 1] - b[i], t - SC[k]["start"]


# synapse wave launch times (used by renderer and zap SFX)
def _waves():
    w = []
    c = SC["connectome"]
    w += list(np.arange(c["start"] + 0.3, c["end"] - 0.3, 0.9))
    tr = SC["tracing"]
    w += list(np.arange(wt("tracing", "checked"), tr["end"] - 0.2, 0.8))
    sm = SC["simulation"]
    w += list(np.arange(sm["start"] + 0.25, wt("simulation", "It") - 0.1, 0.55))
    w += [wt("outro", "140,000"), wt("outro", "connections")]
    return sorted(w)


WAVES = _waves()

# growth windows
GROW_SCALE = (wt("scale", "139") - 0.1, wt("scale", "neurons", end=True))
GROW_TRACE = (SC["tracing"]["start"] + 0.2, wt("tracing", "and") - 0.1)
COUNTER = (wt("connectome", "result") , wt("connectome", "54.5", end=True))
BARS = [wt("compare", "300"), wt("compare", "25,000"), wt("compare", "140,000")]
PULSE = (wt("simulation", "predict"), wt("simulation", "tastes"))
PROBOSCIS = (wt("simulation", "tastes") - 0.1, wt("simulation", "sugar", end=True) + 0.5)
CT1_GROW = (wt("outro", "TWO") - 0.1, wt("outro", "CT1", end=True) + 0.2)
ENDCARD = wt("outro", "Follow")


def sfx_events():
    ev = []
    for c in CUTS:
        ev.append(("whoosh", c - 0.12 if c > 0.2 else 0.0, 1.0 if c > 0.2 else 1.2))
    ev.append(("impact", 0.0, 1.0))
    # slicing: rapid card swishes
    s0 = SC["slicing"]["start"] + 0.35
    for i, tt in enumerate(np.arange(s0, wt("slicing", "7,000"), 0.16)):
        ev.append(("slice", tt, 0.55 + 0.25 * (i % 2)))
    ev.append(("slice", wt("slicing", "7,000"), 1.1)); ev.append(("slice", wt("slicing", "7,000") + 0.45, 0.9))
    # EM scan blips
    for tt in np.arange(wt("slicing", "imaged"), SC["slicing"]["end"] - 0.2, 0.42):
        ev.append(("blip", tt, 0.5))
    # neuron tracing blips
    rng = np.random.default_rng(4)
    for tt in np.arange(GROW_TRACE[0], GROW_TRACE[1], 0.13):
        ev.append(("blip", tt + rng.uniform(-0.03, 0.03), 0.6))
    for tt in np.arange(GROW_SCALE[0], GROW_SCALE[1], 0.11):
        ev.append(("blip", tt, 0.45))
    for tt in np.arange(wt("tracing", "and") + 0.3, wt("tracing", "checked"), 0.25):
        ev.append(("blip", tt, 0.4))
    for w in WAVES:
        ev.append(("zap", w, 0.8))
    ev.append(("rise", COUNTER[0], COUNTER[1] - COUNTER[0]))
    ev.append(("ding", COUNTER[1] + 0.02, 0.5))
    for b in BARS:
        ev.append(("rise", b - 0.05, 0.6)); ev.append(("zap", b + 0.5, 0.5))
    for tt in np.arange(PULSE[0], PULSE[1], 0.18):
        ev.append(("blip", tt, 0.55))
    ev.append(("zap", PROBOSCIS[0] + 0.1, 0.9))
    for tt in np.arange(CT1_GROW[0], CT1_GROW[1], 0.12):
        ev.append(("blip", tt, 0.45))
    ev.append(("ding", ENDCARD, 1.0))
    return ev
