"""Silences are taken out of a clip, and only silences."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from studio import media, tighten


def sound(*parts):
    """Loudness every 50 ms: sound((1, -20), (2, -70)) is one second of talk, then two of silence."""
    return np.concatenate([np.full(round(s / tighten.STEP), float(db)) for s, db in parts])


class Silences(unittest.TestCase):
    def test_a_silence_is_found_with_a_breath_on_each_side(self):
        [(a, b)] = tighten.silences(sound((1, -20), (2, -70), (1, -20)))
        self.assertAlmostEqual(a, 1.15)
        self.assertAlmostEqual(b, 2.85)

    def test_what_is_not_silence_stays(self):
        self.assertEqual(tighten.silences(sound((1, -20), (2, -30), (1, -20))), [])                       # game sound
        self.assertEqual(tighten.silences(sound((1, -20), (.4, -70), (1, -20))), [])                      # a short pause
        self.assertEqual(tighten.silences(sound((1, -20), (1, -70), (1, -20)), [{"s": 1.1, "e": 1.9}]), [])      # a whisper
        self.assertEqual(tighten.silences(np.zeros(0)), [])                                              # no sound at all

    def test_a_clip_never_gets_shorter_than_asked(self):
        parts = tighten.kept([(2, 5), (6, 12)], 20, 15)
        self.assertAlmostEqual(sum(b - a for a, b in parts), 15)
        self.assertEqual(tighten.kept([(2, 5)], 20, 20), [(0.0, 20)])

    def test_words_move_with_the_picture(self):
        got = tighten.moved([{"w": "a", "s": 0.5, "e": 1}, {"w": "b", "s": 5, "e": 5.5}], [(0, 2), (4, 6)])
        self.assertEqual([(w["w"], w["s"], w["e"]) for w in got], [("a", 0.5, 1), ("b", 3, 3.5)])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_a_real_file(self):
        with tempfile.TemporaryDirectory() as d:
            src, dest = Path(d) / "a.mp4", Path(d) / "b.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=8", "-f", "lavfi", "-i",
                            "aevalsrc='if(between(t,3,6),0,0.4*sin(880*t))':d=8", "-shortest", str(src)], check=True)
            length, words = tighten.apply(src, dest, 1, 8, [{"w": "x", "s": 7, "e": 7.4}])
            self.assertAlmostEqual(length, 7 - 2.7, delta=.15)
            self.assertAlmostEqual(words[0]["s"], 6 - 2.7, delta=.15)
            self.assertAlmostEqual(media.probe(dest)["duration"], length, delta=.1)
            self.assertIsNone(tighten.apply(src, dest, 0, 3, []))


if __name__ == "__main__":
    unittest.main()
