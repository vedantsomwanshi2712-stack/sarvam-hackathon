"""Checks the limits that protect the credits, without calling Sarvam.

    python -m unittest discover tests
"""
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from coach import server
from coach.interview import Interview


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
