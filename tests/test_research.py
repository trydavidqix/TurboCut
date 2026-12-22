"""YouTube research: what is read from a page, and what the scores mean."""
import unittest

from studio import research, trends

WATCH = ('{"viewCount":"120000","publishDate":"2026-12-20T10:00:00+00:00","channelId":"UCaaaaaaaaaaaaaaaaaaaaaa",'
         '"ownerChannelName":"Caf\\u00e9 Clips"} 21.4K subscribers "keywords":["gta 6","gta vi"]')


def _short(title, rate):
    return {"title": title, "rate": rate}


class Research(unittest.TestCase):
    def test_watch_page(self):
        import datetime
        now = datetime.datetime(2026, 12, 21, 10, tzinfo=datetime.timezone.utc).timestamp()
        v = research.read_watch(WATCH, now)
        self.assertEqual((v["views"], v["hours"], v["rate"], v["subs"], v["by"], v["tags"]), (120000, 24, 5000, 21400, "Café Clips", ["gta 6", "gta vi"]))

    def test_page_without_a_video_gives_nothing(self):
        self.assertEqual(research.read_watch("<html></html>"), {})

    def test_usual_views_need_enough_shorts(self):
        def page(*shown):
            return "".join(f'"accessibilityText":"A title, {s} views - play Short"' for s in shown)
        self.assertEqual(research.usual(page("1 thousand", "2 thousand", "3 thousand", "4 thousand", "5 thousand", "1.2 million", "900")), 3000)
        self.assertIsNone(research.usual(page("1 thousand", "2 thousand")))

    def test_rivals_lower_the_score(self):
        few = research.score("gta 6 heist", [_short("Best heist ever", 1000)] * 10, "gta 6")
        many = research.score("gta 6 heist", [_short("GTA 6 heist", 1000)] * 20, "gta 6")
        self.assertEqual(few["demand"], many["demand"])
        self.assertGreater(few["score"], many["score"])

    def test_unrelated_results_are_not_demand(self):
        self.assertIsNone(research.score("gta 6 heist", [_short("Cooking pasta", 9000)] * 10, "gta 6")["score"])

    def test_shared_tags_only(self):
        shorts = [{"tags": ["GTA VI", "only here"]}, {"tags": ["#gta vi"]}]
        self.assertEqual(research.tags(shorts, "gta 6"), [["gta vi", 2]])

    def test_title_checks(self):
        good = research.check_title("GTA 6 heist goes wrong", ["gta 6 heist"], [["gta 6", 3]])
        bad = research.check_title("WHAT JUST HAPPENED HERE", ["gta 6 heist"], [])
        self.assertEqual(good["points"], 100)
        self.assertLess(bad["points"], 50)

    def test_empty_title_is_refused(self):
        with self.assertRaises(ValueError):
            trends.check("  !! ")


if __name__ == "__main__":
    unittest.main()
