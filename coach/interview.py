"""One interview from start to finish. Lives in memory only and is never saved."""
import random
import secrets
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from . import brain


SHORT = ["introduce-yourself", "strengths"]  # a short practice: two questions that suit everyone, for any job
background = ThreadPoolExecutor(8)  # writes the situation while the first questions go on


def tidy_name(name):
    """Keeps letters only, because Kiran says the name aloud and nothing else should get in."""
    kept = "".join(c if unicodedata.category(c)[0] in "LM" or c in " .'-\u200c\u200d" else " " for c in name)
    return " ".join(kept.split())[:40] if any(c.isalpha() for c in kept) else ""


class Interview:
    def __init__(self, language, easy=False, practice="all", name=""):
        self.id = secrets.token_urlsafe(16)
        self.language = language
        self.easy = easy
        self.practice = practice
        self.name = tidy_name(name)
        self.job = ""
        self.facts = {"not worked"}  # what else Kiran knows: "company" and "customers" about the job, "worked" and "left" about their last one
        self.order = self._choose()
        self.at = 0
        self.asking_job = practice in ("all", "signed")  # a whole interview opens by asking which job
        self.coming = {}  # general question: (the one that takes its place, its wording being written)
        self.own = {}  # questions written for this interview
        self.follow_ups = []
        self.asking = None  # the point that the follow-up is about
        self.paused = None  # what the last reply was doing, if it was not an answer
        self.answers = {q: "" for q in self.order}
        self.points = {q: {} for q in self.order}
        self.lines = []  # everything the interviewer has said, so only these can be spoken
        self.asks = {}  # line number -> (the question alone, its language), to show it in a second language
        self.english_lines = set()  # the ones in English, when the interview is in another language
        self.finished = False
        self.trying = None  # the question being practised again from the notes
        self.tries = {}  # question id -> (new answer, its points)
        self.whole = None  # (what they said, the feedback on the whole interview, still being written at first)
        self.early = {}  # question id -> (answer, its note being written)
        self.request = None  # (what they said, the message for an employer)
        self.written = {}  # notes already written, so asking again is instant
        self.touched = time.time()
        self.spent = 0.0  # rupees
        self.lock = Lock()

    def _fits(self, q):
        """Does this question make sense for this person and job?"""
        known = {"job" if self.job else "no job", *self.facts}
        return q.get("needs") in {None, *known} and q.get("unless") not in known

    def _choose(self):
        """The questions for this interview. In a whole one, each place gets one of the questions written for it, by chance."""
        questions = [q for q in brain.SCRIPT["questions"] if self._fits(q)]
        if self.practice == "signed":
            return [q["id"] for q in questions if q.get("clip") in brain.signed_clips()]
        if self.practice == "hard":
            return [q["id"] for q in questions if q["kind"] == "hard"]
        if self.practice == "short":
            return list(SHORT)
        left_out = "usual" if self.easy else "easy"
        fitting = [q for q in questions if "place" in q and q.get("only") != left_out]
        return [random.choice([q["id"] for q in fitting if q["place"] == place]) for place in sorted({q["place"] for q in fitting})]

    def _learn(self, learnt):
        """Choose again among the questions still to come, now that Kiran knows, for example, whether they have worked before."""
        before = set(self.facts)
        self.facts |= {k for k, yes in learnt.items() if yes}
        if "worked" in self.facts:
            self.facts.discard("not worked")
        if self.facts == before or self.practice not in ("all", "signed"):
            return
        asked, chosen = self.order[: self.at + 1], self._choose()
        if self.practice == "signed":
            self.order = asked + [q for q in chosen if q not in asked]
        else:  # only what no longer fits, because a question for their job may already be on its way for the others
            possible = {q["id"] for q in brain.SCRIPT["questions"] if self._fits(q)}
            self.order = asked + [q if q in possible else new for q, new in zip(self.order[len(asked):], chosen[len(asked):])]
        for q in self.order:
            self.answers.setdefault(q, "")
            self.points.setdefault(q, {})

    @property
    def question(self):
        if self.asking_job:
            return "what-job"
        return self.trying or self.order[self.at]

    def say(self, text, question=None, asks=None):
        """question is set when the line is a scripted question, so a signed clip can stand in for it.

        asks is the question inside the line and its language. It has no name or thanks in it.
        """
        self.lines.append(text)
        if asks:
            self.asks[len(self.lines) - 1] = asks
        return {
            "line": len(self.lines) - 1,
            "text": text,
            "question": question,
            "asks": bool(asks),
            "clip": brain.QUESTIONS[question].get("clip") if question else None,
            "step": 0 if self.asking_job else 1 if self.trying else self.at + 1,
            "steps": 1 if self.trying else len(self.order),
            "finished": self.finished,
            "care": False,
        }

    def _pause(self, result):
        """Some replies are not answers. Kiran says one fixed line and waits, and the words are not kept."""
        if result.get("in_danger"):
            return [self.say(self._fixed("care")) | {"care": True}]  # the page shows who to talk to
        again = result["doing"] == self.paused  # the same fixed line twice would leave them stuck, so take it as an answer
        self.paused = None if again else result["doing"]
        if result["doing"] in ("question", "unclear") and again:
            result["doing"] = "answer"
        if result["doing"] in ("question", "upset", "unclear"):
            return [self.say(self._fixed(result["doing"]))]
        return None

    def _fixed(self, key):
        return brain.in_language(brain.SCRIPT[key], self.language, self.easy)

    def _ask(self):
        return brain.question_text(self.own.get(self.question, self.question), self.language, self.easy)

    def _original(self, easy=None):
        """The question as it was written, and in which language."""
        q = brain.as_question(self.own.get(self.question, self.question))
        if q.get("written"):
            return q["ask"], self.language
        return q["easy" if self.easy or easy else "ask"], "en-IN"

    def in_second_language(self, line, language):
        """The question in one of Kiran's lines, in another language. None when the line asks nothing."""
        if line not in self.asks:
            return None
        text, source = self.asks[line]
        return {"text": brain.in_second_language(text, source, language), "translated": language != source}

    def _ask_after(self, lead):
        """The next question, after a few words such as "Okay, thanks.". One line, so the voice says them in one breath."""
        q, words = self.question, self._ask()
        if brain.QUESTIONS[q].get("clip") in brain.signed_clips():  # a signed clip shows the question and nothing else
            return [self.say(lead), self.say(words, q, self._original())]
        if self.language == "en-IN" and self.at % 2 == 0 and words.split()[0] in ("What", "Why", "How", "If", "Are", "Can", "Do"):
            words = f"So, {words[0].lower()}{words[1:]}"
        return [self.say(f"{lead} {words}", q, self._original())]

    def help(self):
        """For someone who is stuck: the question in simpler words, and ways to start an answer.

        All of it is written in advance, so it comes at once and never puts words about them in their mouth.
        """
        which = self.own.get(self.question, self.question)
        q = brain.as_question(which)
        about = q.get("ask_about", {})
        if self.follow_ups:
            points, simple = [self.asking], about.get(self.asking, "")
        else:
            points, simple = list(q["start"]), "" if self.easy or q.get("written") else q["easy"]
        simple = brain.in_language(simple, self.language) if simple else ""
        ways = [{"about": brain.in_language(about[p], self.language) if len(points) > 1 and p in about else "",
                 "start": brain.in_language(q["start"][p], self.language)} for p in points]
        aloud = [simple, self._fixed("help"), ways[0]["start"].rstrip(" ….")]
        return {"simple": simple, "ways": ways, "private": q["kind"] == "hard", "line": self.say(" ".join(filter(None, aloud)))["line"]}

    def start(self):
        # the name is put in after translating, so it is only ever sent to the voice
        hello = [self._fixed("greeting_named").replace("{name}", self.name) if self.name else self._fixed("greeting")]
        if self.practice == "hard":
            hello.append(self._fixed("hard_greeting"))
        return [self.say(text) for text in hello] + [self.say(self._ask(), self.question, self._original())]

    def try_again(self, question_id):
        """Practise one question again after reading the notes."""
        self.trying = question_id
        self.finished = False
        self.follow_ups = []
        return [self.say(self._ask(), question_id, self._original())]

    def _job_answer(self, text):
        """Kiran asked which job. Any answer is fine, and no answer is fine too."""
        description = text if brain.is_job_description(text) else ""
        result = brain.check("what-job", text)
        if description:
            result |= {"doing": "answer", "points": result["points"] | {"job": 1}}
        if pause := self._pause(result):
            return pause
        if result["doing"] == "repeat":
            return [self.say(brain.question_text("what-job", self.language, True), "what-job", self._original(easy=True))]
        if result["doing"] == "stop":
            self.asking_job = False
            return self._finish()
        if result["points"].get("job", 0) >= brain.COVERED:
            self.job = brain.name_job(text) or brain.name_job(text)  # Prism saw a job, so an empty reply is worth a second try
        if self.job:
            self.facts |= {k for k in ("company", "customers") if result["points"].get(k, 0) >= brain.COVERED}
            self.order = self._choose()  # now with questions that make sense for this job
            self.answers = {q: "" for q in self.order}
            self.points = {q: {} for q in self.order}
        if self.job and not self.easy and self.practice == "all":  # a situation to imagine is hard work, so the simple wording leaves it out
            swaps = {"on-the-job": 5} | ({"job-skill": 4} if description else {})  # which question, and the place it takes
            if "customers" in self.facts and (ready := brain.ready_situations(self.job)):  # an airline accountant meets no passengers
                self.order[swaps.pop("on-the-job") - 1] = chosen = random.choice(ready)
                self.answers[chosen], self.points[chosen] = "", {}
            self.coming = {
                self.order[place - 1]: (new, background.submit(brain.write_job_question, new, self.job, self.language, self.easy, description))
                for new, place in swaps.items()
            }
        thanks = self._fixed("job_known" if self.job else "job_open")
        self.asking_job = False
        return self._ask_after(thanks)

    def _bring_in_job(self):
        """Swap the next general question for one written for their job, if that is ready and good."""
        at = self.at + 1
        if at >= len(self.order) or self.order[at] not in self.coming:
            return
        q, writing = self.coming.pop(self.order[at])
        try:
            words = writing.result(timeout=6)
        except Exception:  # the general question is still there
            return
        if words:
            self.order[at] = q
            self.own[q] = brain.QUESTIONS[q] | {"ask": words, "written": True}
            self.answers[q], self.points[q] = "", {}

    def _second_answer(self, text):
        """One answer, no follow-ups, then straight back to the notes."""
        q = self.trying
        asked = self.own.get(q, q)
        result = brain.check(asked, text)
        if pause := self._pause(result):
            return pause
        if result["doing"] == "repeat":
            return [self.say(brain.question_text(asked, self.language, True), q, self._original(easy=True))]
        if result["doing"] == "answer":
            self.tries[q] = (text, result["points"])
        self.finished = True
        lines = [self.say(self._fixed("tried" if q in self.tries else "skip"))]
        self.trying = None
        return lines

    def answer(self, text):
        """Take a finished answer and return what the interviewer says next."""
        if self.trying:
            return self._second_answer(text)
        if self.asking_job:
            return self._job_answer(text)
        q = self.question
        asked = self.own.get(q, q)
        so_far = f"{self.answers[q]} {text}".strip()
        result = brain.check(asked, text, self.answers[q])
        if pause := self._pause(result):
            return pause
        doing = result["doing"]
        if doing == "repeat":
            simpler = brain.question_text(asked, self.language, True)
            if self.follow_ups:
                simpler = brain.in_language(brain.QUESTIONS[q]["ask_about"][self.asking], self.language)  # written in advance, so it is clear on its own
                return [self.say(simpler, asks=(simpler, self.language))]
            return [self.say(simpler, q, self._original(easy=True))]
        if doing == "stop":
            return self._finish()
        if doing == "skip":
            return self._move_on(self._fixed("skip"))

        if doing == "enough" and self.answers[q]:
            return self._move_on(self._fixed("thanks_2"))  # no more pushing
        elsewhere = brain.QUESTIONS[q].get("asked_in", {})  # {point: the question that asks about it}
        known = [*self.order, *(["what-job"] if self.job else [])]
        missing = brain.next_missing({k: v for k, v in result["points"].items() if elsewhere.get(k) not in known})
        words = ""
        if missing and len(self.follow_ups) < brain.MAX_FOLLOW_UPS:
            earlier = [self.answers[x] for x in self.order[: self.at] if self.answers[x]]
            words = brain.write_follow_up(asked, so_far, missing, self.language, self.easy, earlier)
        # kept only now, so that sending again after a failure does not save the answer twice
        self.answers[q] = so_far
        self.points[q] = result["points"]
        self._learn(result.get("learnt", {}))
        if words:
            self.follow_ups.append(words)
            self.asking = missing
            return [self.say(words, asks=(words, self.language))]
        if brain.QUESTIONS[q].get("asks_back") and result["points"].get("question", 0) >= brain.COVERED:
            return self._move_on(self._fixed("asked_back"))
        return self._move_on(self._fixed(("thanks", "thanks_2", "thanks_3")[self.at % 3]))

    def _move_on(self, lead):
        if self.at + 1 >= len(self.order):
            return self._finish(lead)
        self._bring_in_job()
        self.at += 1
        self.follow_ups = []
        return self._ask_after(lead)

    def _finish(self, lead=""):
        self.finished = True
        return [self.say(f"{lead} {self._fixed('closing')}".strip())]

    def prepare_notes(self):
        """Writes the notes while the person is still answering, so nobody waits for them at the end."""
        for q in self.order if self.finished else self.order[: self.at]:
            if self.answers[q] and q not in self.early and q not in self.written:
                item = (self.own.get(q, q), self.answers[q], self.points[q])
                self.early[q] = (self.answers[q], background.submit(brain.write_notes, [item], self.language, self.easy))
        if self.finished:
            self.start_overall()

    def _note(self, q):
        answer, coming = self.early.pop(q, (None, None))
        if answer == self.answers[q]:
            item = coming.result()[0]  # write_notes never fails, it leaves a lost note empty
            if item["note"]:
                return item
        return brain.write_notes([(self.own.get(q, q), self.answers[q], self.points[q])], self.language, self.easy)[0]

    def notes(self):
        self.trying = None
        done = [(q, self.answers[q], self.points[q]) for q in self.order[: self.at + 1]]
        new = [x for x in done if self.written.get(x[0], {}).get("answer") != x[1] or not self.written[x[0]]["note"]]
        if new:
            with ThreadPoolExecutor(len(new)) as pool:
                for item in pool.map(self._note, [q for q, _, _ in new]):
                    self.written[item["id"]] = item
        for q, (text, points) in self.tries.items():
            again = self.written[q].get("again")
            if not again or again["answer"] != text:
                change = brain.write_change(self.own.get(q, q), (self.answers[q], self.points[q]), (text, points), self.language, self.easy)
                self.written[q]["again"] = {"answer": text, "change": change}
        notes = [self.written[q] for q, _, _ in done]
        for item in notes:
            if item["note"] and "line" not in item:
                item["line"] = self.say(" ".join(filter(None, (item["question"], *(item["note"][k] for k in ("came_through", "add_next"))))))["line"]
        return notes

    def in_english(self, q):
        """The example answer from a note, or their own answer when nothing was missing, in English. Many real interviews in India are in English."""
        item = self.written.get(q)
        if not item or not self.answers[q]:
            return None
        if "english" not in item:
            better = item["note"]["try_saying"] if item["note"] else ""
            text = brain.example_in_english(better or self.answers[q][:1500], self.easy)
            if not text:
                return None
            line = self.say(text.replace("[", "").replace("]", ""))["line"]
            self.english_lines.add(line)
            item["english"] = {"text": text, "line": line}
        return item["english"]

    def start_overall(self):
        """Feedback on the interview as a whole, written again only when an answer has changed."""
        done = [(self.own.get(q, q), *self.tries.get(q, (self.answers[q], self.points[q]))) for q in self.order[: self.at + 1]]
        said = [a for _, a, _ in done]
        if not self.whole or self.whole[0] != said:
            self.whole = (said, background.submit(brain.write_overall, done, self.job, self.language, self.easy))
        return self.whole[1]

    def overall(self):
        made = self.start_overall().result()
        if not made:
            self.whole = None  # opening the notes again tries once more
        return made

    def practise_next(self):
        """The one answer that would gain most from another try, or None when nothing was missing. A hard moment wins a tie."""
        def missing(q):
            points = self.tries[q][1] if q in self.tries else self.points[q]
            return sum(v < brain.COVERED for v in points.values()) / max(1, len(points))
        answered = [q for q in self.order[: self.at + 1] if self.answers[q] and self.written.get(q, {}).get("note")]
        best = max(answered, key=lambda q: (missing(q), brain.QUESTIONS[q]["kind"] == "hard"), default=None)
        return best if best and missing(best) else None

    def employer_message(self):
        """The support they asked for, as a message for a real employer. None when they asked for nothing."""
        said = [self.answers[q] for q in self.order if self.answers[q] and brain.QUESTIONS[q]["kind"] == "hard"]
        said += [text for q, (text, _) in self.tries.items() if brain.QUESTIONS[q]["kind"] == "hard"]
        if not self.request or self.request[0] != said:
            self.request = (said, brain.write_request(said, self.job, self.language, self.easy))
        return self.request[1]
