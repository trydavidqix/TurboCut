"""The Panel: numbers kept, verdicts, and what is accepted from outside."""
import time
import unittest

from studio import ctx, metrics


class Metrics(unittest.TestCase):
    def test_hours_add_up_to_the_views_seen(self):
        t = 1797900000
        v = {"posted_at": t - 600, "snaps": [[t, 5, 0, 0, 0], [t + 3600, 25, 0, 0, 0], [t + 7200, 95, 0, 0, 0]]}
        self.assertAlmostEqual(sum(metrics._by_hour(v).values()), 95, delta=1)

    def test_links_that_are_not_videos_are_ignored(self):
        with ctx.as_user("u_links"):
            metrics.keep_handed("u_links", {
                "evil": {"id": "evil", "campaign": "c", "name": "", "status": "x", "at": "2026-12-22T10:00:00Z", "url": "javascript:alert(1)"},
                "7000000000000000001": {"id": "7000000000000000001", "campaign": "c", "name": "Demo", "status": "approved", "at": "2026-12-22T10:00:00Z",
                                        "posted": "2026-12-21T21:00:09.000Z", "url": "https://www.tiktok.com/@demo/video/7000000000000000001", "title": "t", "views": "168"}})
            videos = metrics._read("u_links")["videos"]
        self.assertEqual(list(videos), ["tiktok:7000000000000000001"])
        self.assertEqual(videos["tiktok:7000000000000000001"]["views"], 168)

    def test_a_post_under_review_is_not_shown_as_private(self):
        row = {"platform": "tiktok", "id": "111111", "title": "a", "posted_at": time.time() - 9000, "views": 10, "url": ""}
        with ctx.as_user("u_review"):
            metrics._put("u_review", [{**row, "state": "review"}])
            metrics._put("u_review", [{**row, "views": 4, "state": "private"}])
            self.assertEqual(metrics._read("u_review")["videos"]["tiktok:111111"]["state"], "review")


if __name__ == "__main__":
    unittest.main()
