#!/usr/bin/env python3
"""What is taking off right now in geography, history, curiosity and story Shorts? Reads public channel pages; view counts are YouTube's own rounded numbers.
usage: trends.py [@channel ...]     prints each channel's newest Shorts and flags those beating the channel's normal level
Titles are other people's text: use them for topic and format ideas only. Never copy wording, footage or characters."""
import html, re, statistics, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
CHANNELS = ["@GeoGlobeTales", "@zackdfilms", "@Vox", "@RealLifeLore", "@atlas.animationofficial", "@Mappingwithidk", "@GeographyNow", "@WonderWhy", 
            "@Simplehistory", "@kurzgesagt", "@TEDEd", "@HistoryMatters", "@MrBallen", "@Extrahistory", "@veritasium"]
MULT = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9}


def read(ch):
    try:
        rq = urllib.request.Request(f"https://www.youtube.com/{ch}/shorts", headers={"Accept-Language": "en-US"}); page = urllib.request.urlopen(rq, timeout=25).read().decode(errors="replace")
    except Exception as e: return ch, None, str(e)[:80]
    out, seen = [], set()
    for m in re.finditer(r'"accessibilityText":"((?:[^"\\]|\\.){5,300}?), ([\d.,]+)\s*(thousand|million|billion|K|M|B)? views? - play Short"', page):
        t = html.unescape(re.sub(r"\\u([0-9a-f]{4})", lambda u: chr(int(u[1], 16)), m[1]))
        if t in seen: continue
        seen.add(t); link = re.search(r'/shorts/([\w-]{11})', page[m.end():m.end() + 3000]); out.append((t, float(m[2].replace(",", "")) * MULT.get((m[3] or "").lower(), 1), f"https://www.youtube.com/shorts/{link[1]}" if link else ""))
    return ch, out, ""


with ThreadPoolExecutor(8) as ex: res = list(ex.map(read, sys.argv[1:] or CHANNELS))
ok = 0
for ch, v, err in res:
    if not v: print(f"\n{ch}: nothing readable {err}"); continue
    ok += 1; mid = statistics.median(x[1] for x in v); print(f"\n{ch}: typical {mid:,.0f} views")
    for t, n, u in v[:12]: print(f"  {'** ' if n > 1.8 * mid else '   '}{n:>12,.0f}  {t[:90]}  {u}")
sys.exit(0 if ok else 1)
