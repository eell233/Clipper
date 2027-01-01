#!/usr/bin/env python3
"""The channel's own videos ranked by views, for TikTok and Instagram apart. READ-ONLY: asks Buffer for fresh numbers, saves nothing, posts nothing.
usage (from studio/): best.py [--log path/to/log.json] [--top 10] [--days 0]      --days 7 = only videos of the last week
x = times the app's typical (median) video. Only videos at least 48 hours old are ranked. Do not use `autopilot.py results` for a review: it can post again."""
import json, os, statistics, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import autopilot as A


def arg(k, d): return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


def fresh(job):
    v, s, x = job
    try:
        r = A.gql("query($i:PostInput!){post(input:$i){status metricsUpdatedAt metrics{type value}}}", {"i": {"id": x["id"]}})["post"]
        if r.get("metrics"): return v, s, {m["type"]: m["value"] for m in r["metrics"]}, r.get("metricsUpdatedAt"), True
    except A.ApiError: pass
    return v, s, x.get("metrics"), x.get("metrics_at"), False


log = json.load(open(arg("--log", A.LOG))); top, days = int(arg("--top", 10)), int(arg("--days", 0)); jobs, young = [], 0
for v in log["videos"]:
    for s in ("tiktok", "instagram"):
        x = v.get("posts", {}).get(s, {})
        if v["mode"] != "live" or not x.get("id") or x.get("status") == "cancelled": continue
        age = A.now() - A.when(x["due"])
        if age < timedelta(hours=48): young += 1; continue
        if not days or age < timedelta(days=days): jobs.append((v, s, x))
with ThreadPoolExecutor(4) as ex: rows = list(ex.map(fresh, jobs))
live = sum(r[4] for r in rows); print(f"{live} of {len(rows)} posts read fresh from Buffer, the rest from the saved log. {young} posts are under 48 hours old and left out.")
for s in ("tiktok", "instagram"):
    R = sorted([r for r in rows if r[1] == s and r[2]], key=lambda r: -r[2].get("views", 0))
    if not R: print(f"\n== {s}: no numbers"); continue
    mid = statistics.median(r[2].get("views", 0) for r in R) or 1; print(f"\n== {s}: {len(R)} videos, typical {mid:,.0f} views, all together {sum(r[2].get('views', 0) for r in R):,.0f}")
    for n, (v, _, m, at, _) in enumerate(R):
        if top <= n < len(R) - 3: continue
        w = m.get("averageTimeWatched"); share = f"{w / v['seconds']:.0%}" if w and v.get("seconds") else "n/a"
        print(f"{n + 1}. {v['title']}  ({v['date']})\n   {m.get('views', 0):,.0f} views, {m.get('views', 0) / mid:.1f}x, watched {share} of {v.get('seconds')} s | " + ", ".join(f"{k} {x:g}" for k, x in m.items() if k not in ("views", "averageTimeWatched") and x is not None))
        print(f"   folder {v['id']} | style {v.get('style')} | format: {v.get('format')} | hook: {v.get('hook')} | slot {v.get('slot')} | techniques {v.get('techniques')}")
