#!/usr/bin/env python3
"""Posting, logging and results for the daily videos. Talks to Buffer (https://developers.buffer.com).

  autopilot.py check                  is it safe to post right now? (off switch, accounts, connection)
  autopilot.py accounts               list the accounts connected in Buffer
  autopilot.py confirm <channelId>..  lock posting to these accounts (only after the owner names them)
  autopilot.py seen "<topic>"         has this topic been used already?
  autopilot.py approve <dir> "<note>" record that the finished video's frames were looked at and facts verified
  autopilot.py measure <dir> <out>    numbers and full-size frames from the finished video, for the inspector (changes nothing in <dir>)
  autopilot.py examples <out>         pictures of the three videos the owner approved, for the inspector to compare with
  autopilot.py inspected <dir>        put the inspector's result in log/inspections (the inspector runs this)
  autopilot.py morning                read-only: did today's run happen, and did yesterday's videos go out?
  autopilot.py post <dir> <1|2|3|4>    schedule one video on TikTok and Instagram in today's slot (never YouTube)
  autopilot.py swap <dir>             put a re-made, re-checked file into posts that are still waiting (same times and words)
  autopilot.py test <dir>             test post: TikTok and Instagram as Buffer drafts
  autopilot.py lastresort <dir> <why>  evening only: allow one repaired but not perfect video (the owner, 31 December 2026)
  autopilot.py skip <topic> <why>     log an idea that cannot be saved by repairs
  autopilot.py results                update links, errors and view counts; retry a failed post once
  autopilot.py report                 what is working (used once a week)
  autopilot.py unschedule             remove everything still waiting in Buffer that this tool scheduled

The API key is added to requests by the cloud environment. It is never read, printed or stored here.
Accounts are stored as fingerprints because this repository is public.
"""
import base64, hashlib, json, os, re, shutil, statistics, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("CLIPPER_ROOT", os.path.dirname(HERE))
DATA = os.environ.get("CLIPPER_DATA", HERE)
API = os.environ.get("BUFFER_API", "https://api.buffer.com"); UP = os.environ.get("BUFFER_UPLOADS", "https://uploads.buffer.com/uploads")
WAIT = float(os.environ.get("CLIPPER_WAIT", "20")); SERVICES = ("youtube", "tiktok", "instagram")
POST_TO = ("tiktok", "instagram")      # the owner, 31 December 2026: "stop trying to post to YouTube". Only the owner can bring it back.
VIDEOS = os.environ.get("CLIPPER_VIDEOS", f"{HERE}/videos")
CONFIG, LOG, LOGMD, INSPECTED = f"{DATA}/config.json", f"{DATA}/log/log.json", f"{DATA}/log/LOG.md", f"{DATA}/log/inspections"
SCORES = ("hook", "picture", "movement", "depth", "story", "sound")
CHECKS = ("length", "lines", "opening words", "pace", "narrator", "pitch", "music", "shots", "text", "facts", "new topic", "viral techniques")
TECHNIQUES = ("odd-opening", "short-captions", "own-sounds", "acting", "turn", "new-often", "object-change", "joke")   # every video; meaning: ../.claude/skills/viral-2d/SKILL.md
TESTS = ("loop", "short")   # only some videos, so the Monday report can compare them


class Stop(Exception): pass
class ApiError(Exception): pass


def load(p): return json.load(open(p))
def save(p, d):
    with open(p + ".tmp", "w") as f: json.dump(d, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)
def now(): return datetime.now(timezone.utc)
def iso(t): return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
def when(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()
def fingerprint(service, cid): return hashlib.sha256(f"{service}:{cid}".encode()).hexdigest()
def topic_key(s): return " ".join(sorted(set(re.findall(r"[a-z0-9]+", s.lower())) - set("the a an of and in to is why how that this for on with".split())))


# ---------- Buffer ----------
def http(url, body, headers):
    h = {"Authorization": "Bearer added-by-environment", "User-Agent": "clipper-studio", **headers}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, h), timeout=180) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise ApiError(f"Buffer answered {e.code}: {e.read()[:300].decode(errors='replace')}")
    except (urllib.error.URLError, OSError, ValueError) as e: raise ApiError(f"could not reach Buffer: {e}")


def gql(q, v=None):
    r = http(API, json.dumps({"query": q, "variables": v or {}}).encode(), {"Content-Type": "application/json"})
    if r.get("errors"): raise ApiError("; ".join(e.get("message", "?") for e in r["errors"]))
    return r["data"]


def channels():
    org = gql("query{account{organizations{id}}}")["account"]["organizations"][0]["id"]
    return org, gql("""query($o:OrganizationId!){channels(input:{organizationId:$o}){id service type name displayName externalLink isDisconnected isLocked isQueuePaused}}""", {"o": org})["channels"]


def upload(org, path):
    b64 = lambda s: base64.b64encode(s.encode()).decode(); data = open(path, "rb").read()
    r = http(UP, data, {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(data)),
                        "Upload-Metadata": f"filename {b64(os.path.basename(path))},organizationId {b64(org)}"})
    if r.get("status") != "ready": raise ApiError(f"upload not ready: {r.get('status')}")
    return r["id"]


POST = "id status text dueAt sentAt externalLink error{message} metricsUpdatedAt metrics{type value unit}"
def find_post(org, cid, text, since):
    """A post with this exact text already in this channel? Pages through everything since `since`."""
    after = None
    while True:
        r = gql("query($i:PostsInput!,$a:String){posts(first:50,after:$a,input:$i){edges{node{id status text dueAt}} pageInfo{hasNextPage endCursor}}}",
                {"a": after, "i": {"organizationId": org, "filter": {"channelIds": [cid], "startDate": iso(since)}}})["posts"]
        for e in r["edges"]:
            if e["node"]["text"].strip() == text.strip(): return e["node"]
        if not r["pageInfo"]["hasNextPage"]: return None
        after = r["pageInfo"]["endCursor"]


