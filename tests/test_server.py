"""Checks the limits that protect the credits, without calling Sarvam.

    python -m unittest discover tests
"""
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from coach import server
from coach.interview import Interview


class TheSigningPages(unittest.TestCase):
    def test_visitors_cannot_open_the_pages_with_unchecked_signs(self):
        site = TestClient(server.app)
        for shown, status in (("", 404), ("1", 200)):
            with patch.dict("os.environ", {"SHOW_UNCHECKED_SIGNS": shown}):
                for page in ("/signing/", "/signing/index.html", "/signing/check.html", "/signing/words.html",
                             "http://testserver//signing/check.html", "/fonts/%2e%2e/signing/check.html", "/signing//check.html"):
                    self.assertEqual(site.get(page).status_code, status, page)
                self.assertEqual(site.get("/signing/motion.js").status_code, 200)


class TheSavedFiles(unittest.TestCase):
    def test_a_returning_visitor_gets_the_new_page_after_an_update(self):
        site = TestClient(server.app)
        for page in ("/", "/app.js", "/style.css"):
            first = site.get(page)
            self.assertEqual(first.headers["cache-control"], "no-cache", page)
            again = site.get(page, headers={"If-None-Match": first.headers["etag"]})
            self.assertEqual(again.status_code, 304, page)  # unchanged, so not downloaded again
        self.assertIn("max-age", site.get("/character/character.glb").headers["cache-control"])


class TheLimits(unittest.TestCase):
    def setUp(self):
        for name, value in (("limit", 60.0), ("each", 20.0), ("spent", 0.0), ("day", None)):
            patcher = patch.object(server.Budget, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.interview = Interview("en-IN")

    def test_the_day_stops_new_interviews_but_lets_people_finish(self):
        server.Budget.add(60)
        with self.assertRaises(HTTPException) as stopped:
            server.start(server.Start(language="en-IN"))
        self.assertEqual(stopped.exception.status_code, 503)
        server.Budget.check(self.interview, may_finish=True)

    def test_one_interview_cannot_use_up_the_day(self):
        server.Budget.add(20, self.interview)
        with self.assertRaises(HTTPException):
            server.Budget.check(self.interview, may_finish=True)
        server.Budget.check(Interview("en-IN"))

    def test_the_limit_starts_again_the_next_day(self):
        server.Budget.add(60)
        server.Budget.day = None
        server.Budget.check()


if __name__ == "__main__":
    unittest.main()
