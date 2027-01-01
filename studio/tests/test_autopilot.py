"""python3 tests/test_autopilot.py   Runs autopilot.py against a fake Buffer. Never touches the real one."""
import datetime, hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "autopilot.py")


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        S = self.server; body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/uploads": S.uploads += 1; return self.out({"id": f"asset{S.uploads}", "status": "ready"})
        j = json.loads(body); q, v = j["query"], j["variables"]
        if "account{" in q: d = {"account": {"organizations": [{"id": "org"}]}}
        elif "channels(" in q: d = {"channels": S.chans}
        elif "createPost" in q:
            i = v["i"]; S.creates.append(i); mode = S.fail.pop(0) if S.fail else None
            if mode == "refuse": d = {"createPost": {"message": "no thanks"}}
            else:
                p = {"id": f"p{len(S.posts)}", "status": "draft" if i.get("saveToDraft") else "scheduled", "text": i["text"], "dueAt": i["dueAt"], "ch": i["channelId"]}; S.posts.append(p)
                if mode == "lost": self.send_response(502); self.end_headers(); return
                d = {"createPost": {"post": p}}
        elif "editPost" in q:
            i = v["i"]; S.edits.append(i); p = next(p for p in S.posts if p["id"] == i["id"]); d = {"editPost": {"post": p}}
        elif "deletePost" in q: S.posts = [p for p in S.posts if p["id"] != v["i"]["id"]]; d = {"deletePost": {"id": v["i"]["id"]}}
        elif "posts(" in q: d = {"posts": {"edges": [{"node": p} for p in S.posts if p["ch"] in v["i"]["filter"]["channelIds"]], "pageInfo": {"hasNextPage": False, "endCursor": None}}}
        elif "post(" in q: d = {"post": {**next(p for p in S.posts if p["id"] == v["i"]["id"]), **S.after}}
        self.out({"data": d})
    def out(self, d): self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(d).encode())


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.root = f"{self.d}/repo"; g = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)
        g("init", "-q", "--bare", "-b", "main", f"{self.d}/o.git"); g("clone", "-q", f"{self.d}/o.git", self.root); self.git = lambda *a: g("-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a)
        self.git("checkout", "-q", "-B", "main"); self.git("commit", "-q", "--allow-empty", "-m", "x"); self.git("push", "-q", "origin", "main")
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake); s = self.s; s.uploads = 0; s.edits = []; s.creates, s.posts, s.fail, s.after = [], [], [], {}
        s.chans = [dict(id=f"alt-{x}", service=x, type="business", name=f"alt_{x}", displayName="", externalLink="", isDisconnected=False, isLocked=False, isQueuePaused=False) for x in ("youtube", "tiktok", "instagram")] + [dict(id="main-tiktok", service="tiktok", type="business", name="main", displayName="", externalLink="", isDisconnected=False, isLocked=False, isQueuePaused=False)]
        threading.Thread(target=s.serve_forever, daemon=True).start(); os.makedirs(f"{self.d}/log"); self.conf(live=True, accounts={}); json.dump({"videos": [], "errors": []}, open(f"{self.d}/log/log.json", "w"))
    def tearDown(self): self.s.shutdown(); self.s.server_close(); shutil.rmtree(self.d)
    def conf(self, **k): self.c = {"live": True, "timezone": "Etc/GMT+12", "slots": ["23:20", "23:30", "23:40"], "accounts": {}, **getattr(self, "c", {}), **k}; json.dump(self.c, open(f"{self.d}/config.json", "w"))
    def run_(self, *a):
        u = f"http://127.0.0.1:{self.s.server_port}"; e = {**os.environ, "CLIPPER_ROOT": self.root, "CLIPPER_DATA": self.d, "BUFFER_API": u, "BUFFER_UPLOADS": u + "/uploads", "CLIPPER_WAIT": "0", "CLIPPER_VIDEOS": self.d, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        # choose a time zone in which today's slots are still ahead, so the tests pass at any hour
        h = datetime.datetime.now(datetime.timezone.utc).hour; z = max(-12, -(h - 6)) if not getattr(self, "evening", 0) else (19 - h + 12) % 24 - 12; self.c["timezone"] = "Etc/GMT" + (f"{-z:+d}" if z else ""); json.dump({**json.load(open(f"{self.d}/config.json")), "timezone": self.c["timezone"]}, open(f"{self.d}/config.json", "w"))
        r = subprocess.run([sys.executable, APP, *a], env=e, capture_output=True, text=True); self.assertEqual(r.stderr, ""); return r.returncode, r.stdout
    def confirm(self): return self.run_("confirm", "alt-youtube", "alt-tiktok", "alt-instagram")
    def checks(self, **bad): return {k: {"found": "x", "rule": "y", "ok": bad.get(k, True)} for k in ("length", "lines", "opening words", "pace", "narrator", "pitch", "music", "shots", "text", "facts", "new topic", "viral techniques")}
    def inspect(self, d, verdict="PASS", score=5, problems=None, **over):
        x = {"sha256": hashlib.sha256(open(f"{d}/build/final.mp4", "rb").read()).hexdigest(), "verdict": verdict, "scores": {k: {"score": score, "time": "0:01", "saw": "seen"} for k in ("hook", "picture", "movement", "depth", "story", "sound")},
             "problems": problems if problems is not None else [] if verdict == "PASS" else [{"time": "0:05", "problem": "caption cut off", "rule": "captions readable", "fix": "move it"}], "weakest": {"time": "0:09", "saw": "a slow moment"}, "checks": self.checks(), "measured": {"narrator": "gemini:Algieba", "pitch_hz": 120.5, "words_per_second": 3.1}, **over}
        json.dump({k: v for k, v in x.items() if v is not None}, open(f"{d}/build/inspection.json", "w"))
    def video(self, name="v1", topic="island swaps country", approve=True, inspect=True, **over):
        d = f"{self.d}/{name}"; os.makedirs(f"{d}/build"); open(f"{d}/build/final.mp4", "w").write(name); h = hashlib.sha256(name.encode()).hexdigest()
        json.dump({"pass": True, "sha256": h, "seconds": 30}, open(f"{d}/build/qa.json", "w"))
        p = {"topic": topic, "title": topic, "style": "atlas", "format": "f", "hook": "h", "look": "l", "techniques": ["odd-opening", "short-captions", "own-sounds", "acting", "turn", "new-often", "object-change", "joke"], "trend_sources": ["https://a.b"], "fact_sources": ["https://a.b", "https://c.d"], "youtube": {"title": topic, "description": f"youtube words for {name} here"}, "tiktok": {"caption": f"tiktok words for {name} here #a"}, "instagram": {"caption": f"instagram words for {name} here #a"}, **over}
        json.dump(p, open(f"{d}/post.json", "w"))
        if inspect: self.inspect(d)
        if approve: self.run_("approve", d, "looked at twenty frames, facts match both sources")
        return d
    def log(self): return json.load(open(f"{self.d}/log/log.json"))

    def test_only_confirmed_accounts(self):
        d = self.video(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.confirm(); self.assertEqual(self.run_("post", d, "1")[0], 0)
        self.assertEqual({c["channelId"] for c in self.s.creates}, {"alt-tiktok", "alt-instagram"}); self.assertEqual(self.s.uploads, 1)
    def test_swapped_account_refused(self):
        self.confirm(); self.s.chans = [c for c in self.s.chans if c["id"] != "alt-tiktok"]; rc, out = self.run_("post", self.video(), "1"); self.assertEqual(rc, 3); self.assertIn("not the one", out); self.assertFalse(self.s.creates)
    def test_no_names_or_ids_saved(self): self.confirm(); self.assertNotIn("alt", open(f"{self.d}/config.json").read())
    def test_ai_label_and_privacy(self):
        self.confirm(); self.run_("post", self.video(), "1"); m = {k: v for c in self.s.creates for k, v in c["metadata"].items()}
        self.assertTrue(all(m[s]["isAiGenerated"] is True for s in ("tiktok", "instagram")))
    def test_test_mode_is_private(self):
        self.conf(live=False); self.confirm(); d = self.video(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertEqual(self.run_("test", d)[0], 0)
        by = {next(iter(c["metadata"])): c for c in self.s.creates}; self.assertEqual(set(by), {"tiktok", "instagram"}); self.assertTrue(by["tiktok"]["saveToDraft"] and by["instagram"]["saveToDraft"])
        self.conf(live=True); self.confirm(); self.assertEqual(self.run_("post", d, "1")[0], 3)
    def test_pause_local_and_remote(self):
        self.confirm(); d = self.video(); open(f"{self.root}/PAUSE", "w").close(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.git("add", "PAUSE"); self.git("commit", "-qm", "p"); self.git("push", "-q", "origin", "main"); self.git("reset", "-q", "--hard", "HEAD~1")
        self.assertFalse(os.path.exists(f"{self.root}/PAUSE")); self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertFalse(self.s.creates)
    def test_swap_edits_in_place(self):
        self.confirm(); d = self.video(); self.assertEqual(self.run_("swap", d)[0], 3); self.run_("post", d, "1"); open(f"{d}/build/final.mp4", "w").write("new")
        self.assertEqual(self.run_("swap", d)[0], 3); self.assertFalse(self.s.edits); h = hashlib.sha256(b"new").hexdigest(); json.dump({"pass": True, "sha256": h, "seconds": 31}, open(f"{d}/build/qa.json", "w")); self.run_("approve", d, "looked at twenty frames, facts match both sources")
        rc, out = self.run_("swap", d); self.assertEqual(rc, 3); self.assertIn("different video file", out); self.inspect(d, "FAIL"); self.assertEqual(self.run_("swap", d)[0], 3); os.remove(f"{d}/build/inspection.json"); self.assertEqual(self.run_("swap", d)[0], 3); self.assertFalse(self.s.edits); self.inspect(d)
        rc, out = self.run_("swap", d); self.assertEqual(rc, 0, out); self.assertEqual((len(self.s.creates), len(self.s.edits), len(self.s.posts)), (2, 2, 2)); self.assertEqual({e["assets"][0]["video"]["id"] for e in self.s.edits}, {"asset2"}); self.assertEqual(self.log()["videos"][0]["sha256"], h)
        self.assertTrue(all(next(iter(e["metadata"].values()))["isAiGenerated"] for e in self.s.edits))
    def test_never_twice(self):
        self.confirm(); d = self.video(); self.run_("post", d, "1"); self.run_("post", d, "1"); self.run_("post", d, "2"); self.assertEqual(len(self.s.creates), 2)
        self.assertEqual(self.run_("post", self.video("v2", "country swaps an island"), "2")[0], 3); self.assertEqual(self.run_("post", self.video("v3", "tallest dune"), "1")[0], 3); self.assertEqual(self.run_("post", self.video("v4", "oldest bridge"), "2")[0], 0)
    def test_lost_reply_does_not_double_post(self): self.confirm(); self.s.fail = ["lost"]; self.assertEqual(self.run_("post", self.video(), "1")[0], 0); self.assertEqual(len(self.s.posts), 2)
    def test_lost_log_does_not_double_post(self): self.confirm(); d = self.video(); self.run_("post", d, "1"); json.dump({"videos": [], "errors": []}, open(f"{self.d}/log/log.json", "w")); self.run_("post", d, "1"); self.assertEqual(len(self.s.posts), 2)
    def test_one_retry_then_logged(self):
        self.confirm(); self.s.fail = ["refuse", "refuse"]; self.assertEqual(self.run_("post", self.video(), "1")[0], 2); self.assertEqual(len(self.s.creates), 3); self.assertEqual(len(self.log()["errors"]), 1); self.assertIn("did not accept", open(f"{self.d}/log/LOG.md").read())
    def test_needs_checks(self):
        self.confirm(); d = self.video(approve=False); self.assertEqual(self.run_("post", d, "1")[0], 3); d = self.video("v2", "b c"); open(f"{d}/build/final.mp4", "a").write("changed"); self.assertEqual(self.run_("post", d, "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v4s", "x y", style="box"), "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v4t", "x y", style="toon"), "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v5", "d e", fact_sources=["https://a.b"]), "1")[0], 3); self.assertEqual(self.run_("post", self.video("v6", "f g", tiktok={"caption": "words words words words #a #b #c #d #e #f"}), "1")[0], 3); self.assertFalse(self.s.creates)
    def test_no_inspection_is_refused(self):
        self.confirm(); d = self.video(inspect=False); rc, out = self.run_("post", d, "1"); self.assertEqual(rc, 3); self.assertIn("not been checked by the independent inspector", out); self.assertFalse(self.s.creates or self.s.uploads)
        self.inspect(d); self.assertEqual(self.run_("post", d, "1")[0], 0)
    def test_failed_inspection_is_refused(self):
        self.confirm(); d = self.video(); self.inspect(d, "FAIL"); rc, out = self.run_("post", d, "1"); self.assertEqual(rc, 3); self.assertIn("caption cut off", out); self.assertFalse(self.s.creates or self.s.uploads)
    def test_last_resort_only_in_the_evening_after_repairs(self):
        self.confirm(); d = self.video(); why = "one sign is a little short and the usage limit is reached"; go = lambda: self.run_("lastresort", d, why)
        open(f"{d}/build/final.mp4", "w").write("first try"); self.inspect(d, "FAIL", score=4); self.run_("inspected", d); open(f"{d}/build/final.mp4", "w").write("v1"); self.inspect(d, "FAIL", score=4)
        rc, out = go(); self.assertEqual(rc, 3); self.assertIn("6 PM", out); self.evening = 1
        self.inspect(d, "FAIL", score=4, checks=self.checks(facts=False)); self.assertIn("facts", go()[1]); self.inspect(d, "FAIL", score=2); self.assertIn("below 3", go()[1]); self.inspect(d, "FAIL", score=4)
        self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertFalse(self.s.creates); self.assertEqual(go()[0], 0); self.assertEqual(self.run_("post", d, "1")[0], 0); self.assertEqual(self.log()["videos"][0]["inspection"], "LAST RESORT")
    def test_last_resort_needs_two_inspections(self):
        self.confirm(); self.evening = 1; d = self.video(); self.inspect(d, "FAIL", score=4); self.run_("inspected", d); rc, out = self.run_("lastresort", d, "one sign is a little short and the usage limit is reached"); self.assertEqual(rc, 3); self.assertIn("only once", out)
    def test_pass_for_another_file_is_refused(self):
        self.confirm(); d = self.video(); e = self.video("v2", "tallest dune", inspect=False); shutil.copy(f"{d}/build/inspection.json", f"{e}/build/inspection.json"); rc, out = self.run_("post", e, "1"); self.assertEqual(rc, 3); self.assertIn("different video file", out); self.assertFalse(self.s.creates or self.s.uploads)
    def test_half_or_contradictory_inspection_is_refused(self):
        self.confirm(); d = self.video(); sc = {k: {"score": 5, "time": "0:01", "saw": "seen"} for k in ("hook", "picture", "movement", "depth", "story", "sound")}
        for k in ({"score": 3}, {"scores": {**sc, "sound": None}}, {"scores": {**sc, "hook": {**sc["hook"], "score": 3.9}}}, {"scores": {**sc, "hook": {**sc["hook"], "score": 9}}}, {"scores": None}, {"weakest": None}, {"problems": [{"time": "0:01", "problem": "x", "rule": "y", "fix": "z"}]}, {"problems": "none"}, {"verdict": "pass"}, {"sha256": None}, {"checks": None}, {"checks": self.checks(shots=False)}, {"checks": self.checks(music=None)}, {"checks": {k: v for k, v in self.checks().items() if k != "facts"}}):
            self.inspect(d, **k); self.assertEqual(self.run_("post", d, "1")[0], 3, k)
        for t in ("", "[]", "null", "{}"): open(f"{d}/build/inspection.json", "w").write(t); self.assertEqual(self.run_("post", d, "1")[0], 3, t)
        self.assertFalse(self.s.creates or self.s.uploads)
    def test_inspections_are_logged_without_handles(self):
        self.confirm(); d = self.video(); self.inspect(d, "FAIL", problems=[{"time": "0:05", "problem": "says @somebody at https://x.y/z", "rule": "r", "fix": "f"}]); self.assertEqual(self.run_("inspected", d)[0], 0); self.assertEqual(self.run_("inspected", d)[0], 0); self.inspect(d); self.assertEqual(self.run_("post", d, "1")[0], 0)
        t = "".join(open(f"{self.d}/log/inspections/{f}").read() for f in os.listdir(f"{self.d}/log/inspections")); self.assertEqual((t.count("## v1: FAIL"), t.count("## v1: PASS")), (1, 1)); self.assertNotIn("somebody", t); self.assertNotIn("x.y", t); self.assertIn("pitch 120.5 Hz", t); self.assertEqual(self.log()["videos"][0]["inspection"], "PASS")
    def test_morning_check(self):
        self.confirm(); self.assertEqual(self.run_("morning")[0], 2); d = [self.video(f"m{i}", t) for i, t in enumerate(("tallest dune", "oldest bridge", "salt road"), 1)]
        for i, x in enumerate(d, 1): self.assertEqual(self.run_("post", x, str(i))[0], 0)
        l = self.log(); day = (datetime.date.fromisoformat(l["videos"][0]["date"]) - datetime.timedelta(days=1)).isoformat(); old = json.loads(json.dumps(l["videos"][0])); old.update(id="old", date=day, title="Old one"); old["posts"]["youtube"] = {"status": "error"}
        for s in ("tiktok", "instagram"): old["posts"][s]["status"] = "sent"
        def put(*v): json.dump({**l, "videos": list(v)}, open(f"{self.d}/log/log.json", "w"))
        T = l["videos"]; put(old, *T); n = (len(self.s.posts), open(f"{self.d}/log/log.json").read()); self.assertEqual(self.run_("morning"), (0, "OK\n")); self.assertEqual(n, (len(self.s.posts), open(f"{self.d}/log/log.json").read()))
        put(old, *T[:2]); self.assertIn("only 2 of today's 3", self.run_("morning")[1]); put(*T); self.assertIn("yesterday", self.run_("morning")[1]); put(old, *T[:2], {**T[2], "inspection": None}); self.assertIn("no inspector PASS", self.run_("morning")[1])
        bad = json.loads(json.dumps(T[2])); bad["posts"]["instagram"] = {"status": "error"}; put(old, *T[:2], bad); self.assertIn("not scheduled on Instagram", self.run_("morning")[1]); bad = json.loads(json.dumps(old)); bad["posts"]["tiktok"]["status"] = "error"; put(bad, *T); self.assertIn("did not go out on TikTok", self.run_("morning")[1])
        open(f"{self.root}/PAUSE", "w").close(); rc, out = self.run_("morning"); self.assertEqual(rc, 0); self.assertIn("QUIET", out)
    def test_all_owner_styles_post(self):
        self.confirm()
        for i, st in enumerate(("atlas", "vox", "mix"), 1): self.assertEqual(self.run_("post", self.video(f"ok{i}", f"{st} topic{i}", style=st), str(i))[0], 0, st)
    def test_fiction_must_say_so(self):
        self.confirm(); self.assertEqual(self.run_("post", self.video("s1", "lamp keeper", fiction=True, fact_sources=[]), "1")[0], 3); self.assertFalse(self.s.creates)
        w = {"youtube": {"title": "The Lamp Keeper", "description": "A short fictional story."}, "tiktok": {"caption": "A little fiction for tonight."}, "instagram": {"caption": "Fiction to send to a friend."}}
        self.assertEqual(self.run_("post", self.video("s2", "tower clock", fiction=True, fact_sources=[], **w), "1")[0], 0)
    def test_disconnected_others_still_post(self): self.confirm(); self.s.chans[1]["isDisconnected"] = True; self.assertEqual(self.run_("post", self.video(), "1")[0], 2); self.assertEqual(len(self.s.posts), 1); self.assertEqual(self.run_("check")[0], 2)
    def test_results_and_failed_publish_retry_once(self):
        self.confirm(); d = self.video(); self.run_("post", d, "1"); l = self.log()
        for x in l["videos"][0]["posts"].values(): x["due"] = "2020-01-01T00:00:00.000Z"
        l2 = json.loads(json.dumps(l)); now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)
        for x in l2["videos"][0]["posts"].values(): x["due"] = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        json.dump(l2, open(f"{self.d}/log/log.json", "w")); self.s.after = {"status": "sent", "externalLink": "https://x.y/1", "metrics": [{"type": "views", "value": 1234, "unit": "count"}]}
        self.assertEqual(self.run_("results")[0], 0); self.assertIn("1,234 views", open(f"{self.d}/log/LOG.md").read()); self.assertIn("Too early", self.run_("report")[1])
    def test_failed_publish_is_retried_once_only(self):
        self.confirm(); d = self.video(); self.run_("post", d, "1")
        def age():
            l = self.log()
            for x in l["videos"][0]["posts"].values(): x["due"] = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            json.dump(l, open(f"{self.d}/log/log.json", "w"))
        self.s.after = {"status": "error", "error": {"message": "platform hiccup"}}
        age(); self.run_("results"); self.assertEqual(len(self.s.creates), 4); age(); self.run_("results"); self.run_("results"); self.assertEqual(len(self.s.creates), 4); self.assertEqual(len(self.log()["errors"]), 4)
    def test_cancelled_video_frees_its_slot(self):
        self.confirm(); self.assertEqual(self.run_("post", self.video(), "1")[0], 0); e = self.video("v2", "tallest dune"); self.assertEqual(self.run_("post", e, "1")[0], 3); self.run_("unschedule")
        self.assertEqual(self.run_("post", e, "1")[0], 0); self.assertEqual(len(self.s.posts), 2); self.assertEqual(self.run_("post", self.video("v3", "oldest bridge"), "1")[0], 3)
    def test_never_posts_to_youtube(self):
        self.confirm(); self.s.chans[0]["isDisconnected"] = True; self.assertEqual(self.run_("post", self.video(), "1")[0], 0); self.s.chans.pop(0); rc, out = self.run_("post", self.video("v2", "tallest dune"), "2"); self.assertEqual(rc, 0, out)
        self.assertNotIn("youtube", [s for c in self.s.creates for s in c["metadata"]]); self.assertFalse(any("youtube" in v["posts"] for v in self.log()["videos"]))
    def test_unschedule(self): self.confirm(); self.run_("post", self.video(), "1"); self.assertIn("2 waiting", self.run_("unschedule")[1]); self.assertFalse(self.s.posts)
    def test_every_video_uses_the_viral_skill(self):
        self.confirm(); all8 = ["odd-opening", "short-captions", "own-sounds", "acting", "turn", "new-often", "object-change", "joke"]
        for i, q in enumerate((None, [], all8[:-1], all8 + ["magic"], "joke")): rc, out = self.run_("post", self.video(f"x{i}", techniques=q), "1"); self.assertEqual(rc, 3, q); self.assertIn("techniques", out)
        d = self.video("nocheck", inspect=False); c = self.checks(); c.pop("viral techniques"); self.inspect(d, checks=c); rc, out = self.run_("post", d, "1"); self.assertEqual(rc, 3); self.assertIn("viral techniques", out)
        self.inspect(d, checks=self.checks(**{"viral techniques": False})); self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertFalse(self.s.creates)
        self.assertEqual(self.run_("post", self.video("2026-12-30-old", techniques=None), "1")[0], 0)       # made before the skill: a waiting one can still be fixed
        self.assertEqual(self.run_("post", self.video("2026-12-31-new", "salt road", techniques=all8 + ["loop"]), "2")[0], 0); self.assertIn("loop", self.log()["videos"][-1]["techniques"])

    def test_report_compares_the_tests(self):
        t = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        json.dump({"errors": [], "videos": [{"id": str(i), "mode": "live", "title": str(i), "seconds": 30, "style": "vox", **({"techniques": ["joke"] + ["loop"] * (i % 2)} if i else {}), "posts": {"tiktok": {"due": t, "metrics": {"views": 100}}}} for i in range(9)]}, open(f"{self.d}/log/log.json", "w")); o = self.run_("report")[1].split("test: loop")[1].split("test: short")[0]
        self.assertRegex(o, r"  with: .*\(4 videos\)"); self.assertRegex(o, r"  without: .*\(4 videos\)")

    def test_report(self):
        t = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        json.dump({"errors": [], "videos": [{"id": str(i), "mode": "live", "title": str(i), "seconds": 30, "style": "vox" if i % 2 else "atlas", "format": "a" if i % 2 else "b", "hook": "h", "look": "l", "slot": 1, "posts": {"tiktok": {"due": t, "metrics": {"views": 100 * (i + 1), "averageTimeWatched": 15}}}} for i in range(8)]}, open(f"{self.d}/log/log.json", "w")); o = self.run_("report")[1]; self.assertIn("watch 50%", o); self.assertLess(o.index("  a:"), o.index("  b:"))


unittest.main(verbosity=1, warnings="ignore")
