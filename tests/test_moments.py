"""What steers the choice of moments: YouTube's most replayed parts, and the person's own best videos."""
import time
import unittest
from unittest import mock

import numpy as np

from studio import brain, local_highlights, media, metrics


def curve(peak=None):
    return [{"start_time": i * 2, "end_time": i * 2 + 2, "value": 1 if i == 0 else .9 if i == peak else .2} for i in range(100)]


class Replayed(unittest.TestCase):
    def test_the_peak_counts_and_the_opening_does_not(self):
        r = media.replayed(curve(peak=50), 200)
        self.assertEqual(r[0], 0)
        self.assertGreater(r[101], .9)
        self.assertEqual(r[60], 0)
        self.assertEqual(len(media.replayed([], 200)), 0)

    def test_the_ai_is_told(self):
        words = [{"w": "wow.", "s": s, "e": s + .4} for s in (1, 3, 101)]
        marks = [l["replayed"] for l in brain.make_lines(words, replayed=media.replayed(curve(peak=50), 200))]
        self.assertEqual(marks, [False, False, True])
        self.assertFalse(any(l["replayed"] for l in brain.make_lines(words)))

    def test_the_local_engine_prefers_it(self):
        words = [{"w": w, "s": at + i, "e": at + i + .5} for at in (40, 100) for i, w in enumerate("this is insane wow look.".split())]
        def best(r):
            return local_highlights.find_clips(words, np.full(200, -30.), 200, "t", 2, 15, 30, replayed=r)
        plain, more = best(()), best(media.replayed(curve(peak=50), 200))
        score = lambda clips: next(c["score"] for c in clips if c["start"] <= 101 <= c["end"])  # noqa: E731
        self.assertGreater(score(more), score(plain))


class Learned(unittest.TestCase):
    def videos(self, n, **more):
        return [{"platform": "tiktok", "account": "a", "state": "public", "posted_at": time.time() - 2 * metrics.DAY, "duration": 20,
                 "title": f"Usual {i} #tag", "views": 100, **more} for i in range(n)]

    def test_silent_until_there_is_enough(self):
        self.assertEqual(metrics.lessons(self.videos(5) + self.videos(2, views=5000)), [])
        self.assertEqual(metrics.lessons(self.videos(12)), [])
        self.assertEqual(metrics.lessons(self.videos(10) + self.videos(2, views=5000, posted_at=time.time())), [])      # too new

    def test_the_best_reach_the_ai(self):
        vs = self.videos(10) + self.videos(2, views=5000, title="Tank {crash} @someone #fyp")
        self.assertEqual(len(metrics.lessons(vs)), 2)
        with mock.patch.object(metrics.ctx, "uid_or_none", return_value="u"), \
             mock.patch.object(metrics, "_read", return_value={"videos": dict(enumerate(vs))}):
            rules = brain._rules(15, 60, "hello")
        self.assertIn("Tank crash (20 s)", rules)
        self.assertNotIn("#fyp", rules)


if __name__ == "__main__":
    unittest.main()
