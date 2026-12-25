#!/usr/bin/env python3
"""Posting, logging and results for the daily videos. Talks to Buffer (https://developers.buffer.com).

  autopilot.py check                  is it safe to post right now? (off switch, accounts, connection)
  autopilot.py accounts               list the accounts connected in Buffer
  autopilot.py confirm <channelId>..  lock posting to these accounts (only after the owner names them)
  autopilot.py seen "<topic>"         has this topic been used already?
  autopilot.py approve <dir> "<note>" record that the finished video's frames were looked at and facts verified
  autopilot.py post <dir> <1|2|3|4>    schedule one video on all three platforms in today's slot
  autopilot.py swap <dir>             put a re-made, re-checked file into posts that are still waiting (same times and words)
  autopilot.py test <dir>             test post: YouTube private, TikTok and Instagram as Buffer drafts
  autopilot.py skip <topic> <why>     log an idea that failed its checks twice
  autopilot.py results                update links, errors and view counts; retry a failed post once
  autopilot.py report                 what is working (used once a week)
  autopilot.py unschedule             remove everything still waiting in Buffer that this tool scheduled

The API key is added to requests by the cloud environment. It is never read, printed or stored here.
Accounts are stored as fingerprints because this repository is public.
"""
import base64, hashlib, json, os, re, statistics, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("CLIPPER_ROOT", os.path.dirname(HERE))
DATA = os.environ.get("CLIPPER_DATA", HERE)
API = os.environ.get("BUFFER_API", "https://api.buffer.com"); UP = os.environ.get("BUFFER_UPLOADS", "https://uploads.buffer.com/uploads")
WAIT = float(os.environ.get("CLIPPER_WAIT", "20")); SERVICES = ("youtube", "tiktok", "instagram")
VIDEOS = os.environ.get("CLIPPER_VIDEOS", f"{HERE}/videos")
CONFIG, LOG, LOGMD = f"{DATA}/config.json", f"{DATA}/log/log.json", f"{DATA}/log/LOG.md"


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
    for s in SERVICES:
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
    need(p.get("style") in ("atlas", "vox"), "style must be atlas or vox (one per video, never blended; the owner paused toon)")
    need(len(set(texts.values())) == 3, "each platform needs its own caption")
    if bad: raise Stop("post.json: " + "; ".join(bad))
    return p, texts


def ready(d):
    f = f"{d}/build/final.mp4"; h = sha(f); qa = load(f"{d}/build/qa.json"); ap = f"{d}/build/approved.json"
    if not qa.get("pass") or qa.get("sha256") != h: raise Stop("this exact video file has not passed qa.py")
    if not os.path.exists(ap) or load(ap)["sha256"] != h: raise Stop("this exact video file has not been looked at and approved")
    return f, h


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
    if not rec:
        rec = {"id": vid, "date": datetime.now(ZoneInfo(cfg["timezone"])).date().isoformat(), "mode": mode, "slot": n, "sha256": h, "seconds": load(f"{d}/build/qa.json").get("seconds"), "voice": narrator(d),
               **{k: p[k] for k in ("topic", "title", "style", "format", "hook", "look", "trend_sources", "fact_sources")}, "posts": {}}; log["videos"].append(rec)
    save(LOG, log); asset = rec.get("asset")
    for s in SERVICES:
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
    return 0 if all(rec["posts"].get(s, {}).get("id") for s in SERVICES) else 2


def swap(d):
    """Replace the video file inside posts that are still waiting. Edits them in place: no second post, no lost slot."""
    d = d.rstrip("/"); vid = os.path.basename(d); cfg = load(CONFIG)
    if paused(): raise Stop("PAUSE is on, so nothing is changed")
    if not cfg["live"]: raise Stop("the owner has not said go live yet")
    p, texts = read_post(d); f, h = ready(d); log = load(LOG); rec = next((v for v in log["videos"] if v["id"] == vid and v["mode"] == "live"), None)
    if not rec: raise Stop(f"{vid} has not been scheduled, so there is nothing to swap")
    if any(v is not rec and v.get("sha256") == h for v in log["videos"]): raise Stop("this video file was already used")
    org, ch = confirmed(); asset, bad, done = None, 0, 0
    for s in SERVICES:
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
    if done: rec.update(sha256=h, asset=asset, voice=narrator(d), seconds=load(f"{d}/build/qa.json").get("seconds"))
    save(LOG, log); render(log); return 2 if bad else 0


# ---------- results ----------
def results():
    log = load(LOG); org = ch = None; cfg = load(CONFIG)
    for v in log["videos"]:
        for s, x in v["posts"].items():
            if not x.get("id") or x.get("status") == "cancelled" or v["mode"] == "test" and x.get("status") == "draft": continue
            old = now() - when(x["due"]) > timedelta(days=35)
            if old or when(x["due"]) > now(): continue
            try: r = gql("query($i:PostInput!){post(input:$i){" + POST + "}}", {"i": {"id": x["id"]}})["post"]
            except ApiError as e: error(log, v["id"], s, e, f"Could not read the results for {s}."); continue
            x["status"] = r["status"]
            if r.get("externalLink"): x["link"] = re.sub(r"/@[^/]+/", "/@/", r["externalLink"])      # the repo is public: no account names
            if r.get("metrics"): x["metrics"] = {m["type"]: m["value"] for m in r["metrics"]}; x["metrics_at"] = r.get("metricsUpdatedAt")
            if r["status"] == "error" and not x.get("reported"):
                msg = (r.get("error") or {}).get("message", "unknown reason"); x["reported"] = True
                if x["tries"] < 2 and cfg["live"] and v["mode"] == "live" and not paused():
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
    for key in ("style", "format", "hook", "look", "slot"):
        print(f"\n{key}")
        g = {}
        for r in rows: g.setdefault(str(r["v"].get(key)), []).append(r)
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
