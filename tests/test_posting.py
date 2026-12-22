"""The post queue: a clip never goes out twice, whatever stops half way."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import httpx

from studio import accounts, alerts, creators, ctx, disk, jobs, metrics, posting, trends, window_accounts


class Posting(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.job = {"id": "j", "creator": None, "dir": str(self.dir), "clips": [{"id": "c", "status": "done", "file": "f.mp4", "title": "T"}]}
        accs = {k: {"id": k, "platform": "tiktok", "name": k, "profile": "contas", "handle": k} for k in ("a", "b")}
        self.notes, self.paused = [], False
        for target, name, new in (
                (posting, "_FILE", self.dir / "posts.json"), (jobs, "get", lambda i: self.job), (jobs, "save", lambda j: None),
                (accounts, "get", accs.get), (accounts, "settings", lambda: {"paused": self.paused}), (creators, "get", lambda i: None),
                (creators, "log", mock.Mock(side_effect=OSError("disk full"))), (alerts, "notify", lambda t, kind="": self.notes.append(t))):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        posting._posts.clear()
        self.addCleanup(posting._posts.clear)
        user = ctx.as_user("u_local")
        user.__enter__()
        self.addCleanup(user.__exit__, None, None, None)

    def _post(self, account="a", **link):
        return posting.enqueue(self.job, self.job["clips"][0], [account], now=True, link=link or None)[0]

    def _upload(self, result):
        return mock.patch.object(window_accounts, "tiktok_upload", mock.Mock(**({"side_effect": result} if isinstance(result, Exception) else {"return_value": result})))

    def test_posting_is_on_the_disk_before_anything_is_sent(self):
        p, seen = self._post(), []

        def sleep(_):                    # one turn of the loop, then out
            if seen:
                raise KeyboardInterrupt
            seen.append(1)
        with mock.patch.object(posting.time, "sleep", sleep), mock.patch.object(posting.threading, "Thread") as thread:
            thread.side_effect = lambda **k: mock.Mock(start=lambda: seen.append(json.loads(posting._FILE.read_text())[0]["status"]))
            with self.assertRaises(KeyboardInterrupt):
                posting._run()
        self.assertEqual((p["status"], seen[1:]), ("posting", ["posting"]))

    def test_closed_half_way_waits_for_a_person(self):
        p = self._post()
        p["status"] = "posting"
        with mock.patch.object(posting.threading, "Thread"), mock.patch.object(jobs, "on_clip_ready", []):
            posting.start()
        self.assertEqual((p["status"], p["doubt"]), ("failed", True))

    def test_unknown_end_is_not_repeated_and_a_failed_note_changes_nothing(self):
        p = self._post()
        with self._upload(window_accounts.Uploaded("maybe")):
            posting._post(p)
        self.assertEqual((p["status"], p["doubt"]), ("failed", True))
        p.update(status="posting", doubt=False)
        with self._upload(("1", "u")):
            posting._post(p)                       # writing the note fails (see setUp)
        self.assertEqual(p["status"], "posted")

    def test_wrong_account_leaves_no_doubt(self):
        p = self._post()
        with self._upload(window_accounts.Refused("another account")):
            posting._post(p)
        self.assertEqual((p["status"], p["doubt"]), ("failed", False))

    def test_open_sign_in_window_spends_no_try(self):
        p = self._post()
        for _ in range(4):
            with self._upload(window_accounts.WindowBusy("open")):
                posting._post(p)
        self.assertEqual((p["status"], p["tries"], len(self.notes)), ("scheduled", 0, 1))

    def test_retry_is_refused_when_the_clip_went_out_through_another_post(self):
        p = self._post(campaign="x", state="wait")
        posting.cancel(p["id"])
        q = self._post("b", campaign="x", state="wait")
        with self.assertRaisesRegex(ValueError, "already posted, waiting"):
            posting.retry(p["id"])
        posting.cancel(q["id"])
        posting.retry(p["id"])
        self.assertEqual(p["status"], "scheduled")

    def test_damaged_file_stops_the_queue_and_is_left_as_it_is(self):
        posting._FILE.write_text("[{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "damaged"):
            disk.read(posting._FILE, [])
        with mock.patch.object(posting, "_broken", "damaged"):
            with self.assertRaisesRegex(ValueError, "stopped"):
                self._post()
            with self.assertRaisesRegex(ValueError, "stopped"):
                posting._save()
        self.assertEqual(posting._FILE.read_text(encoding="utf-8"), "[{")
        self.assertEqual(disk.read(self.dir / "none.json", {"new": 1}), {"new": 1})

    def test_paused_posts_do_not_hold_up_the_panel_and_keep_their_distance_after(self):
        p = self._post()
        self.assertTrue(metrics._post_soon())
        self.paused = True
        self.assertTrue(metrics._post_soon())      # "Post now" still goes
        p["now"] = False
        self.assertFalse(metrics._post_soon())
        late = [{"due_at": time.time() - 900 + i} for i in range(3)]
        posting.spread(late)
        at = [x["due_at"] for x in late]
        self.assertTrue(at[0] > time.time() and all(b - a > 1190 for a, b in zip(at, at[1:])))

    def test_last_step_without_an_answer_is_uncertain(self):
        def lost():
            raise httpx.ReadTimeout("x")
        for send in (lost, lambda: httpx.Response(503)):
            with self.assertRaises(accounts.Uncertain):
                accounts._last_step(send, "Uploading")
        self.assertEqual(accounts._last_step(lambda: httpx.Response(400), "Uploading").status_code, 400)

    def test_numbers_stay_when_youtube_does_not_answer(self):
        with ctx.as_user("u_trends"):
            trends._change("u_trends", topics=["cats"], at=5, by={"cats": {"scores": [{"phrase": "cats", "score": 40}]}})
            with mock.patch.object(trends, "_youtube", lambda t: {}), mock.patch.object(trends, "_shorts", lambda t: None), \
                    mock.patch.object(trends, "_tiktok", lambda n: ({}, {})):
                self.assertIn("did not answer", trends._round("u_trends"))
            d = trends._read("u_trends")
        self.assertEqual((d["at"], d["by"]["cats"]["scores"][0]["score"]), (5, 40))


if __name__ == "__main__":
    unittest.main()
