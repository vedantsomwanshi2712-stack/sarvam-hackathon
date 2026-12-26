"""Checks the rules of the interview without calling Sarvam (free and fast).

    python -m unittest discover tests
"""
import json
import re
import tempfile
import unittest
from pathlib import Path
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


class InterviewCase(unittest.TestCase):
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
        self.reply("Any job", judged(doing="skip"))  # past the opening question about the job

    def reply(self, text, result):
        with patch.object(brain, "check", return_value=result):
            return self.interview.answer(text)


class TheInterview(InterviewCase):
    def test_it_asks_about_what_is_missing_then_moves_on(self):
        lines = self.reply("I study", judged(background=0.9, strength=0.1, goal=0.2))
        self.assertEqual([x["text"] for x in lines], ["about strength"])
        lines = self.reply("I like maths and want an accounts job", judged(background=0.9, strength=0.9, goal=0.9))
        self.assertEqual(lines[-1]["question"], "proud-of")

    def test_words_of_despair_bring_up_the_help_card_and_are_not_kept(self):
        lines = self.reply("I don't want to live", judged() | {"in_danger": True})
        self.assertEqual((len(lines), lines[0]["care"]), (1, True))
        self.assertEqual(self.interview.answers["introduce-yourself"], "")
        self.assertEqual(self.interview.question, "introduce-yourself")

    def test_a_question_to_kiran_does_not_skip_the_question(self):
        self.reply("Are you a computer?", judged() | {"doing": "question"})
        self.assertEqual(self.interview.question, "introduce-yourself")

    def test_sending_again_after_a_failure_does_not_double_the_answer(self):
        with patch.object(brain, "react", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.reply("I study", judged(background=0.9, strength=0.1))
        self.reply("I study", judged(background=0.9, strength=0.1))
        self.assertEqual(self.interview.answers["introduce-yourself"], "I study")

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


class NeverStuck(InterviewCase):
    def test_the_same_question_to_kiran_twice_is_taken_as_an_answer(self):
        first = self.reply("What does the job involve?", judged(doing="question"))
        self.assertIn("AI", first[0]["text"])
        self.assertEqual(self.interview.answers["introduce-yourself"], "")
        self.reply("I did a BA. What does the job involve?", judged(doing="question"))
        self.assertIn("BA", self.interview.answers["introduce-yourself"])


class TheJob(InterviewCase):
    def setUp(self):
        super().setUp()
        self.interview = Interview("en-IN")

    def name_a_job(self, situation):
        with patch.object(brain, "name_job", return_value="shop assistant"), patch.object(brain, "write_job_question", return_value=situation):
            lines = self.reply("I want to work in a shop", judged(job=0.9))
            [writing.result() for _, writing in self.interview.coming.values()]
        return lines

    def test_kiran_asks_which_job_first_and_it_is_not_counted_as_a_question(self):
        first = self.interview.start()[-1]
        self.assertEqual((first["question"], first["step"], first["steps"]), ("what-job", 0, 5))
        self.assertEqual(self.name_a_job("A shelf is empty. What would you do?")[-1]["step"], 1)

    def test_a_situation_from_the_job_replaces_a_general_question(self):
        self.name_a_job("A shelf is empty. What would you do?")
        self.reply("", judged(doing="skip"))
        lines = self.reply("", judged(doing="skip"))
        self.assertEqual(lines[-1]["text"], "A shelf is empty. What would you do?")
        self.assertEqual(lines[-1]["steps"], 5)

    def test_a_pasted_advert_gives_two_questions_and_is_not_an_answer(self):
        with patch.object(brain, "is_advert", return_value=True):
            self.name_a_job("A question from the advert?")
        self.reply("", judged(doing="skip"))
        self.assertEqual(self.interview.question, "job-skill")
        self.reply("", judged(doing="skip"))
        self.assertEqual(self.interview.question, "on-the-job")
        self.assertEqual("".join(self.interview.answers.values()), "")

    def test_the_general_question_stays_when_no_good_situation_was_written(self):
        self.name_a_job("")
        self.reply("", judged(doing="skip"))
        self.assertEqual(self.reply("", judged(doing="skip"))[-1]["question"], "problem-at-work")

    def test_only_hard_answers_go_into_the_message_for_an_employer(self):
        self.interview.answers |= {"introduce-yourself": "I live in Pune", "ask-for-support": "I need captions"}
        with patch.object(brain, "write_request", return_value=None) as write:
            self.interview.employer_message()
            self.interview.employer_message()
        write.assert_called_once()
        self.assertEqual(write.call_args.args[0], ["I need captions"])


class HardMoments(unittest.TestCase):
    def test_each_setup_gets_its_own_and_a_whole_interview_stays_at_five(self):
        general = ["manage-with-disability", "ask-for-support"]
        for setup in brain.SETUPS["setups"]:
            order = Interview("en-IN", practice="hard", setup=setup["id"]).order
            self.assertEqual(order[:2], general)
            self.assertEqual(len(order), 2 if setup["id"] == "none" else 4, setup["id"])
            self.assertEqual(len(Interview("en-IN", setup=setup["id"]).order), 5)


class PushingBack(InterviewCase):
    def setUp(self):
        super().setUp()
        self.interview = Interview("en-IN", practice="hard", setup="deaf")
        self.interview.at = self.interview.order.index("no-interpreter")

    def test_the_interviewer_pushes_back_once_when_someone_asks_for_support(self):
        strong = judged(request=0.9, way_forward=0.9) | {"push": True}
        self.assertEqual(self.reply("I need an interpreter", strong)[-1]["text"], brain.QUESTIONS["no-interpreter"]["push"])
        self.assertEqual(self.reply("I still need one", judged(request=0.9, way_forward=0.9, holds=0.9) | {"push": True})[-1]["question"], "phone-calls")
        self.assertEqual(self.interview.answers["no-interpreter"], "I need an interpreter I still need one")

    def test_giving_in_is_never_praised(self):
        self.reply("I need an interpreter", judged(request=0.9, way_forward=0.9) | {"push": True})
        lines = self.reply("Sorry, it is fine", judged(request=0.9, way_forward=0.9, holds=0.1) | {"push": True})
        self.assertEqual(lines[0]["text"], brain.SCRIPT["gave_in"])

    def test_the_notes_show_the_question_as_it_was_asked(self):
        with patch.object(brain, "write_note", return_value=None):
            [note] = brain.write_notes([(brain.after_push("no-interpreter"), "I need one", {})], "en-IN", False)
        self.assertEqual(note["question"], brain.QUESTIONS["no-interpreter"]["ask"])

    def test_nobody_is_pushed_when_they_asked_for_nothing_or_in_a_whole_interview(self):
        self.assertNotIn("push", self.reply("I can lip-read", judged(request=0.9, way_forward=0.9) | {"push": False})[0])
        self.assertEqual(self.interview.pushed, {})
        whole = Interview("en-IN")
        whole.asking_job, whole.at = False, whole.order.index("ask-for-support")
        with patch.object(brain, "check", return_value=judged(request=0.9, reason=0.9) | {"push": True}):
            whole.answer("I need captions")
        self.assertEqual(whole.pushed, {})


class PractiseNext(InterviewCase):
    def test_the_answer_with_most_missing_comes_first_and_a_full_one_never(self):
        i = self.interview
        i.at = 4
        for q, points in (("introduce-yourself", {"a": 0.9, "b": 0.9}), ("proud-of", {"a": 0.1, "b": 0.9}), ("ask-for-support", {"a": 0.9, "b": 0.1})):
            i.answers[q], i.points[q], i.written[q] = "words", points, {"note": {"add_next": "x"}}
        self.assertEqual(i.practise_next(), "ask-for-support")
        i.tries["ask-for-support"] = ("better", {"a": 0.9, "b": 0.9})
        self.assertEqual(i.practise_next(), "proud-of")
        i.points["proud-of"] = {"a": 0.9}
        self.assertIsNone(i.practise_next())


class SignedQuestions(unittest.TestCase):
    def test_a_sign_nobody_checked_is_never_shown(self):
        with tempfile.TemporaryDirectory() as folder:
            clips = Path(folder) / "web" / "signing" / "clips"
            clips.mkdir(parents=True)
            (clips / "index.json").write_text('[{"id": "salary", "checked": true}, {"id": "shifts", "checked": false}]')
            with patch.object(brain, "CONTENT", Path(folder) / "content"), patch.dict("os.environ", {"SHOW_UNCHECKED_SIGNS": ""}):
                interview = Interview("en-IN", practice="signed")
        self.assertEqual(interview.order, ["signed-salary"])


class PractisingAgain(InterviewCase):
    def test_a_second_answer_goes_back_to_the_notes(self):
        self.reply("I study", judged(background=0.9, strength=0.9, goal=0.9))
        lines = self.interview.try_again("introduce-yourself")
        self.assertEqual((lines[0]["question"], lines[0]["steps"]), ("introduce-yourself", 1))
        lines = self.reply("I study accounts", judged(background=0.9))
        self.assertTrue(lines[-1]["finished"])
        self.assertEqual(self.interview.answers["introduce-yourself"], "I study")
        self.assertEqual(self.interview.tries["introduce-yourself"][0], "I study accounts")

    def test_notes_are_written_once_and_the_change_is_added(self):
        self.reply("I study", judged(background=0.9, strength=0.9, goal=0.9))
        note = {"came_through": "You study.", "quote": "", "add_next": "Say why.", "try_saying": ""}
        with patch.object(brain, "write_note", return_value=note) as write:
            self.interview.notes()
            self.interview.try_again("introduce-yourself")
            self.reply("I study accounts", judged(background=0.9))
            with patch.object(brain, "write_change", return_value="You said what you study."):
                again = self.interview.notes()[0]["again"]
        self.assertEqual(write.call_count, 1)
        self.assertEqual(again, {"answer": "I study accounts", "change": "You said what you study."})

    def test_changing_your_mind_keeps_the_old_notes(self):
        self.reply("I study", judged(background=0.9, strength=0.9, goal=0.9))
        self.interview.try_again("introduce-yourself")
        self.assertTrue(self.reply("Skip", judged("skip"))[-1]["finished"])
        self.assertEqual(self.interview.tries, {})


class TheName(unittest.TestCase):
    def hello(self, name):
        return Interview("en-IN", name=name).start()[0]["text"]

    def test_kiran_uses_the_name(self):
        self.assertTrue(self.hello(" Asha ").startswith("Hello Asha, I'm Kiran."))
        self.assertIn("ज़ुबैदा", self.hello("ज़ुबैदा"))

    def test_no_name_is_fine(self):
        for name in ("", "   ", "123", "{}"):
            self.assertTrue(self.hello(name).startswith("Hello, I'm Kiran."), name)

    def test_only_letters_are_said(self):
        self.assertTrue(self.hello("Asha <b>{steps}").startswith("Hello Asha b steps, I'm Kiran."))


class TheWordsOnScreen(unittest.TestCase):
    def test_every_language_has_every_line_with_its_blanks(self):
        root = brain.CONTENT.parent
        screen = json.loads((brain.CONTENT / "words" / "en-IN.json").read_text(encoding="utf-8"))["screen"]
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        needed = set(screen) | set(re.findall(r"data-t>([^<]+)<", page))
        needed |= {s[k] for s in brain.SETUPS["setups"] for k in ("name", "about")}
        needed |= {q[k] for q in brain.SCRIPT["questions"] for k in ("ask", "easy", "push") if k in q}
        needed |= {brain.SCRIPT[k] for k in ("greeting", "greeting_named", "hard_greeting", "closing", "skip", "thanks", "tried")}
        for code in set(brain.LANGUAGES) - {"en-IN"}:
            words = brain.WORDS[code]
            self.assertEqual(needed - set(words), set(), code)
            for english, said in words.items():
                self.assertEqual(sorted(re.findall(r"{.*?}", english)), sorted(re.findall(r"{.*?}", said)), (code, english))
                self.assertRegex(said, "[\u0900-\u0dff]", (code, english))
            self.assertEqual(words["I'm done"], brain.LANGUAGES[code]["done"])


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