def create(inp):
    r = gql("mutation($i:CreatePostInput!){createPost(input:$i){... on PostActionSuccess{post{id dueAt status}} ... on MutationError{message}}}", {"i": inp})["createPost"]
    if not r.get("post"): raise ApiError(r.get("message", "post was refused"))
    return r["post"]


# ---------- safety ----------
def paused():
    if os.path.exists(f"{ROOT}/PAUSE"): return True
    # also look at the newest main branch, in case PAUSE was added from the phone during this run
    for i in range(3):
        if not subprocess.run(["git", "-C", ROOT, "fetch", "-q", "origin", "main"], capture_output=True).returncode: break
        time.sleep(WAIT / 4)
    else: raise Stop("could not check GitHub for the PAUSE file, so nothing is posted")
    return bool(subprocess.run(["git", "-C", ROOT, "ls-tree", "--name-only", "FETCH_HEAD", "PAUSE"], capture_output=True, text=True).stdout.strip())


def confirmed():
    """Channels the owner has approved, by service. Refuses if anything is off."""
    cfg = load(CONFIG); org, chans = channels(); out = {}
    for s in POST_TO:
        want = cfg["accounts"].get(s)
        if not want: raise Stop(f"no {s} account has been confirmed by the owner yet")
        c = next((c for c in chans if c["service"] == s and fingerprint(s, c["id"]) == want), None)
        if not c: raise Stop(f"the {s} account connected in Buffer is not the one the owner confirmed")
        out[s] = c
    return org, out


def account_problem(c):
    if c["isDisconnected"]: return "Buffer has been logged out of this account; reconnect it in Buffer under Settings > Channels"
    if c["isLocked"]: return "this account is locked in Buffer"
    if c["isQueuePaused"]: return "the queue for this account is paused in Buffer"
    if c["service"] == "instagram" and c["type"] == "profile": return "Instagram must be a Creator or Business account for automatic posting"


# ---------- one video ----------
def read_post(d):
    p = load(f"{d}/post.json"); bad = []
    def need(ok, m):
        if not ok: bad.append(m)
    for k in ("topic", "title", "format", "hook", "look"): need(p.get(k), f"missing {k}")
    fic = p.get("fiction") is True
    need(len(p.get("trend_sources", [])) >= 1 and (fic or len(p.get("fact_sources", [])) >= 2), "needs 1 trend source and 2 fact sources (made-up stories: set fiction true)")
    need(all(re.match(r"https?://", u) for u in p.get("trend_sources", []) + p.get("fact_sources", [])), "sources must be links")
    yt, tt, ig = p.get("youtube", {}), p.get("tiktok", {}), p.get("instagram", {}); texts = {"youtube": yt.get("description", ""), "tiktok": tt.get("caption", ""), "instagram": ig.get("caption", "")}
    need(0 < len(yt.get("title", "")) <= 100, "YouTube title must be 1-100 characters"); need(not re.search(r"[<>]", yt.get("title", "") + texts["youtube"]), "YouTube text cannot contain < or >")
    for s, t in texts.items():
        need(20 <= len(t) <= {"youtube": 4900}.get(s, 2100), f"{s} caption length"); need(len(re.findall(r"#\w+", t)) <= 5, f"{s} has more than 5 hashtags")
    if fic: need(all(re.search(r"\bfiction(al)?\b", t, re.I) for t in texts.values()), "a made-up story must say fiction in all three captions")
    need(p.get("style") in ("atlas", "vox", "mix"), "style must be atlas, vox or mix (both together); the owner paused toon")
    need(len(set(texts.values())) == 3, "each platform needs its own caption")
    if os.path.basename(d.rstrip("/"))[:10] > "2026-12-30":                     # videos made before the viral-2d skill have no list
        q = p.get("techniques"); q = q if isinstance(q, list) else []; lack = [k for k in TECHNIQUES if k not in q]; odd = [str(k) for k in q if k not in TECHNIQUES + TESTS]
        need(not lack, "techniques is missing " + ", ".join(lack) + " (viral-2d skill: every video has all eight)"); need(not odd, "unknown techniques: " + ", ".join(odd))
    if bad: raise Stop("post.json: " + "; ".join(bad))
    return p, texts


def ready(d):
    f = f"{d}/build/final.mp4"; h = sha(f); qa = load(f"{d}/build/qa.json"); ap = f"{d}/build/approved.json"
    if not qa.get("pass") or qa.get("sha256") != h: raise Stop("this exact video file has not passed qa.py")
    if not os.path.exists(ap) or load(ap)["sha256"] != h: raise Stop("this exact video file has not been looked at and approved")
    x = inspection(d, h)
    if x["verdict"] != "PASS" and not last_resort(d, h): raise Stop("the independent inspector did not pass this video: " + "; ".join(str(p.get("problem")) for p in x["problems"])[:600])
    return f, h


# ---------- last resort (the owner, 31 December 2026: post a less than perfect video only when it cannot be repaired in time) ----------
EVENING = 18                                                                    # not before 6 PM in the owner's time zone
MUST = ("facts", "length", "narrator", "music", "new topic")                    # never waived, whatever the hour


def last_resort_ok(d, h):
    """Only small faults may go out, only in the evening, only after at least two inspections of this video, and only a file that passed qa.py."""
    qa = load(f"{d}/build/qa.json"); x = inspection(d, h); t = datetime.now(ZoneInfo(load(CONFIG)["timezone"])); vid = os.path.basename(d.rstrip("/"))
    if not qa.get("pass") or qa.get("sha256") != h: raise Stop("last resort: this exact video file has not passed qa.py")
    if t.hour < EVENING: raise Stop("last resort: not before 6 PM; keep repairing the video")
    wrong = [k for k in MUST if not x["checks"][k]["ok"]]
    if wrong: raise Stop("last resort: never with a fault in " + ", ".join(wrong) + "; repair it")
    low = [k for k in SCORES if x["scores"][k]["score"] < 3]
    if low: raise Stop("last resort: the inspector scored it below 3 for " + ", ".join(low) + "; repair it")
    seen = set()
    for n in sorted(os.listdir(INSPECTED)) if os.path.isdir(INSPECTED) else []: seen |= set(re.findall(rf"<!-- {re.escape(vid)} (\w+) (?:PASS|FAIL) -->", open(f"{INSPECTED}/{n}").read()))
    if len(seen | {h[:12]}) < 2: raise Stop("last resort: this video has been inspected only once; repair it and inspect it again")


