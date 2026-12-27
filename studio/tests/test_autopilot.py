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
        h = datetime.datetime.now(datetime.timezone.utc).hour; z = -(h - 6); self.c["timezone"] = "Etc/GMT" + (f"{-z:+d}" if z else ""); json.dump({**json.load(open(f"{self.d}/config.json")), "timezone": self.c["timezone"]}, open(f"{self.d}/config.json", "w"))
        r = subprocess.run([sys.executable, APP, *a], env=e, capture_output=True, text=True); self.assertEqual(r.stderr, ""); return r.returncode, r.stdout
    def confirm(self): return self.run_("confirm", "alt-youtube", "alt-tiktok", "alt-instagram")
    def video(self, name="v1", topic="island swaps country", approve=True, **over):
        d = f"{self.d}/{name}"; os.makedirs(f"{d}/build"); open(f"{d}/build/final.mp4", "w").write(name); h = hashlib.sha256(name.encode()).hexdigest()
        json.dump({"pass": True, "sha256": h, "seconds": 30}, open(f"{d}/build/qa.json", "w"))
        p = {"topic": topic, "title": topic, "style": "atlas", "format": "f", "hook": "h", "look": "l", "trend_sources": ["https://a.b"], "fact_sources": ["https://a.b", "https://c.d"], "youtube": {"title": topic, "description": f"youtube words for {name} here"}, "tiktok": {"caption": f"tiktok words for {name} here #a"}, "instagram": {"caption": f"instagram words for {name} here #a"}, **over}
        json.dump(p, open(f"{d}/post.json", "w"))
        if approve: self.run_("approve", d, "looked at twenty frames, facts match both sources")
        return d
    def log(self): return json.load(open(f"{self.d}/log/log.json"))

    def test_only_confirmed_accounts(self):
        d = self.video(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.confirm(); self.assertEqual(self.run_("post", d, "1")[0], 0)
        self.assertEqual({c["channelId"] for c in self.s.creates}, {"alt-youtube", "alt-tiktok", "alt-instagram"}); self.assertEqual(self.s.uploads, 1)
    def test_swapped_account_refused(self):
        self.confirm(); self.s.chans = [c for c in self.s.chans if c["id"] != "alt-tiktok"]; rc, out = self.run_("post", self.video(), "1"); self.assertEqual(rc, 3); self.assertIn("not the one", out); self.assertFalse(self.s.creates)
    def test_no_names_or_ids_saved(self): self.confirm(); self.assertNotIn("alt", open(f"{self.d}/config.json").read())
    def test_ai_label_and_privacy(self):
        self.confirm(); self.run_("post", self.video(), "1"); m = {k: v for c in self.s.creates for k, v in c["metadata"].items()}
        self.assertTrue(all(m[s]["isAiGenerated"] is True for s in ("youtube", "tiktok", "instagram"))); self.assertEqual(m["youtube"]["privacy"], "public")
    def test_test_mode_is_private(self):
        self.conf(live=False); self.confirm(); d = self.video(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertEqual(self.run_("test", d)[0], 0)
        by = {next(iter(c["metadata"])): c for c in self.s.creates}; self.assertEqual(by["youtube"]["metadata"]["youtube"]["privacy"], "private"); self.assertTrue(by["tiktok"]["saveToDraft"] and by["instagram"]["saveToDraft"])
        self.conf(live=True); self.confirm(); self.assertEqual(self.run_("post", d, "1")[0], 3)
    def test_pause_local_and_remote(self):
        self.confirm(); d = self.video(); open(f"{self.root}/PAUSE", "w").close(); self.assertEqual(self.run_("post", d, "1")[0], 3); self.git("add", "PAUSE"); self.git("commit", "-qm", "p"); self.git("push", "-q", "origin", "main"); self.git("reset", "-q", "--hard", "HEAD~1")
        self.assertFalse(os.path.exists(f"{self.root}/PAUSE")); self.assertEqual(self.run_("post", d, "1")[0], 3); self.assertFalse(self.s.creates)
    def test_swap_edits_in_place(self):
        self.confirm(); d = self.video(); self.assertEqual(self.run_("swap", d)[0], 3); self.run_("post", d, "1"); open(f"{d}/build/final.mp4", "w").write("new")
        self.assertEqual(self.run_("swap", d)[0], 3); self.assertFalse(self.s.edits); h = hashlib.sha256(b"new").hexdigest(); json.dump({"pass": True, "sha256": h, "seconds": 31}, open(f"{d}/build/qa.json", "w")); self.run_("approve", d, "looked at twenty frames, facts match both sources")
        rc, out = self.run_("swap", d); self.assertEqual(rc, 0, out); self.assertEqual((len(self.s.creates), len(self.s.edits), len(self.s.posts)), (3, 3, 3)); self.assertEqual({e["assets"][0]["video"]["id"] for e in self.s.edits}, {"asset2"}); self.assertEqual(self.log()["videos"][0]["sha256"], h)
        self.assertTrue(all(next(iter(e["metadata"].values()))["isAiGenerated"] for e in self.s.edits))
    def test_never_twice(self):
        self.confirm(); d = self.video(); self.run_("post", d, "1"); self.run_("post", d, "1"); self.run_("post", d, "2"); self.assertEqual(len(self.s.creates), 3)
        self.assertEqual(self.run_("post", self.video("v2", "country swaps an island"), "2")[0], 3); self.assertEqual(self.run_("post", self.video("v3", "tallest dune"), "1")[0], 3); self.assertEqual(self.run_("post", self.video("v4", "oldest bridge"), "2")[0], 0)
    def test_lost_reply_does_not_double_post(self): self.confirm(); self.s.fail = ["lost"]; self.assertEqual(self.run_("post", self.video(), "1")[0], 0); self.assertEqual(len(self.s.posts), 3)
    def test_lost_log_does_not_double_post(self): self.confirm(); d = self.video(); self.run_("post", d, "1"); json.dump({"videos": [], "errors": []}, open(f"{self.d}/log/log.json", "w")); self.run_("post", d, "1"); self.assertEqual(len(self.s.posts), 3)
    def test_one_retry_then_logged(self):
        self.confirm(); self.s.fail = ["refuse", "refuse"]; self.assertEqual(self.run_("post", self.video(), "1")[0], 2); self.assertEqual(len(self.s.creates), 4); self.assertEqual(len(self.log()["errors"]), 1); self.assertIn("did not accept", open(f"{self.d}/log/LOG.md").read())
    def test_needs_checks(self):
        self.confirm(); d = self.video(approve=False); self.assertEqual(self.run_("post", d, "1")[0], 3); d = self.video("v2", "b c"); open(f"{d}/build/final.mp4", "a").write("changed"); self.assertEqual(self.run_("post", d, "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v4s", "x y", style="box"), "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v4t", "x y", style="toon"), "1")[0], 3)
        self.assertEqual(self.run_("post", self.video("v5", "d e", fact_sources=["https://a.b"]), "1")[0], 3); self.assertEqual(self.run_("post", self.video("v6", "f g", tiktok={"caption": "words words words words #a #b #c #d #e #f"}), "1")[0], 3); self.assertFalse(self.s.creates)
    def test_all_owner_styles_post(self):
        self.confirm()
        for i, st in enumerate(("atlas", "vox", "mix"), 1): self.assertEqual(self.run_("post", self.video(f"ok{i}", f"{st} topic{i}", style=st), str(i))[0], 0, st)
    def test_fiction_must_say_so(self):
        self.confirm(); self.assertEqual(self.run_("post", self.video("s1", "lamp keeper", fiction=True, fact_sources=[]), "1")[0], 3); self.assertFalse(self.s.creates)
        w = {"youtube": {"title": "The Lamp Keeper", "description": "A short fictional story."}, "tiktok": {"caption": "A little fiction for tonight."}, "instagram": {"caption": "Fiction to send to a friend."}}
        self.assertEqual(self.run_("post", self.video("s2", "tower clock", fiction=True, fact_sources=[], **w), "1")[0], 0)
    def test_disconnected_others_still_post(self): self.confirm(); self.s.chans[1]["isDisconnected"] = True; self.assertEqual(self.run_("post", self.video(), "1")[0], 2); self.assertEqual(len(self.s.posts), 2); self.assertEqual(self.run_("check")[0], 2)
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
        age(); self.run_("results"); self.assertEqual(len(self.s.creates), 6); age(); self.run_("results"); self.run_("results"); self.assertEqual(len(self.s.creates), 6); self.assertEqual(len(self.log()["errors"]), 6)
    def test_cancelled_video_frees_its_slot(self):
        self.confirm(); self.assertEqual(self.run_("post", self.video(), "1")[0], 0); e = self.video("v2", "tallest dune"); self.assertEqual(self.run_("post", e, "1")[0], 3); self.run_("unschedule")
        self.assertEqual(self.run_("post", e, "1")[0], 0); self.assertEqual(len(self.s.posts), 3); self.assertEqual(self.run_("post", self.video("v3", "oldest bridge"), "1")[0], 3)
    def test_unschedule(self): self.confirm(); self.run_("post", self.video(), "1"); self.assertIn("3 waiting", self.run_("unschedule")[1]); self.assertFalse(self.s.posts)
    def test_report(self):
        t = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        json.dump({"errors": [], "videos": [{"id": str(i), "mode": "live", "title": str(i), "seconds": 30, "style": "vox" if i % 2 else "atlas", "format": "a" if i % 2 else "b", "hook": "h", "look": "l", "slot": 1, "posts": {"tiktok": {"due": t, "metrics": {"views": 100 * (i + 1), "averageTimeWatched": 15}}}} for i in range(8)]}, open(f"{self.d}/log/log.json", "w")); o = self.run_("report")[1]; self.assertIn("watch 50%", o); self.assertLess(o.index("  a:"), o.index("  b:"))


unittest.main(verbosity=1, warnings="ignore")
