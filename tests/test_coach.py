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
            ("write_follow_up", lambda q, a, missing, *_: f"about {missing}"),
        ):
            patcher = patch.object(brain, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        choice = patch("coach.interview.random.choice", lambda options: options[0])  # the same questions every time
        choice.start()
        self.addCleanup(choice.stop)
        self.interview = Interview("en-IN")
        self.interview.start()
        self.reply("Any job", judged(doing="skip"))  # past the opening question about the job

    def reply(self, text, result):
        with patch.object(brain, "check", return_value=result):
            return self.interview.answer(text)


class TheInterview(InterviewCase):
    def test_it_asks_about_what_is_missing_then_moves_on(self):
        lines = self.reply("I study", judged(background=0.1, strength=0.9))
        self.assertEqual([x["text"] for x in lines], ["about background"])
        lines = self.reply("I like maths and want an accounts job", judged(background=0.9, strength=0.9, goal=0.9))
        self.assertEqual(lines[-1]["question"], "work-you-would-like")

    def test_words_of_despair_bring_up_the_help_card_and_are_not_kept(self):
        lines = self.reply("I don't want to live", judged() | {"in_danger": True})
        self.assertEqual((len(lines), lines[0]["care"]), (1, True))
        self.assertEqual(self.interview.answers["introduce-yourself"], "")
        self.assertEqual(self.interview.question, "introduce-yourself")

    def test_a_question_to_kiran_does_not_skip_the_question(self):
        self.reply("Are you a computer?", judged() | {"doing": "question"})
        self.assertEqual(self.interview.question, "introduce-yourself")

    def test_sending_again_after_a_failure_does_not_double_the_answer(self):
        with patch.object(brain, "write_follow_up", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.reply("I study", judged(background=0.1, strength=0.9))
        self.reply("I study", judged(background=0.1, strength=0.9))
        self.assertEqual(self.interview.answers["introduce-yourself"], "I study")

    def test_it_never_asks_more_follow_ups_than_allowed(self):
        for _ in range(brain.MAX_FOLLOW_UPS):
            self.assertEqual(self.interview.question, "introduce-yourself")
            self.reply("Hm", judged(background=0.1))
        self.reply("Hm", judged(background=0.1))
        self.assertEqual(self.interview.question, "work-you-would-like")

    def test_saying_no_more_is_respected(self):
        self.reply("I study", judged(background=0.9, goal=0.1))
        self.reply("That is all I want to say", judged("enough", background=0.9, goal=0.1))
        self.assertEqual(self.interview.question, "work-you-would-like")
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


class NoRepeats(unittest.TestCase):
    def follow_up(self, practice):
        """What Kiran says after an answer that leaves out the person's strengths."""
        interview = Interview("en-IN", practice=practice)
        interview.asking_job, interview.order = False, ["introduce-yourself", "strengths"] if practice == "short" else ["introduce-yourself", "free-time"]
        interview.answers = {q: "" for q in interview.order}
        with patch.object(brain, "check", return_value=judged(background=0.9, strength=0.1)), patch.object(brain, "write_follow_up", lambda q, a, missing, *_: f"about {missing}"):
            return interview.answer("I finished class 12")[-1]

    def test_no_follow_up_asks_what_another_question_asks(self):
        self.assertEqual(self.follow_up("short")["question"], "strengths")
        self.assertEqual(self.follow_up("all")["text"], "about strength")

    def test_the_questions_named_in_asked_in_exist(self):
        for q in brain.SCRIPT["questions"]:
            for point, other in q.get("asked_in", {}).items():
                self.assertIn(point, q["points"])
                self.assertIn(other, brain.QUESTIONS)


class HelpToStart(InterviewCase):
    def test_help_makes_the_question_simpler_and_gives_ways_to_start(self):
        self.interview.order[0] = "strengths"
        found = self.interview.help()
        self.assertEqual(found["simple"], "What are you good at?")
        self.assertEqual([w["start"] for w in found["ways"]], ["One of my strengths is …", "This helped me when …"])
        self.assertEqual(self.interview.question, "strengths")  # still the same turn

    def test_after_a_follow_up_the_help_is_about_that(self):
        self.reply("I study", judged(background=0.1, strength=0.9))
        found = self.interview.help()
        self.assertEqual([w["start"] for w in found["ways"]], ["My studies and work so far are …"])

    def test_every_question_has_a_way_to_start_for_every_point(self):
        for q in brain.SCRIPT["questions"]:
            self.assertLessEqual(set(q["start"]), set(q["points"]), q["id"])
            if q["id"] != "what-job":
                self.assertEqual(set(q["start"]), set(q["points"]), q["id"])


class InEnglish(InterviewCase):
    def test_a_second_language_gets_the_question_and_never_the_name(self):
        interview = Interview("en-IN", practice="short", name="Asha")
        lines = interview.start()
        self.assertEqual([l["asks"] for l in lines], [False, True])
        with patch.object(brain, "translate", return_value="X") as translate:
            self.assertIsNone(interview.in_second_language(0, "ur-IN"))
            self.assertEqual(interview.in_second_language(1, "ur-IN"), {"text": "X", "translated": True})
        self.assertNotIn("Asha", str(translate.call_args))
        self.assertEqual(translate.call_args.args[0], brain.QUESTIONS[interview.question]["ask"])  # no thanks or greeting either

    def test_the_polite_sentence_in_front_is_cut_off_again(self):
        for said, shown in (("شکریہ، جناب۔ آپ کیا کریں گے؟", "آپ کیا کریں گے؟"), ("धन्यवाद, सर। तपाईं के गर्नुहुन्छ?", "तपाईं के गर्नुहुन्छ?")):
            with patch.object(brain, "translate", return_value=said):
                self.assertEqual(brain.in_second_language(f"What? {said}", "en-IN", "ur-IN"), shown)

    def test_a_polite_sentence_goes_first_in_every_language(self):
        for code, language in brain.LANGUAGES.items():
            with patch.object(brain, "translate", return_value="شکریہ، جناب۔ آپ؟") as translate:
                self.assertEqual(brain.in_second_language("A follow-up?", code, "ur-IN"), "آپ؟")
            self.assertEqual(translate.call_args.args[0], f"{language['polite']} A follow-up?")

    def test_an_answer_without_a_note_can_still_be_said_in_english(self):
        self.interview.answers["introduce-yourself"] = "पैकिंग का काम।"
        self.interview.written["introduce-yourself"] = {"note": None}
        with patch.object(brain, "example_in_english", return_value="I do packing work."):
            made = self.interview.in_english("introduce-yourself")
        self.assertEqual(made["text"], "I do packing work.")
        self.assertIn(made["line"], self.interview.english_lines)  # said with the English voice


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
        self.assertEqual((first["question"], first["step"], first["steps"]), ("what-job", 0, 8))
        self.assertEqual(self.name_a_job("A shelf is empty. What would you do?")[-1]["step"], 1)

    def test_a_situation_from_the_job_replaces_a_general_question(self):
        self.name_a_job("A shelf is empty. What would you do?")
        for _ in range(3):
            self.reply("", judged(doing="skip"))
        lines = self.reply("", judged(doing="skip"))
        self.assertTrue(lines[-1]["text"].endswith(" A shelf is empty. What would you do?"))
        self.assertEqual(lines[-1]["steps"], 8)

    def test_a_pasted_job_description_gives_two_questions_and_is_not_an_answer(self):
        with patch.object(brain, "is_job_description", return_value=True):
            self.name_a_job("A question from the job description?")
        for _ in range(3):
            self.reply("", judged(doing="skip"))
        self.assertEqual(self.interview.question, "job-skill")
        self.reply("", judged(doing="skip"))
        self.assertEqual(self.interview.question, "on-the-job")
        self.assertEqual("".join(self.interview.answers.values()), "")

    def test_the_general_question_stays_when_no_good_situation_was_written(self):
        self.name_a_job("")
        for _ in range(3):
            self.reply("", judged(doing="skip"))
        self.assertEqual(self.reply("", judged(doing="skip"))[-1]["question"], "solved-a-problem")

    def test_an_airline_job_gets_a_real_airline_question(self):
        with patch.object(brain, "name_job", return_value="airport customer service"):
            with patch.object(brain, "write_job_question", return_value=""):
                self.reply("Airport job", judged(job=0.9))
            self.assertNotEqual(self.interview.order[4], "bag-over-the-limit")  # not every airport job has passengers
            self.interview = Interview("en-IN")
            self.reply("Airport job", judged(job=0.9, customers=0.9))
        self.assertEqual(self.interview.order[4], "bag-over-the-limit")
        self.assertEqual(self.interview.coming, {})

    def test_only_hard_answers_go_into_the_message_for_an_employer(self):
        self.interview.answers |= {"introduce-yourself": "I live in Pune", "ask-for-support": "I need captions"}
        with patch.object(brain, "write_request", return_value=None) as write:
            self.interview.employer_message()
            self.interview.employer_message()
        write.assert_called_once()
        self.assertEqual(write.call_args.args[0], ["I need captions"])


class Questions(unittest.TestCase):
    def test_a_whole_interview_has_one_question_for_each_place(self):
        for _ in range(20):
            order = Interview("en-IN").order
            self.assertEqual([brain.QUESTIONS[q]["place"] for q in order], [1, 2, 3, 4, 5, 6, 7, 8])

    def test_questions_about_disability_come_only_from_real_interviews(self):
        for q in brain.SCRIPT["questions"]:
            if q["kind"] == "hard":
                self.assertIn("real interviews", q["source"], q["id"])


class TheWholeInterview(unittest.TestCase):
    ANSWERS = [("strengths", "I type fast", {"strength": 0.9, "example": 0.1}), ("why-this-job", "I like computers", {"reason": 0.9})]
    MADE = 'Here it is: {"summary": "You type fast.", "went_well": ["You like computers."], "work_on": ["Add an example."]}'

    def write(self, answers, good=True):
        with patch.object(brain, "think", return_value=self.MADE), patch.object(brain, "feedback_is_good", return_value=good):
            return brain.write_overall(answers, "data entry", "en-IN", False)

    def test_it_says_what_went_well_and_what_to_work_on(self):
        self.assertEqual(self.write(self.ANSWERS), {"summary": "You type fast.", "went_well": ["You like computers."], "work_on": ["Add an example."]})

    def test_nothing_to_work_on_when_nothing_was_missing(self):
        full = [(q, a, {k: 0.9 for k in p}) for q, a, p in self.ANSWERS]
        self.assertEqual(self.write(full)["work_on"], [])

    def test_one_answer_or_unfair_feedback_gives_none(self):
        self.assertIsNone(self.write(self.ANSWERS[:1]))
        self.assertIsNone(self.write(self.ANSWERS, good=False))


class QuestionsThatMakeSense(unittest.TestCase):
    def ids(self, easy=False, job="", facts=()):
        found = set()
        for _ in range(60):
            interview = Interview("en-IN", easy)
            interview.job, interview.facts = job, set(facts)
            found |= set(interview._choose())
        return found

    def test_the_company_and_customers_come_up_only_when_the_job_has_them(self):
        self.assertFalse(self.ids(job="data entry") & {"know-our-company", "why-work-with-us", "good-customer-service", "work-you-would-like"})
        self.assertLessEqual({"know-our-company", "good-customer-service"}, self.ids(job="bank clerk", facts=("company", "customers")))

    def test_the_simple_wording_leaves_out_hard_questions_and_situations(self):
        found = self.ids(easy=True, job="data entry")
        self.assertFalse(found & {"solved-a-problem", "get-better-at", "work-with-others", "understand-the-job"})
        interview = Interview("en-IN", True)
        with patch.object(brain, "check", return_value=judged(job=0.9)), patch.object(brain, "name_job", return_value="airport staff"):
            interview.answer("Airport job")
        self.assertEqual(interview.coming, {})
        self.assertTrue(all(brain.QUESTIONS[q]["kind"] != "job" for q in interview.order))

    def test_every_gap_has_a_follow_up_written_as_a_full_question(self):
        for q in brain.QUESTIONS.values():
            if q["id"] != "what-job":
                self.assertEqual(set(q["ask_about"]), set(q["points"]), q["id"])
                for ask in q["ask_about"].values():
                    self.assertTrue(ask.endswith("?") and ask.count("?") == 1, ask)

    def test_nobody_is_asked_about_salary(self):
        self.assertFalse([q["id"] for q in brain.QUESTIONS.values() if "salary" in q["ask"].lower()])


class ChosenFromTheirAnswers(InterviewCase):
    """What someone says about themselves decides which questions make sense."""

    def introduce(self, practice, *learnt, job=""):
        interview = Interview("en-IN", practice=practice)
        interview.asking_job, interview.job = False, job
        with patch.object(brain, "check", return_value=judged(background=0.9, strength=0.9) | {"learnt": dict.fromkeys(learnt, True)}):
            interview.answer("About me")
        return interview

    def test_the_last_job_comes_up_only_for_people_who_had_one(self):
        self.assertEqual(self.introduce("all").order[2], "learnt-in-course")
        self.assertEqual(self.introduce("all", "worked").order[2], "last-job")

    def test_a_question_written_for_their_job_keeps_its_place(self):
        interview = self.interview
        interview.order[3] = "job-skill"
        self.reply("I worked in a shop", judged(background=0.9, strength=0.9) | {"learnt": {"worked": True}})
        self.assertEqual((interview.order[2], interview.order[3], len(interview.order)), ("last-job", "job-skill", 8))

    def test_a_signed_interview_skips_questions_that_do_not_fit(self):
        last_job = {"signed-why-left-job", "signed-after-last-job"}
        self.assertFalse(last_job & set(self.introduce("signed").order))
        self.assertLessEqual(last_job, set(self.introduce("signed", "worked", "left").order))
        self.assertNotIn("signed-after-last-job", self.introduce("signed", "worked", "left", "told_after").order)
        self.assertNotIn("signed-why-this-company", self.introduce("signed").order)

    def test_every_need_is_something_kiran_can_find_out(self):
        known = {"job", "no job", "not worked", "company", "customers"} | {k for q in brain.QUESTIONS.values() for k in q.get("learns", {})}
        for q in brain.QUESTIONS.values():
            self.assertLessEqual({q[k] for k in ("needs", "unless") if k in q}, known, q["id"])

    def test_a_follow_up_that_was_not_understood_is_asked_in_plain_words(self):
        self.reply("I study", judged(background=0.1, strength=0.9))
        lines = self.reply("I don't understand", judged(doing="repeat"))
        self.assertEqual(lines[0]["text"], brain.QUESTIONS["introduce-yourself"]["ask_about"]["background"])

    def test_a_question_back_is_an_answer_at_the_end(self):
        self.interview.at = 7
        lines = self.reply("What are the hours?", judged(question=0.9))
        self.assertIn("real interview", lines[-1]["text"])
        self.assertTrue(lines[-1]["finished"])

    def test_nobody_is_pressed_to_explain_the_support_they_need(self):
        self.interview.at = 6
        self.assertEqual(set(brain.QUESTIONS["ask-for-support"]["points"]), {"request"})
        self.reply("Captions, please", judged(request=0.9))
        self.assertEqual(self.interview.question, "questions-for-us")


class PractiseNext(InterviewCase):
    def test_the_answer_with_most_missing_comes_first_and_a_full_one_never(self):
        i = self.interview
        i.at = 7
        for q, points in (("introduce-yourself", {"a": 0.9, "b": 0.9}), ("work-you-would-like", {"a": 0.1, "b": 0.9}), ("ask-for-support", {"a": 0.9, "b": 0.1})):
            i.answers[q], i.points[q], i.written[q] = "words", points, {"note": {"add_next": "x"}}
        self.assertEqual(i.practise_next(), "ask-for-support")
        i.tries["ask-for-support"] = ("better", {"a": 0.9, "b": 0.9})
        self.assertEqual(i.practise_next(), "work-you-would-like")
        i.points["work-you-would-like"] = {"a": 0.9}
        self.assertIsNone(i.practise_next())


class SignedQuestions(unittest.TestCase):
    def test_a_short_practice_asks_two_questions_and_not_the_job(self):
        for easy in (False, True):
            interview = Interview("en-IN", easy, practice="short")
            self.assertFalse(interview.asking_job)
            self.assertEqual(interview.order, ["introduce-yourself", "strengths"])
            self.assertEqual(interview.start()[-1]["steps"], 2)

    def test_the_words_on_screen_are_the_words_kiran_signs(self):
        clips = brain.CONTENT.parent / "web" / "signing" / "clips"
        approved = {c["id"]: c["label"] for c in json.loads((clips / "index.json").read_text(encoding="utf-8")) if c["checked"] is True}
        signed = [q for q in brain.QUESTIONS.values() if q.get("clip")]
        self.assertTrue(signed)
        for q in signed:
            clip = json.loads((clips / f"{q['clip']}.json").read_text(encoding="utf-8"))
            words = {(text or "").rstrip(".") for text in (q["ask"], q["easy"], clip["says"], approved.get(q["clip"]))}
            self.assertEqual(len(words), 1, words)

    def test_a_sign_nobody_checked_is_never_shown(self):
        with tempfile.TemporaryDirectory() as folder:
            clips = Path(folder) / "web" / "signing" / "clips"
            clips.mkdir(parents=True)
            (clips / "index.json").write_text('[{"id": "relocate", "checked": true}, {"id": "shifts", "checked": false}]')
            with patch.object(brain, "CONTENT", Path(folder) / "content"), patch.dict("os.environ", {"SHOW_UNCHECKED_SIGNS": ""}):
                interview = Interview("en-IN", practice="signed")
        self.assertEqual(interview.order, ["signed-relocate"])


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
        self.assertTrue(self.hello(" Asha ").startswith("Hi Asha, I'm Kiran!"))
        self.assertIn("ज़ुबैदा", self.hello("ज़ुबैदा"))

    def test_no_name_is_fine(self):
        for name in ("", "   ", "123", "{}"):
            self.assertTrue(self.hello(name).startswith("Hi, I'm Kiran!"), name)

    def test_only_letters_are_said(self):
        self.assertTrue(self.hello("Asha <b>{steps}").startswith("Hi Asha b steps, I'm Kiran!"))


class TheWordsOnScreen(unittest.TestCase):
    def test_every_language_has_every_line_with_its_blanks(self):
        root = brain.CONTENT.parent
        screen = json.loads((brain.CONTENT / "words" / "en-IN.json").read_text(encoding="utf-8"))["screen"]
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        needed = set(screen) | set(re.findall(r"data-t>([^<]+)<", page))
        needed |= {s[k] for s in brain.SETUPS["setups"] for k in ("name", "about")}
        needed |= {q[k] for q in brain.SCRIPT["questions"] for k in ("ask", "easy") if k in q}
        needed |= {x for q in brain.SCRIPT["questions"] for k in ("ask_about", "start") for x in q.get(k, {}).values()}
        needed |= {brain.SCRIPT[k] for k in ("help", "asked_back", "greeting", "greeting_named", "hard_greeting", "closing", "skip", "thanks", "tried")}
        for code in set(brain.LANGUAGES) - {"en-IN"}:
            words = brain.WORDS[code]
            self.assertEqual(needed - set(words), set(), code)
            for english, said in words.items():
                if (code, english) == ("hi-IN", "Something to fiddle with"):
                    self.assertEqual(said, "")  # left out on purpose, see LEFT_OUT in tools/translate_words.py
                    continue
                self.assertEqual(sorted(re.findall(r"{.*?}", english)), sorted(re.findall(r"{.*?}", said)), (code, english))
                self.assertRegex(said, "[\u0900-\u0dff]", (code, english))
            self.assertEqual(words["I'm done"], brain.LANGUAGES[code]["done"])


class TheNotes(unittest.TestCase):
    NOTE = '{"came_through": "You trained people.", "quote": "%s", "add_next": "Say the result.", "try_saying": ""}'

    def write(self, quote, good=True):
        with patch.object(brain, "think", return_value=self.NOTE % quote), patch.object(brain, "feedback_is_good", return_value=good):
            return brain.write_note("strengths", "I trained twenty people", {"example": 0.1}, "en-IN", False)

    def test_a_made_up_quote_is_removed(self):
        self.assertEqual(self.write("I trained twenty people")["quote"], "I trained twenty people")
        self.assertEqual(self.write("I led the whole company")["quote"], "")

    def test_a_note_about_how_someone_speaks_is_never_shown(self):
        self.assertIsNone(self.write("trained", good=False))


if __name__ == "__main__":
    unittest.main()
