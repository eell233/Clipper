#!/usr/bin/env python3
"""Sound effects from the clipper skills: earshot (made from words), Real SFX's interface sounds, and CC0 recordings found with Openverse.

Cues in video.json "sfx" (audio.py also has simple built-in "kind" sounds):
  {"line":2,"word":3,"make":"a heavy wooden door closing","gain":0.4}   earshot renders it; optional "sound" (design id), "seed", "dur"
  {"t":4.2,"ui":"snap","pack":"organic","gain":0.3}                     Real SFX interface sound
  {"t":0,"file":"storm.mp3","bed":true,"len":6,"gain":0.2}              CC0 recording saved with `get` below
"bed": quiet background, starts at its time and fades. Everything else lands with its loudest moment on its time ("hit": false = starts there).

usage: sounds.py make <video_dir>                 renders all its "make" cues and says what each became
       sounds.py find "thunder"                    lists CC0 recordings
       sounds.py get <video_dir> <name.mp3> <id>   saves one with its source in <video_dir>/sounds/credits.json
"""
import hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np

SR = 48000
UI = os.path.expanduser("~/.claude/skills/real-sfx/vendor/node_modules/uisfx/sounds")
API = "https://api.openverse.org/v1/audio/"


def read(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(p.stdout, np.float32).astype(float)
    if p.returncode or not len(x) or np.abs(x).max() < 1e-4: raise SystemExit(f"cannot read a sound from {path}")
    return x / np.abs(x).max()


def made(c, d):
    if not shutil.which("earshot"): raise SystemExit('earshot is missing: run "bash setup_sound.sh", or use "kind" sounds')
    a = [c["make"], "--seed", str(c.get("seed", 0)), "--mono", "--no-loop"]
    for k in ("sound", "dur"):
        if k in c: a += [f"--{k}", str(c[k])]
    os.makedirs(f"{d}/build/sfx", exist_ok=True); f = f"{d}/build/sfx/{hashlib.sha256(json.dumps(a).encode()).hexdigest()[:16]}.wav"
    if not os.path.exists(f):
        tmp = f[:-4] + ".part.wav"; p = subprocess.run(["earshot", "make", *a, "-o", tmp, "--json"], capture_output=True, text=True, timeout=180)
        if p.returncode or not os.path.exists(tmp): raise SystemExit(f"earshot could not make '{c['make']}': {(p.stderr or p.stdout)[-300:]}")
        says = json.loads(p.stdout)["summary"].replace(os.path.basename(tmp), "").strip(": ")
        if "earshot makes no " in says and "sound" not in c: raise SystemExit(f"earshot has no '{c['make']}'. Reword it, name a design with \"sound\", or find a recording.\n{says}")
        print(f"  {c['make']} -> {says.splitlines()[0]}"); os.replace(tmp, f)
    return f


def load(c, d):
    """(samples, seconds from the first sample to the moment that belongs on the cue's time)"""
    if "make" in c: x = read(made(c, d))
    elif "ui" in c:
        f = f"{UI}/{c.get('pack', 'studio')}/{c['ui']}.mp3"
        if not os.path.exists(f): raise SystemExit(f"no interface sound {c['ui']} in {f}")
        x = read(f)
    else:
        cr = f"{d}/sounds/credits.json"; ok = json.load(open(cr)) if os.path.exists(cr) else {}
        if ok.get(c["file"], {}).get("license") != "cc0": raise SystemExit(f"{c['file']} has no CC0 record: save it with sounds.py get")
        x = read(f"{d}/sounds/{c['file']}")
    x = x[int(np.argmax(np.abs(x) > .02)):]                                   # drop silence at the front
    if "len" in c or c.get("bed"): x = x[:int(c.get("len", len(x) / SR) * SR)].copy()
    f = min(len(x) // 2, int((.5 if c.get("bed") else .3 if "len" in c else .01) * SR)); x = x.copy(); x[-f:] *= np.linspace(1, 0, f)
    if c.get("bed"): x[:f] *= np.linspace(0, 1, f)
    return x, 0 if c.get("bed") or c.get("hit") is False else int(np.argmax(np.abs(x))) / SR


def bands(x):
    p = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.array([p[(f >= a) & (f < b)].sum() + 1e-9 for a, b in ((250, 800), (800, 2500), (2500, 9000))])      # what a phone speaker plays


def measure(cues, voice, music):
    """Per cue: how far it stands out of everything else at its loudest moment, and whether it drowns the narrator."""
    out, w = [], int(.12 * SR); rest = voice + music
    for name, i, x, bed in cues:
        i, x = max(i, 0), x[max(-i, 0):]; x = x[:len(rest) - i]
        if len(x) < w: x = np.pad(x, (0, max(0, min(w, len(rest) - i) - len(x))))
        if len(x) < w: out.append({"sound": name, "at": round(i / SR, 2), "problem": "cut off by the end of the video"}); continue
        e = np.convolve(x * x, np.ones(w), "valid")[::480]; k = min(int(np.argmax(e)) * 480, len(x) - w)
        mine = bands(x[k:k + w]); main = mine > .05 * mine.sum()        # judge it where most of its own energy is
        db = float(10 * np.log10((mine / bands(rest[i + k:i + k + w]))[main].max())) if np.sqrt(e.max() / w) > .003 else -99.
        v = voice[i:i + len(x)]; n = len(x) // w; r = lambda y: np.sqrt((y[:n * w].reshape(n, w) ** 2).mean(1)); talk = r(v) > .05
        over = float((talk & (r(x) > r(v) * .8)).sum() * w / SR)
        out.append({"sound": name, "at": round((i + k) / SR, 2), "stands_out_db": round(db, 1), "bed": bed,
                    "problem": "too quiet to hear, raise gain or move it" if db < -4 and not bed else "covers the narrator, lower gain or move it" if over > .3 else None})
    return out


def get_json(u):
    for n in range(2):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "clipper-studio"}), timeout=30))
        except urllib.error.HTTPError as e:
            wait = e.headers.get("Retry-After") or "20"
            if e.code != 429 or n or not wait.isdigit() or int(wait) > 60: raise SystemExit(f"Openverse said no ({e.code}); use earshot sounds instead or try later")
            time.sleep(int(wait))


