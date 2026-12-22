"""The server starts, answers, and refuses requests from other sites."""
import unittest

from fastapi.testclient import TestClient

from studio import db, server


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init()
        cls.client = TestClient(server.app, base_url="http://127.0.0.1:8765")          # not entered: no background work starts

    def test_health(self):
        self.assertTrue(self.client.get("/healthz").json()["ok"])

    def test_pages(self):
        for path in ("/app", "/app/trends", "/app/panel", "/app/central"):
            with self.subTest(path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_another_site_cannot_write(self):
        r = self.client.post("/api/trends/topics", json={"topics": ["x"]}, headers={"Origin": "https://evil.example"})
        self.assertIn(r.status_code, (400, 403))


if __name__ == "__main__":
    unittest.main()
