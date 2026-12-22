"""The Central: one clip per account, one approval, one link, and nothing sent twice."""
import time
import unittest
from unittest import mock

from studio import accounts, alerts, central, config, creators, ctx, jobs, posting, window_accounts

A, B, NO_AI = "aaaaaaaa", "bbbbbbbb", "cccccccc"


def _campaign(key, name, brief=""):
    return {"key": key, "id": "00000000-0000-4000-8000-000000000000", "name": name, "thumb": "", "rate": 1, "url": "", "brief": brief, "ready": True}


class Central(unittest.TestCase):
    def setUp(self):
        lib = [_campaign(A, "A"), _campaign(B, "B"), _campaign(NO_AI, "No AI", "AI edits are not allowed.")]
        done = [{"id": f"j{i}", "campaign": c["key"], "creator": None, "title": "v", "dir": str(config.DATA_DIR), "clips": [
            {"id": f"c{n}", "status": "done", "file": "f.mp4", "title": f"{c['name']}{n}", "score": 90 - n} for n in range(4)]} for i, c in enumerate(lib)]
        accs = [{"id": f"yw_{i}", "platform": "youtube", "name": f"Y{i}", "detail": "@y", "profile": "contas"} for i in range(3)]
        accs.append({"id": "tw_1", "platform": "tiktok", "name": "T", "detail": "@t", "profile": "contas"})
        self.accounts, self.notes, self.sent, self.fail, self.public = accs, [], [], [], {}

        def submit(_campaign_id, url, go=True):
            if self.fail:
                raise self.fail.pop(0)
            self.sent.append(url)

        def find(rows, key, value):
            return next((r for r in rows if r[key] == value), None)
        for target, name, new in (
                (creators, "lib_all", lambda: lib), (creators, "campaign", lambda _, k: find(lib, "key", k)),
                (jobs, "list_jobs", lambda: done), (jobs, "get", lambda i: find(done, "id", i)), (jobs, "save", lambda j: None),
                (alerts, "notify", lambda t, kind="": self.notes.append(t)),
                (accounts, "list_accounts", lambda: accs), (accounts, "get", lambda i: find(accs, "id", i)),
                (window_accounts, "submit_link", submit), (central, "_public", lambda p: self.public[p["id"]])):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        posting._posts.clear()
        user = ctx.as_user("u_local")
        user.__enter__()
        self.addCleanup(user.__exit__, None, None, None)
        central._write({})
        central.set_campaign(A, ok=True, platforms=["youtube", "tiktok"])
        central.set_campaign(B, ok=True, platforms=["tiktok"])

    def _plan(self):
        return central.plan([A, B], [a["id"] for a in self.accounts], gap=20, each=2)["rows"]

    def _sign_in(self):
        d = central._read()
        central._me(d)["content"] = 1
        central._write(d)

    def _posted(self, n):
        self._sign_in()
        central.approve(self._plan())
        now, rows = time.time(), posting._posts[:n]
        for i, p in enumerate(rows):
            p.update(status="posted", posted_at=now, url=f"u{i}", remote_id=str(i))
            self.public[p["id"]] = (True, now, "")
        return rows, now

    def test_campaign_that_bans_ai_cannot_be_turned_on(self):
        with self.assertRaisesRegex(Exception, "does not allow AI"):
            central.set_campaign(NO_AI, ok=True, platforms=["youtube"])

    def test_plan_uses_each_clip_once_and_spaces_the_posts(self):
        rows = self._plan()
        self.assertTrue(rows)
        self.assertEqual(len({(r["job"], r["clip"]) for r in rows}), len(rows))
        self.assertTrue(all(r["platform"] == "tiktok" for r in rows if r["campaign"] == B))
        at = [r["at"] for r in rows]
        self.assertTrue(all(b - a >= 1199 for a, b in zip(at, at[1:])))

    def test_clip_marked_as_used_stays_out(self):
        central.mark(["j0/c0"], True)
        self.assertNotIn(("j0", "c0"), {(r["job"], r["clip"]) for r in self._plan()})

    def test_approval_needs_the_sign_in(self):
        with self.assertRaisesRegex(Exception, "Sign in"):
            central.approve(self._plan())
        self.assertFalse(posting._posts)

    def test_one_bad_row_refuses_the_whole_plan(self):
        self._sign_in()
        rows = self._plan()
        with self.assertRaisesRegex(Exception, "already used"):
            central.approve([dict(rows[0]), dict(rows[0], account="tw_1")])
        self.assertFalse(posting._posts)

    def test_approving_twice_is_refused(self):
        self._sign_in()
        rows = self._plan()
        self.assertEqual(central.approve(rows), len(rows))
        with self.assertRaisesRegex(Exception, "already used"):
            central.approve(rows)
        self.assertEqual(len(posting._posts), len(rows))

    def test_link_goes_out_once_and_only_when_public_and_in_time(self):
        rows, now = self._posted(3)
        self.public[rows[1]["id"]] = (False, now, "status_reviewing")
        self.public[rows[2]["id"]] = (True, now - 1800, "")
        central._round()
        central._round()
        self.assertEqual([p["link"]["state"] for p in rows], ["sent", "wait", "late"])
        self.assertEqual(self.sent, ["u0"])

    def test_failure_before_the_button_is_tried_again(self):
        rows, _ = self._posted(1)
        self.fail = [window_accounts.NotSent("a"), window_accounts.NotSent("b")]
        for _ in range(3):
            central._round()
            rows[0]["link"].pop("next", None)          # the wait between two tries
        self.assertEqual((rows[0]["link"]["state"], self.sent), ("sent", ["u0"]))

    def test_link_keeps_trying_until_the_time_is_over_and_says_when_signed_out(self):
        rows, _ = self._posted(1)
        self.fail = [window_accounts.SignedOut("signed out")] * 5
        for _ in range(5):
            central._round()
            central._round()                           # too soon: nothing is tried
            rows[0]["link"].pop("next", None)
        self.assertEqual((rows[0]["link"]["state"], rows[0]["link"]["tries"], central.state()["signed_in"]), ("wait", 5, False))
        self.assertEqual(len(self.notes), 2)           # signed out, and the third try
        central._round()
        self.assertEqual(rows[0]["link"]["state"], "sent")

    def test_clip_that_may_be_up_stays_out_until_it_is_freed(self):
        self._sign_in()
        rows = self._plan()
        central.approve(rows)
        posting._posts[0].update(status="failed", doubt=True)
        k = f"{rows[0]['job']}/{rows[0]['clip']}"
        self.assertEqual(central._taken(central._me(central._read()))[k], "check")
        central.mark([k], False)
        self.assertNotIn(k, central._taken(central._me(central._read())))

    def test_plan_read_for_a_while_moves_as_a_whole(self):
        self._sign_in()
        rows = [{**r, "at": r["at"] - 420} for r in self._plan()]
        central.approve(rows)
        due = sorted(p["due_at"] for p in posting._posts)
        self.assertGreaterEqual(due[0], time.time())
        self.assertAlmostEqual(due[1] - due[0], rows[1]["at"] - rows[0]["at"], delta=1)

    def test_doubt_after_the_button_is_never_repeated(self):
        rows, _ = self._posted(1)
        self.fail = [RuntimeError("no answer")]
        central._round()
        central._round()
        self.assertEqual((rows[0]["link"]["state"], self.sent), ("check", []))

    def test_rules_that_ban_ai_are_recognised(self):
        for text, banned in {"No AI edits": True, "AI content = ban": True, "Proibido IA": True, "Main clip must be fun": False,
                             "Do not say earnings. Available again": False, "Edits with captions are fine": False}.items():
            with self.subTest(text):
                self.assertEqual(bool(central._NO_AI.search(text)), banned)


if __name__ == "__main__":
    unittest.main()