def prepare(cues, d):
    """render all earshot sounds at once, so every missing one is reported together"""
    def one(c):
        try: made(c, d)
        except SystemExit as e: return str(e)
    with ThreadPoolExecutor(4) as ex: bad = [x for x in ex.map(one, [c for c in cues if "make" in c]) if x]
    if bad: raise SystemExit("\n\n".join(bad))


if __name__ == "__main__":
    if sys.argv[1:2] == ["make"] and len(sys.argv) == 3: prepare(json.load(open(f"{sys.argv[2]}/video.json")).get("sfx", []), sys.argv[2].rstrip("/"))
    elif sys.argv[1:2] == ["find"] and len(sys.argv) == 3:
        for r in get_json(API + "?" + urllib.parse.urlencode({"q": sys.argv[2], "license": "cc0", "page_size": 15}))["results"]:
            print(r["id"], f"{(r.get('duration') or 0) / 1000:.1f}s", r["title"], [t["name"] for t in (r.get("tags") or [])[:6]])
    elif sys.argv[1:2] == ["get"] and len(sys.argv) == 5:
        d, name, i = sys.argv[2].rstrip("/"), sys.argv[3], sys.argv[4]
        if not re.fullmatch(r"[\w-]+\.mp3", name) or not re.fullmatch(r"[0-9a-f-]{36}", i): raise SystemExit("name must be like storm.mp3 and id must come from find")
        r = get_json(f"{API}{i}/")
        if r["license"] != "cc0": raise SystemExit("not CC0, so not allowed")
        if not r["url"].startswith("https://cdn.freesound.org/"): raise SystemExit("only recordings hosted by Freesound are allowed")
        os.makedirs(f"{d}/sounds", exist_ok=True); b = urllib.request.urlopen(r["url"], timeout=60).read(5_000_001)
        if len(b) > 5_000_000: raise SystemExit("file is over 5 MB, pick a shorter one")
        open(f"{d}/sounds/{name}", "wb").write(b); read(f"{d}/sounds/{name}")
        c = f"{d}/sounds/credits.json"; a = json.load(open(c)) if os.path.exists(c) else {}
        a[name] = {"title": r["title"], "license": r["license"], "source": r["foreign_landing_url"]}; json.dump(a, open(c, "w"), indent=1); print("saved", a[name])
    else: raise SystemExit(__doc__)
