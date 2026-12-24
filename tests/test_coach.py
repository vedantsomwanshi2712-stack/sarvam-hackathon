"""Checks the rules of the interview without calling Sarvam (free and fast).

    python -m unittest discover tests
"""
import unittest
from unittest.mock import patch

from coach import brain
from coach.interview import Interview


def judged(doing="answer", **points):
    return {"doing": doing, "points": points}


class EndingATurn(unittest.TestCase):
    def test_the_phrase_ends_the_turn_and_is_removed(self):
        self.assertEqual(brain.ends_turn("I trained the team. That is my answer.", "en-IN"), (True, "I trained the team"))
        self.assertEqual(brain.ends_turn("मैंने काम किया। मेरा जवाब पूरा हुआ।", "hi-IN"), (True, "मैंने काम किया"))

    def test_ordinary_words_do_not_end_the_turn(self):
        for text in ("I am done with college", "My answer to that problem was a new list", "", "That is my"):
            self.assertFalse(brain.ends_turn(text, "en-IN")[0], text)

    def test_every_language_has_its_own_phrase(self):
        for code, language in brain.LANGUAGES.items():
            self.assertTrue(brain.ends_turn(language["done"], code)[0], code)


class TheInterview(unittest.TestCase):
    def setUp(self):
        for target, value in (
            ("in_language", lambda text, *_: text),
            ("react", lambda q, a, missing, *_: f"about {missing}" if missing else "I see."),
        ):
            patcher = patch.object(brain, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.interview = Interview("en-IN")
        self.interview.start()

    def reply(self, text, result):
        with patch.object(brain, "check", return_value=result):
            return self.interview.answer(text)

    def test_it_asks_about_what_is_missing_then_moves_on(self):
        lines = self.reply("I study", judged(background=0.9, strength=0.1, goal=0.2))
        self.assertEqual([x["text"] for x in lines], ["about strength"])
        lines = self.reply("I like maths and want an accounts job", judged(background=0.9, strength=0.9, goal=0.9))
        self.assertEqual(lines[-1]["question"], "proud-of")

    def test_it_never_asks_more_than_two_follow_ups(self):
        for _ in range(brain.MAX_FOLLOW_UPS):
            self.assertEqual(self.interview.question, "introduce-yourself")
            self.reply("Hm", judged(background=0.1))
        self.reply("Hm", judged(background=0.1))
        self.assertEqual(self.interview.question, "proud-of")

    def test_saying_no_more_is_respected(self):
        self.reply("I study", judged(background=0.9, goal=0.1))
        self.reply("That is all I want to say", judged("enough", background=0.9, goal=0.1))
        self.assertEqual(self.interview.question, "proud-of")
        self.assertEqual(self.interview.answers["introduce-yourself"], "I study")

    def test_asking_again_keeps_the_question_and_makes_it_simpler(self):
        lines = self.reply("Sorry, what?", judged("repeat"))
        self.assertEqual(lines[0]["text"], brain.QUESTIONS["introduce-yourself"]["easy"])
        self.assertEqual(self.interview.question, "introduce-yourself")

    def test_skipping_leaves_no_answer_and_the_end_is_reached(self):
        for _ in self.interview.order:
            lines = self.reply("Skip", judged("skip"))
        self.assertTrue(lines[-1]["finished"])
        self.assertFalse(any(self.interview.answers.values()))


class TheNotes(unittest.TestCase):
    NOTE = '{"came_through": "You trained people.", "quote": "%s", "add_next": "Say the result.", "try_saying": ""}'

    def write(self, quote, manner=(False,)):
        with patch.object(brain, "think", return_value=self.NOTE % quote), patch.object(brain, "about_manner", side_effect=manner):
            return brain.write_note("proud-of", "I trained twenty people", {"result": 0.1}, "en-IN", False)

    def test_a_made_up_quote_is_removed(self):
        self.assertEqual(self.write("I trained twenty people")["quote"], "I trained twenty people")
        self.assertEqual(self.write("I led the whole company")["quote"], "")

    def test_a_note_about_how_someone_speaks_is_never_shown(self):
        self.assertIsNone(self.write("trained", manner=(True, True)))


if __name__ == "__main__":
    unittest.main()