def last_resort(d, h):
    p = f"{d}/build/lastresort.json"
    if not os.path.exists(p) or load(p).get("sha256") != h: return False
    last_resort_ok(d, h); return True


# ---------- the independent inspector (.claude/agents/video-inspector.md) ----------
def inspection(d, h):
    """The inspector's result for exactly this file. Refuses a missing, incomplete, stale or contradictory one. Only the inspector may write it."""
    p = f"{d}/build/inspection.json"
    if not os.path.exists(p): raise Stop("this video has not been checked by the independent inspector")
    try: x = load(p)
    except ValueError: raise Stop("the inspection file cannot be read; use a new inspector")
    if not isinstance(x, dict) or x.get("sha256") != h: raise Stop("the inspection is for a different video file; use a new inspector")
    sc, pr, ok = x.get("scores"), x.get("problems"), lambda v, *k: isinstance(v, dict) and all(str(v.get(q) if v.get(q) is not None else "").strip() for q in k)
    if x.get("verdict") not in ("PASS", "FAIL") or not isinstance(pr, list) or not all(ok(q, "time", "problem", "rule", "fix") for q in pr) or not ok(x.get("weakest"), "time", "saw"): raise Stop("the inspection is incomplete: it needs a verdict, a list of problems and the weakest moment")
    if not isinstance(sc, dict) or not all(ok(sc.get(k), "score", "time", "saw") and type(sc[k]["score"]) in (int, float) and 1 <= sc[k]["score"] <= 5 for k in SCORES): raise Stop("the inspection is incomplete: it needs six scores from 1 to 5, each with a time and what was seen")
    ck = x.get("checks")
    if not isinstance(ck, dict) or not all(ok(ck.get(k), "found", "rule") and type(ck[k].get("ok")) is bool for k in CHECKS): raise Stop("the inspection is incomplete: every one of these needs found, rule and ok (true or false): " + ", ".join(CHECKS) + ". \"viral techniques\" is explained in .claude/skills/viral-2d/SKILL.md, under For the inspector")
    if x["verdict"] == "PASS" and not all(ck[k]["ok"] for k in CHECKS): raise Stop("the inspection contradicts itself: a PASS cannot have a check that is not ok")
    if x["verdict"] == "PASS" and (pr or min(sc[k]["score"] for k in SCORES) < 4): raise Stop("the inspection contradicts itself: a PASS cannot have problems or a score below 4")
    if x["verdict"] == "FAIL" and not pr: raise Stop("the inspection is incomplete: a FAIL must list its problems")
    return x


def clean(t):
    """The log is public: no handles, addresses, links or table breaks."""
    return re.sub(r"\s+", " ", re.sub(r"https?://\S+|\S+@\S+|@\w+", "", str(t)).replace("|", "/")).strip()


def record(d):
    """Add this inspection to the day's public log, once per video file and verdict."""
    d = d.rstrip("/"); vid = os.path.basename(d); h = sha(f"{d}/build/final.mp4"); x = inspection(d, h); m = x.get("measured") or {}
    day = datetime.now(ZoneInfo(load(CONFIG)["timezone"])).date().isoformat(); p = f"{INSPECTED}/{day}.md"; os.makedirs(INSPECTED, exist_ok=True)
    old = open(p).read() if os.path.exists(p) else f"# Inspections {day}\n"; tag = f"<!-- {vid} {h[:12]} {x['verdict']} -->"
    if tag in old: return x
    w = x["weakest"]; out = [f"\n## {vid}: {x['verdict']}", tag, "Scores: " + ", ".join(f"{k} {x['scores'][k]['score']:g}" for k in SCORES), f"Weakest moment: {clean(w['time'])}, {clean(w['saw'])}"]
    out += [f"{i}. {clean(q['time'])}: {clean(q['problem'])} (rule: {clean(q['rule'])}) Fix: {clean(q['fix'])}" for i, q in enumerate(x["problems"], 1)]
    if m.get("narrator") and m.get("pitch_hz"): out.append(f"Narrator: {clean(m['narrator'])}, pitch {m['pitch_hz']} Hz, pace {m.get('words_per_second')} words a second")
    open(p, "w").write(old + "\n".join(out) + "\n"); return x


def narrators():
    """{narrator: [(video, pitch, pace)]} from every saved inspection, oldest first."""
    out = {}
    for f in sorted(os.listdir(INSPECTED)) if os.path.isdir(INSPECTED) else []:
        vid = None
        for l in open(f"{INSPECTED}/{f}"):
            if l.startswith("## "): vid = l[3:].split(":")[0].strip()
            m = re.match(r"Narrator: (\S+), pitch ([\d.]+) Hz, pace ([\d.]+)", l)
            if m and vid: out.setdefault(m[1], {})[vid] = (float(m[2]), float(m[3]))
    return {k: [(i, *v) for i, v in x.items()] for k, x in out.items()}


