import json, os, sys, tempfile, unittest
from unittest import mock
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lib"))
import sounds as S

T = np.arange(S.SR * 4) / S.SR
def tone(f, a, d): return a * np.sin(2 * np.pi * f * T[:int(d * S.SR)])


class Measure(unittest.TestCase):
    voice = np.where((T > 1) & (T < 3), .3 * np.sin(2 * np.pi * 400 * T), 0); music = .02 * np.sin(2 * np.pi * 500 * T)
    def one(self, at, x, bed=False): return S.measure([("x", int(at * S.SR), x, bed)], self.voice, self.music)[0]["problem"]
    def test_clear_sound_in_a_gap(self): self.assertIsNone(self.one(.2, tone(1000, .3, .3)))
    def test_buried_sound(self): self.assertIn("too quiet", self.one(1.5, tone(400, .02, .3)))
    def test_drowns_narrator(self): self.assertIn("covers", self.one(1.2, tone(1000, .8, 1.5)))
    def test_quiet_background_is_fine(self): self.assertIsNone(self.one(.5, tone(400, .005, 3), True))
    def test_after_the_end(self): self.assertIn("cut off", self.one(3.99, tone(1000, .3, .3)))
    def test_before_the_start(self): self.assertIsNone(self.one(-.1, tone(1000, .3, .5)))


class Files(unittest.TestCase):
    def setUp(self): self.t = tempfile.TemporaryDirectory(); self.d = self.t.name; os.makedirs(self.d + "/sounds"); self.addCleanup(self.t.cleanup)
    def test_recording_without_cc0_record_is_refused(self):
        with self.assertRaises(SystemExit): S.load({"file": "a.mp3"}, self.d)
        json.dump({"a.mp3": {"license": "by"}}, open(self.d + "/sounds/credits.json", "w"))
        with self.assertRaises(SystemExit): S.load({"file": "a.mp3"}, self.d)
    def test_hit_and_bed_timing(self):
        json.dump({"a.wav": {"license": "cc0"}}, open(self.d + "/sounds/credits.json", "w")); x = np.r_[np.zeros(4800), np.full(24000, .1), [1.0], np.full(24000, .1)]
        with mock.patch.object(S, "read", return_value=x):
            self.assertAlmostEqual(S.load({"file": "a.wav"}, self.d)[1], .5, 2)
            self.assertEqual(S.load({"file": "a.wav", "hit": False}, self.d)[1], 0); self.assertEqual(S.load({"file": "a.wav", "bed": True}, self.d)[1], 0)
    def test_unknown_sound_is_refused(self):
        with self.assertRaises(SystemExit) as e: S.prepare([{"make": "a purple zebra sneezing"}, {"make": "qqqq zzzz"}], self.d)
        self.assertTrue(str(e.exception))


if __name__ == "__main__": unittest.main()