def measure(d, out):
    """Measure the finished file and save frames from it. Only facts: which numbers are allowed is written in DAILY.md, not here."""
    import numpy as np
    from scipy.signal import fftconvolve, stft
    d = d.rstrip("/"); b, vid, f = f"{d}/build", os.path.basename(d), f"{d}/build/final.mp4"; os.makedirs(out, exist_ok=True); vj, tl = load(f"{d}/video.json"), load(f"{b}/timeline.json"); L = tl["lines"]; SR = 16000
    ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, capture_output=True).stdout
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True, check=True).stdout)
    n = [len(l["words"]) for l in L]; talk = L[-1]["end"] - L[0]["start"]; who = tl.get("voice") or vj.get("voice")
    r = {"video": vid, "sha256": sha(f), "seconds": round(dur, 1), "lines": len(L), "hook": L[0]["text"], "hook_words": n[0], "words": sum(n), "words_per_second": round(sum(n) / talk, 2), "pace_note": "words in the captions, from the first word to the last, pauses included",
         "script": [{"line": i + 1, "start": l["start"], "end": l["end"], "text": l["text"]} for i, l in enumerate(L)], "narrator": who}
    all_ = load(LOG)["videos"]; k = next((i for i, v in enumerate(all_) if v["id"] == vid), len(all_)); prev = [v for v in all_[:k] if str(v.get("voice")).startswith("gemini:")]; r["narrator_of_previous_logged_video"] = {"id": prev[-1]["id"], "voice": prev[-1]["voice"]} if prev else None
    # sound of the finished file, and the same sound with the narrator taken out
    a = np.frombuffer(ff("-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"), np.float32).astype(float); v = np.frombuffer(ff("-i", f"{b}/voice16.wav", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"), np.float32).astype(float)
    m = min(len(a), len(v)); a, v = a[:m], v[:m]; c = fftconvolve(a, v[::-1]); lag = int(np.argmax(c[m - 1 - 1600:m + 1600])) - 1600; v = np.roll(v, lag)
    w = SR // 5; g = np.array([np.dot(a[i:i + w], v[i:i + w]) / (np.dot(v[i:i + w], v[i:i + w]) + 1e-6) for i in range(0, m, w)]); loud = np.array([np.sqrt(np.mean(v[i:i + w] ** 2)) for i in range(0, m, w)]) > .02
    gain = np.interp(np.arange(m), (np.flatnonzero(loud) + .5) * w, g[loud]) if loud.any() else np.ones(m); rest = a - v * gain
    said = np.concatenate([a[int(l["start"] * SR):int(l["end"] * SR)] for l in L]); vs = np.concatenate([v[int(l["start"] * SR):int(l["end"] * SR)] for l in L]); r["voice_track_found_in_finished_file"] = round(float(np.corrcoef(said, vs)[0, 1]), 2)
    # pitch: median of the voiced moments
    F, H, p = 800, 320, []
    for i in range(0, m - F, H):
        x = v[i:i + F] - v[i:i + F].mean()
        if np.sqrt(np.mean(x ** 2)) < .02: continue
        q = np.fft.irfft(np.abs(np.fft.rfft(x * np.hanning(F), 2048)) ** 2)[:SR // 60]; k = SR // 300 + int(np.argmax(q[SR // 300:]))
        if q[k] > .45 * q[0]: p.append(SR / k)
    r["pitch_hz"] = round(float(np.median(p)), 1) if p else None; past = [x for x in narrators().get(who, []) if x[0] != vid]
    r["this_narrator_before"] = {"videos": len(past), "typical_pitch_hz": round(statistics.median(x[1] for x in past), 1), "pitch_range_hz": [min(x[1] for x in past), max(x[1] for x in past)], "typical_words_per_second": round(statistics.median(x[2] for x in past), 2), "pitch_difference_percent": round(100 * (r["pitch_hz"] / statistics.median(x[1] for x in past) - 1), 1)} if past and p else "no earlier measurements"
    # music: with the narrator taken out, does something repeat in time, or never go quiet?
    tot = np.sqrt(np.mean(a ** 2)); S = np.log(np.abs(stft(rest, SR, nperseg=512, noverlap=352)[2]) / tot + 1e-3); fl = np.clip(np.diff(S, axis=1), 0, None).mean(0); fl -= fl.mean()
    q = np.correlate(fl, fl, "full")[len(fl) - 1:]; q = q / (q[0] + 1e-9) * len(fl) / (len(fl) - np.arange(len(fl))); hop = lambda x: int(round(x * 100)); span = min(12, m / SR * .6)
    beat, T = max((float(np.mean([q[hop(k * x) - 1:hop(k * x) + 2].max() for k in range(1, int(span / x))])), float(x)) for x in np.arange(.3, 1, .0025))
    lv = 20 * np.log10(np.array([np.sqrt(np.mean(rest[i:i + w] ** 2)) for i in range(0, m - w, w)]) / tot + 1e-6)
    r["music"] = {"setting_in_video.json": vj.get("music", "none written"), "steady_beat_strength": round(beat, 3), "beat_every_seconds": round(T, 2) if beat > .1 else None, "quietest_moments_without_narrator_db": round(float(np.percentile(lv, 10)), 1),
                  "note": "Measured on this channel: videos with a drum beat score a strength of 0.2 or more, videos without music under 0.05. Soft tunes have little beat but never go quiet: about -10 to -22 dB with music, below -40 dB with voice and effects only. A place sound (wind, sea) through the whole video can also raise the second number."}
    # picture: cuts, and how often something clearly changes
    px = np.frombuffer(ff("-i", f, "-vf", "fps=30,scale=54:96,format=gray", "-f", "rawvideo", "-"), np.uint8).reshape(-1, 96, 54).astype(float); df = np.abs(np.diff(px, axis=0)).mean((1, 2)); med = np.array([np.median(np.r_[df[max(0, i - 6):max(0, i - 1)], df[i + 2:i + 7], 0]) for i in range(len(df))])
    hist = np.array([np.histogram(x, 32, (0, 256))[0] for x in px]) / px[0].size; hd = np.array([np.abs(hist[min(i + 4, len(hist) - 1)] - hist[max(i - 3, 0)]).sum() for i in range(len(df))]); cuts = []
    for i in np.flatnonzero((df > 14) & (df > 2.2 * med) & (hd > .35)):
        if not cuts or i / 30 - cuts[-1] > .5: cuts.append(round((i + 1) / 30, 2))
    r["shots"] = len(cuts) + 1; r["cuts_at"] = cuts; r["shots_note"] = "estimate: confirm by looking, a whip move or a flash can hide or imitate a cut"; still = [round(i / 30, 1) for i in range(0, len(df) - 45, 15) if df[i:i + 45].max() < .25]; r["almost_no_movement_at"] = still
    # pictures to look at, all from the finished file
    def frame(t, name): ff("-ss", f"{max(0, min(t, dur - .06)):.3f}", "-i", f, "-frames:v", "1", "-q:v", "2", f"{out}/{name}"); return f"{out}/{name}"
    r["frames"] = [frame(t, f"start_{t}s.jpg") for t in (0, 1, 2, 3)] + [frame((l["start"] + l["end"]) / 2, f"line{i + 1:02d}_{(l['start'] + l['end']) / 2:05.2f}s.jpg") for i, l in enumerate(L)]
    for k, (y, hh) in {"captions": (1350, 200), "labels": (170, 420)}.items():      # every half second, so no text is missed
        ff("-i", f, "-vf", f"fps=2,crop=1080:{hh}:0:{y},scale=540:-1,tile=3x{int(dur * 2 // 3) + 1 if k == 'captions' else 10}:padding=6:color=magenta", f"{out}/{k}_%d.jpg")
    r["text_strips"] = sorted(f"{out}/{x}" for x in os.listdir(out) if x.startswith(("captions_", "labels_"))); r["text_strips_note"] = "read left to right, one picture every 0.5 s, full width of the screen; captions = y 1350-1550, labels = y 170-590"
    save(f"{out}/measured.json", r); print(json.dumps(r, indent=1, ensure_ascii=False)); return 0


def examples(out):
    """Draw the owner's approved examples as strips. Works on a copy; uses the free offline voice only for their word times."""
    out = os.path.abspath(out); os.makedirs(out, exist_ok=True); w = f"{out}/copy"
    for name, src, ts in (("sample-hannibal", "videos", "0.3,1,2.2,4,8,12,16,19,22,25,28,30"), ("sample-vox", "videos", "0.3,1,2,3.5,5,6.5,8,9.5,11,12.5,14,15.5"), ("chicago-acting", "samples", "0.3,1.3,2.2,2.6,3.2,3.35,5,8,11.65,12,14,15.75")):
        if os.path.exists(f"{out}/{name}.jpg"): print(f"{out}/{name}.jpg"); continue
        d = f"{w}/{src}/{name}"; os.makedirs(f"{d}/build", exist_ok=True)
        for x in ("lib", "node_modules"):
            if not os.path.exists(f"{w}/{x}"): os.symlink(f"{HERE}/{x}", f"{w}/{x}")
        for x in ("scene.js", "video.json"):
            if os.path.exists(f"{HERE}/{src}/{name}/{x}"): shutil.copy(f"{HERE}/{src}/{name}/{x}", d)
        if os.path.exists(f"{d}/video.json"): subprocess.run([sys.executable, f"{HERE}/lib/audio.py", d], check=True, capture_output=True, cwd=w)
        else:
            L = [("They lifted Chicago off the ground, with people still inside.", .12, 4.0), ("Under one row of shops, 600 men turned 6,000 giant screws. Up went 35,000 tons, almost five feet, in about five days.", 4.27, 14.6), ("And the shops stayed open.", 14.8, 16.1)]; tl = []
            for t, a, z in L: ws = t.split(); q = (z - a) / len(ws); tl.append({"text": t, "start": a, "end": z, "words": [{"w": x, "s": a + i * q, "e": a + (i + 1) * q} for i, x in enumerate(ws)]})
            save(f"{d}/build/timeline.json", {"duration": 17.3, "lines": tl})
        subprocess.run(["node", f"{HERE}/lib/render.mjs", d, "--still", ts], check=True, capture_output=True, cwd=w)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-pattern_type", "glob", "-i", f"{d}/build/still_*.jpg", "-vf", "scale=360:-1,tile=6x2:padding=6", "-frames:v", "1", f"{out}/{name}.jpg"], check=True); print(f"{out}/{name}.jpg")
    return 0


def morning():
    """One line for the morning safety check. Reads files only: no Buffer, no changes."""
    if os.path.exists(f"{ROOT}/PAUSE"): print("QUIET: PAUSE is on"); return 0
    cfg, log = load(CONFIG), load(LOG); t = datetime.now(ZoneInfo(cfg["timezone"])).date(); of = lambda day: [v for v in log["videos"] if v["date"] == day.isoformat() and v["mode"] == "live" and not cancelled(v)]
    names, bad = {"tiktok": "TikTok", "instagram": "Instagram"}, []; today, want = of(t), len(cfg["slots"])
    if not today: bad.append("today's videos were not made")
    elif len(today) < want: bad.append(f"only {len(today)} of today's {want} videos are ready")
    for v in today:
        if v.get("inspection") not in ("PASS", "LAST RESORT"): bad.append(f"\"{v['title']}\" has no inspector PASS")
        for s, nm in names.items():
            if v["posts"].get(s, {}).get("status") not in ("scheduled", "sending", "sent"): bad.append(f"\"{v['title']}\" is not scheduled on {nm}")
    y = of(t - timedelta(days=1))
    if not y: bad.append("no videos are logged for yesterday")
    for v in y:
        for s, nm in names.items():
            if today and v["posts"].get(s, {}).get("status") != "sent": bad.append(f"yesterday's \"{v['title']}\" did not go out on {nm}")
    print("PROBLEM: " + "; ".join(bad) if bad else "OK"); return 2 if bad else 0


def cancelled(v):
    """Every post of this video was taken back before it went out, so its slot is free again."""
    x = [p for p in v["posts"].values() if p.get("id")]; return bool(x) and all(p.get("status") == "cancelled" for p in x)


def narrator(d):
    f = f"{d}/build/timeline.json"; return load(f).get("voice") if os.path.exists(f) else None


def inputs(service, cid, p, texts, asset, due, mode):
    v = {"id": asset, "metadata": {"title": p["youtube"]["title"]}}
    if service != "youtube": v["metadata"]["thumbnailOffset"] = int(p.get("cover_ms", 1500))
    meta = {"youtube": {"title": p["youtube"]["title"], "categoryId": "27", "privacy": "private" if mode == "test" else "public", "madeForKids": False, "isAiGenerated": True, "type": "short"},
            "tiktok": {"isAiGenerated": True}, "instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}[service]
    i = {"channelId": cid, "text": texts[service], "schedulingType": "automatic", "mode": "customScheduled", "dueAt": iso(due), "assets": [{"video": v}], "metadata": {service: meta}}
    if mode == "test" and service != "youtube": i["saveToDraft"] = True
    return i


def error(log, video, service, msg, plain): log["errors"].append({"at": iso(now()), "video": video, "platform": service, "error": str(msg)[:400], "plain": plain}); print(f"PROBLEM {service}: {plain} ({str(msg)[:200]})")


def slot(n):
    cfg = load(CONFIG); tz = ZoneInfo(cfg["timezone"]); t = datetime.now(tz); h, m = map(int, cfg["slots"][n - 1].split(":"))
    due = t.replace(hour=h, minute=m, second=0, microsecond=0) + timedelta(minutes=int(hashlib.sha256(f"{t.date()}{n}".encode()).hexdigest(), 16) % 13)
    if due < t + timedelta(minutes=10): raise Stop(f"slot {n} has already passed today; not posting late")
    return due


def publish(d, mode, n=None):
    d = d.rstrip("/"); vid = os.path.basename(d); cfg = load(CONFIG)
    if paused(): raise Stop("PAUSE is on, so nothing is posted")
    if mode == "live" and not cfg["live"]: raise Stop("the owner has not said go live yet; only test posts are allowed")
    p, texts = read_post(d); f, h = ready(d); log = load(LOG); due = slot(n) if mode == "live" else now() + timedelta(minutes=5)
    rec = next((v for v in log["videos"] if v["id"] == vid), None)
    for v in log["videos"]:
        if v is rec: continue
        if v.get("sha256") == h: raise Stop(f"this video file was already used as {v['id']}")
        if topic_key(v["topic"]) == topic_key(p["topic"]): raise Stop(f"topic already used in {v['id']}")
    if rec and rec["mode"] != mode: raise Stop(f"{vid} was already used for a {rec['mode']} post; never post the same video twice")
    if mode == "live" and not rec:
        today = datetime.now(ZoneInfo(cfg["timezone"])).date().isoformat(); same = [v for v in log["videos"] if v["mode"] == "live" and v["date"] == today and not cancelled(v)]
        if len(same) >= len(cfg["slots"]): raise Stop(f"{len(same)} videos are already scheduled for today")
        if any(v.get("slot") == n for v in same): raise Stop(f"slot {n} is already taken today")
    org, ch = confirmed()
    record(d)
    if not rec:
        rec = {"id": vid, "inspection": "PASS" if inspection(d, h)["verdict"] == "PASS" else "LAST RESORT", "date": datetime.now(ZoneInfo(cfg["timezone"])).date().isoformat(), "mode": mode, "slot": n, "sha256": h, "seconds": load(f"{d}/build/qa.json").get("seconds"), "voice": narrator(d),
               **{k: p[k] for k in ("topic", "title", "style", "format", "hook", "look", "trend_sources", "fact_sources")}, "techniques": p.get("techniques", []), "posts": {}}; log["videos"].append(rec)
    save(LOG, log); asset = rec.get("asset")
    for s in POST_TO:
        if rec["posts"].get(s, {}).get("id"): print(f"{s}: already done, skipping"); continue
        why = account_problem(ch[s])
        if why: rec["posts"][s] = {"status": "error"}; error(log, vid, s, why, f"{s} was skipped: {why}."); save(LOG, log); continue
        for attempt in (1, 2):
            try:
                old = find_post(org, ch[s]["id"], texts[s], now() - timedelta(days=60))      # covers a reply that got lost
                if not old:
                    asset = asset or upload(org, f); rec["asset"] = asset
                    old = create(inputs(s, ch[s]["id"], p, texts, asset, due, mode))
                rec["posts"][s] = {"id": old["id"], "due": old.get("dueAt") or iso(due), "status": old.get("status", "scheduled"), "tries": 1}
                print(f"{s}: {rec['posts'][s]['status']} for {when(rec['posts'][s]['due']).astimezone(ZoneInfo(cfg['timezone'])):%a %-I:%M %p}"); break
            except ApiError as e:
                if attempt == 1: print(f"{s}: first try failed ({e}); trying once more"); time.sleep(WAIT); continue
                rec["posts"][s] = {"status": "error"}; error(log, vid, s, e, f"{s} did not accept \"{p['title']}\" after two tries.")
        save(LOG, log)
    render(log)
    return 0 if all(rec["posts"].get(s, {}).get("id") for s in POST_TO) else 2


def swap(d):
    """Replace the video file inside posts that are still waiting. Edits them in place: no second post, no lost slot."""
    d = d.rstrip("/"); vid = os.path.basename(d); cfg = load(CONFIG)
    if paused(): raise Stop("PAUSE is on, so nothing is changed")
    if not cfg["live"]: raise Stop("the owner has not said go live yet")
    p, texts = read_post(d); f, h = ready(d); log = load(LOG); rec = next((v for v in log["videos"] if v["id"] == vid and v["mode"] == "live"), None)
    if not rec: raise Stop(f"{vid} has not been scheduled, so there is nothing to swap")
    if any(v is not rec and v.get("sha256") == h for v in log["videos"]): raise Stop("this video file was already used")
    org, ch = confirmed(); asset, bad, done = None, 0, 0
    for s in POST_TO:
        x = rec["posts"].get(s, {})
        if not x.get("id"): continue
        try:
            live = gql("query($i:PostInput!){post(input:$i){id status dueAt text}}", {"i": {"id": x["id"]}})["post"]
            if live["status"] != "scheduled" or when(live["dueAt"]) < now() + timedelta(minutes=5): print(f"{s}: too late to change, left alone"); bad += 1; continue
            asset = asset or upload(org, f); i = inputs(s, ch[s]["id"], p, texts, asset, when(live["dueAt"]), "live")
            r = gql("mutation($i:EditPostInput!){editPost(input:$i){__typename ... on PostActionSuccess{post{id dueAt status}} ... on MutationError{message}}}", {"i": {"id": x["id"], **{k: i[k] for k in ("assets", "metadata", "text")}}})["editPost"]
            if not r.get("post"): raise ApiError(r.get("message", "the change was refused"))
            x.update(due=r["post"]["dueAt"], status=r["post"]["status"]); done += 1; print(f"{s}: new file in place, {x['status']} for {when(x['due']).astimezone(ZoneInfo(cfg['timezone'])):%a %-I:%M %p}")
        except ApiError as e: bad += 1; error(log, vid, s, e, f"{s} kept the earlier version of \"{p['title']}\".")
    record(d)
    if done: rec.update(sha256=h, inspection="PASS" if inspection(d, h)["verdict"] == "PASS" else "LAST RESORT", asset=asset, voice=narrator(d), seconds=load(f"{d}/build/qa.json").get("seconds"))
    save(LOG, log); render(log); return 2 if bad else 0


# ---------- results ----------
def read_posts(ids, size=20):
    """{id: post, or the ApiError it gave}. Many posts per request: Buffer allows 150 requests per 15 minutes and 3,000 a month, and posting needs them too."""
    out = {}
    for i in range(0, len(ids), size):
        part = ids[i:i + size]; k = range(len(part))
        q = "query(" + ",".join(f"$i{n}:PostInput!" for n in k) + "){" + " ".join(f"p{n}:post(input:$i{n}){{{POST}}}" for n in k) + "}"
        try: got = gql(q, {f"i{n}": {"id": part[n]} for n in k}); out.update({part[n]: got[f"p{n}"] for n in k})
        except ApiError as e:
            if "answered 429" in str(e): out.update({x: e for x in ids[i:]}); break      # the limit is reached: stop asking
            if len(part) == 1: out[part[0]] = e
            else: out.update(read_posts(part, max(1, size // 4)))      # one bad post must not hide the others
    return out


def results():
    log = load(LOG); org = ch = None; cfg = load(CONFIG); due = lambda v, x: bool(x.get("id")) and x.get("status") != "cancelled" and not (v["mode"] == "test" and x.get("status") == "draft") and timedelta(0) <= now() - when(x["due"]) <= timedelta(days=35)
    got = read_posts([x["id"] for v in log["videos"] for x in v["posts"].values() if due(v, x)]); full = [e for e in got.values() if isinstance(e, ApiError) and "answered 429" in str(e)]
    if full: error(log, "results", "buffer", full[0], "Buffer's request limit was reached, so some results are from an earlier day.")
    for v in log["videos"]:
        for s, x in v["posts"].items():
            r = got.get(x.get("id"))
            if not r or r in full: continue
            if isinstance(r, ApiError): error(log, v["id"], s, r, f"Could not read the results for {s}."); continue
            x["status"] = r["status"]
            if r.get("externalLink"): x["link"] = re.sub(r"/@[^/]+/", "/@/", r["externalLink"])      # the repo is public: no account names
            if r.get("metrics"): x["metrics"] = {m["type"]: m["value"] for m in r["metrics"]}; x["metrics_at"] = r.get("metricsUpdatedAt")
            if r["status"] == "error" and not x.get("reported"):
                msg = (r.get("error") or {}).get("message", "unknown reason"); x["reported"] = True
                if s in POST_TO and x["tries"] < 2 and cfg["live"] and v["mode"] == "live" and not paused():
                    try:
                        if not ch: org, ch = confirmed()
                        why = account_problem(ch[s])
                        if why: raise ApiError(why)
                        p, texts = read_post(f"{VIDEOS}/{v['id']}"); new = create(inputs(s, ch[s]["id"], p, texts, v["asset"], now() + timedelta(minutes=30), "live"))
                        x.update(id=new["id"], due=new["dueAt"], status="scheduled", tries=2, reported=False); error(log, v["id"], s, msg, f"{s} failed to publish \"{v['title']}\", so it is being tried one more time."); continue
                    except (ApiError, Stop, OSError) as e: msg += f"; retry: {e}"
                error(log, v["id"], s, msg, f"{s} did not publish \"{v['title']}\": {msg}")
        save(LOG, log)
    render(log); print("results updated")


def report():
    vids = [v for v in load(LOG)["videos"] if v["mode"] == "live"]; rows = []
    for s in SERVICES:
        seen = [(v, v["posts"][s]["metrics"]) for v in vids if v["posts"].get(s, {}).get("metrics") and now() - when(v["posts"][s]["due"]) > timedelta(hours=48)]
        views = [m.get("views", 0) for _, m in seen]; mid = statistics.median(views) if views else 0
        for v, m in seen: rows.append({"v": v, "s": s, "x": m.get("views", 0) / mid if mid else 0, "views": m.get("views", 0), "watch": m.get("averageTimeWatched", 0) / v["seconds"] if v.get("seconds") and m.get("averageTimeWatched") else None})
    if len({r["v"]["id"] for r in rows}) < 6: print("Fewer than 6 videos have 48 hours of numbers. Too early to change anything."); return
    print("1.0 = a typical video for that platform. Watch = share of the video watched (TikTok and Instagram only).")
    has = lambda k: lambda v: ("with" if k in v["techniques"] else "without") if v.get("techniques") else None   # only videos made with the viral-2d skill
    for key, of in [(k, lambda v, k=k: str(v.get(k))) for k in ("style", "format", "hook", "look", "slot")] + [(f"test: {k}", has(k)) for k in TESTS]:
        g = {}
        for r in rows:
            if of(r["v"]) is not None: g.setdefault(of(r["v"]), []).append(r)
        if not g: continue
        print(f"\n{key}")
        for k, rs in sorted(g.items(), key=lambda kv: -statistics.mean(r["x"] for r in kv[1])):
            w = [r["watch"] for r in rs if r["watch"]]; print(f"  {k}: {statistics.mean(r['x'] for r in rs):.2f}  watch {f'{statistics.mean(w):.0%}' if w else 'n/a'}  ({len({r['v']['id'] for r in rs})} videos)")
    tot = {}
    for r in rows: tot.setdefault(r["v"]["id"], [r["v"]["title"], 0]); tot[r["v"]["id"]][1] += r["views"]
    o = sorted(tot.values(), key=lambda t: -t[1]); print("\nbest:", o[:5]); print("worst:", o[-5:])


def unschedule():
    log = load(LOG); n = 0
    for v in log["videos"]:
        for s, x in v["posts"].items():
            if x.get("id") and x.get("status") == "scheduled" and when(x["due"]) > now():
                r = gql("mutation($i:DeletePostInput!){deletePost(input:$i){... on DeletePostSuccess{id} ... on MutationError{message}}}", {"i": {"id": x["id"]}})["deletePost"]
                if r.get("id"): x.update(status="cancelled"); n += 1
                else: error(log, v["id"], s, r.get("message"), f"Could not cancel the waiting {s} post.")
    save(LOG, log); render(log); print(f"{n} waiting posts cancelled")


def render(log):
    out = ["# Daily video log", "", "| Date | Video | YouTube | TikTok | Instagram |", "|---|---|---|---|---|"]
    def cell(x):
        if not x: return "-"
        n = x.get("metrics", {}).get("views"); t = x.get("status", "?") + (f", {int(n):,} views" if n else "")
        return f"[{t}]({x['link']})" if x.get("link") else t
    for v in reversed(log["videos"]): out.append(f"| {v['date']} | {v['title'].replace('|', '/')}{' (test)' if v['mode'] == 'test' else ''}{' (skipped: ' + v['why'] + ')' if v['mode'] == 'skipped' else ''} | " + " | ".join(cell(v["posts"].get(s)) for s in SERVICES) + " |")
    out += ["", "## Problems", ""] + ([f"- {e['at'][:16].replace('T', ' ')} UTC: {e['plain']}" for e in reversed(log["errors"][-100:])] or ["None."])
    out += ["", "## Sources", ""] + [f"- **{v['title']}**: ideas from {', '.join(v['trend_sources']) or '-'}; facts from {', '.join(v['fact_sources']) or '-'}" for v in reversed(log["videos"])]
    open(LOGMD, "w").write("\n".join(out) + "\n")


def main(a):
    cmd = a[0] if a else "help"
    if cmd == "check":
        if paused(): raise Stop("PAUSE is on, so nothing is posted")
        _, ch = confirmed(); bad = {s: w for s, c in ch.items() if (w := account_problem(c))}
        for s, w in bad.items(): print(f"PROBLEM {s}: {w}")
        print("live" if load(CONFIG)["live"] else "test mode: not live yet"); return 2 if bad else 0
    if cmd == "accounts":
        cfg = load(CONFIG)
        for c in channels()[1]: print(f"{c['service']}: @{c['name']} ({c.get('displayName')}) type={c['type']} id={c['id']} {'CONFIRMED' if cfg['accounts'].get(c['service']) == fingerprint(c['service'], c['id']) else 'not confirmed'} {account_problem(c) or 'ok'}")
    elif cmd == "confirm":
        cfg = load(CONFIG); by = {c["id"]: c for c in channels()[1]}
        for i in a[1:]:
            if i not in by or by[i]["service"] not in SERVICES: raise Stop(f"{i} is not a connected YouTube, TikTok or Instagram account")
            cfg["accounts"][by[i]["service"]] = fingerprint(by[i]["service"], i); print(f"{by[i]['service']}: locked to @{by[i]['name']}")
        save(CONFIG, cfg)
    elif cmd == "seen":
        k = set(topic_key(a[1]).split()); hits = [(v["id"], v["title"]) for v in load(LOG)["videos"] if (w := set(topic_key(v["topic"]).split())) and len(k & w) / max(1, min(len(k), len(w))) >= .6]
        print("SIMILAR:" if hits else "new topic", hits or "")
    elif cmd == "approve":
        if len(a) < 3 or len(a[2]) < 30: raise Stop("say what you saw in the frames and how the facts were verified")
        d = a[1].rstrip("/"); save(f"{d}/build/approved.json", {"sha256": sha(f"{d}/build/final.mp4"), "note": a[2]}); print("approved")
    elif cmd == "lastresort":
        if len(a) < 3 or len(a[2]) < 30: raise Stop("say what is still wrong and why it cannot be repaired in time")
        d = a[1].rstrip("/"); h = sha(f"{d}/build/final.mp4"); last_resort_ok(d, h); save(f"{d}/build/lastresort.json", {"sha256": h, "why": a[2]}); print("allowed as a last resort: tell the owner what is still wrong")
    elif cmd == "measure": return measure(a[1], a[2])
    elif cmd == "examples": return examples(a[1])
    elif cmd == "inspected": print("saved:", record(a[1])["verdict"])
    elif cmd == "morning": return morning()
    elif cmd == "post": return publish(a[1], "live", int(a[2]))
    elif cmd == "swap": return swap(a[1])
    elif cmd == "test": return publish(a[1], "test")
    elif cmd == "skip":
        log = load(LOG); t = now(); log["videos"].append({"id": f"skip-{t:%Y%m%d%H%M%S}", "date": t.date().isoformat(), "mode": "skipped", "topic": a[1], "title": a[1], "why": a[2], "trend_sources": [], "fact_sources": [], "posts": {}}); save(LOG, log); render(log)
    elif cmd == "results": results()
    elif cmd == "report": report()
    elif cmd == "unschedule": unschedule()
    elif cmd == "log": render(load(LOG))
    else: print(__doc__)
    return 0


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except (Stop, ApiError) as e: print(f"STOPPED: {e}"); sys.exit(3)
