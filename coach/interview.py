"""One interview from start to finish. Lives in memory only and is never saved."""
import secrets
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from . import brain


background = ThreadPoolExecutor(8)  # writes the situation while the first questions go on


def tidy_name(name):
    """Keeps letters only, because Kiran says the name aloud and nothing else should get in."""
    kept = "".join(c if unicodedata.category(c)[0] in "LM" or c in " .'-\u200c\u200d" else " " for c in name)
    return " ".join(kept.split())[:40] if any(c.isalpha() for c in kept) else ""


class Interview:
    def __init__(self, language, easy=False, practice="all", setup=None, name=""):
        self.id = secrets.token_urlsafe(16)
        self.language = language
        self.easy = easy
        self.practice = practice
        self.name = tidy_name(name)
        self.order = [q["id"] for q in brain.SCRIPT["questions"] if self._belongs(q, setup)]
        self.at = 0
        self.asking_job = practice == "all"  # a whole interview opens by asking which job
        self.job = ""
        self.coming = {}  # general question: (the one that takes its place, its wording being written)
        self.own = {}  # questions written for this interview
        self.follow_ups = []
        self.paused = None  # what the last reply was doing, if it was not an answer
        self.pushed = {}  # hard moments where the interviewer has pushed back, with what now counts
        self.reactions = []  # what Kiran said after each answer, so that the next line sounds different
        self.answers = {q: "" for q in self.order}
        self.points = {q: {} for q in self.order}
        self.lines = []  # everything the interviewer has said, so only these can be spoken
        self.finished = False
        self.trying = None  # the question being practised again from the notes
        self.tries = {}  # question id -> (new answer, its points)
        self.request = None  # (what they said, the message for an employer)
        self.written = {}  # notes already written, so asking again is instant
        self.touched = time.time()
        self.spent = 0.0  # rupees
        self.lock = Lock()

    def _belongs(self, q, setup):
        if self.practice == "signed":
            return q.get("clip") in brain.signed_clips()
        if self.practice == "hard":
            return q["kind"] == "hard" and q.get("for", setup) == setup
        return "for" not in q and "clip" not in q and q["kind"] != "job"

    @property
    def question(self):
        if self.asking_job:
            return "what-job"
        return self.trying or self.order[self.at]

    def say(self, text, question=None):
        """question is set when the line is a scripted question, so a signed clip can stand in for it."""
        self.lines.append(text)
        return {
            "line": len(self.lines) - 1,
            "text": text,
            "question": question,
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

    def start(self):
        # the name is put in after translating, so it is only ever sent to the voice
        hello = [self._fixed("greeting_named").replace("{name}", self.name) if self.name else self._fixed("greeting")]
        if self.practice == "hard":
            hello.append(self._fixed("hard_greeting"))
        return [self.say(text) for text in hello] + [self.say(self._ask(), self.question)]

    def try_again(self, question_id):
        """Practise one question again after reading the notes."""
        self.trying = question_id
        self.finished = False
        self.follow_ups = []
        return [self.say(self._ask(), question_id)]

    def _known(self, follow_up):
        """What the person has told Kiran so far, for joining one answer to another. A follow-up stays with the answer it is about."""
        if follow_up or self.at % 2 == 0:  # joining every answer to an earlier one sounds like a machine
            return ""
        said = [f"- {self.answers[q][:500]}" for q in self.order[: self.at] if self.answers[q]]
        job = f"The job they want: {self.job}\n" if self.job else ""
        return job + ("What they told you earlier:\n" + "\n".join(said) + "\n" if said else "")

    def _job_answer(self, text):
        """Kiran asked which job. Any answer is fine, and no answer is fine too."""
        advert = text if brain.is_advert(text) else ""
        result = brain.check("what-job", text) if not advert else {"doing": "answer", "points": {"job": 1}}
        if pause := self._pause(result):
            return pause
        if result["doing"] == "repeat":
            return [self.say(brain.question_text("what-job", self.language, True), "what-job")]
        if result["doing"] == "stop":
            self.asking_job = False
            return self._finish([])
        if result["points"].get("job", 0) >= brain.COVERED:
            self.job = brain.name_job(text)
        if self.job:
            swaps = {"problem-at-work": "on-the-job"} | ({"proud-of": "job-skill"} if advert else {})
            self.coming = {
                old: (new, background.submit(brain.write_job_question, new, self.job, self.language, self.easy, advert))
                for old, new in swaps.items()
            }
        thanks = self._fixed("job_known" if self.job else "job_open")
        self.asking_job = False
        return [self.say(thanks), self.say(self._ask(), self.question)]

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
            return [self.say(brain.question_text(asked, self.language, True), q)]
        said = None
        if result["doing"] == "answer":
            self.tries[q] = (text, result["points"])
            said = brain.react(asked, text, None, self.language, self.easy, [])
        lines = [self.say(said)] if said else []
        self.finished = True
        lines.append(self.say(self._fixed("tried" if q in self.tries else "skip")))
        self.trying = None
        return lines

    def answer(self, text):
        """Take a finished answer and return what the interviewer says next."""
        if self.trying:
            return self._second_answer(text)
        if self.asking_job:
            return self._job_answer(text)
        q = self.question
        asked = self.pushed.get(q) or self.own.get(q, q)
        so_far = f"{self.answers[q]} {text}".strip()
        result = brain.check(asked, text, self.answers[q])
        if pause := self._pause(result):
            return pause
        doing = result["doing"]
        if doing == "repeat":
            simpler = brain.question_text(asked, self.language, True)
            return [self.say(self.follow_ups[-1] if self.follow_ups else simpler, None if self.follow_ups else q)]
        if doing == "stop":
            return self._finish([])
        if doing == "skip":
            return self._move_on([self.say(self._fixed("skip"))])

        if doing == "enough" and self.answers[q]:
            return self._move_on([])  # no more pushing
        missing = brain.next_missing(result["points"])
        # in hard-moment practice, the interviewer does not simply accept a request: holding on to it is the part to practise
        push = self.practice == "hard" and q not in self.pushed and result.get("push")
        if push and (not missing or self.follow_ups):
            self.answers[q], self.points[q] = so_far, result["points"]
            self.pushed[q] = brain.after_push(q)
            self.follow_ups.append(brain.in_language(brain.QUESTIONS[q]["push"], self.language, self.easy))
            return [self.say(self.follow_ups[-1])]
        if q in self.pushed or len(self.follow_ups) >= brain.MAX_FOLLOW_UPS:
            missing = None
        if q in self.pushed and result["points"].get("holds", 1) < brain.COVERED:
            words = self._fixed("gave_in")  # never sound pleased that someone gave up what they need
        else:
            words = brain.react(asked, so_far, missing, self.language, self.easy, self.follow_ups, self._known(bool(missing)), self.reactions[-3:])
        if words:
            self.reactions.append(words)
        # kept only now, so that sending again after a failure does not save the answer twice
        self.answers[q] = so_far
        self.points[q] = result["points"]
        if missing and words:
            self.follow_ups.append(words)
            return [self.say(words)]
        return self._move_on([self.say(words or self._fixed("thanks"))])

    def _move_on(self, lines):
        if self.at + 1 >= len(self.order):
            return self._finish(lines)
        self._bring_in_job()
        self.at += 1
        self.follow_ups = []
        return lines + [self.say(self._ask(), self.question)]

    def _finish(self, lines):
        self.finished = True
        return lines + [self.say(self._fixed("closing"))]

    def notes(self):
        self.trying = None
        done = [(q, self.answers[q], self.points[q]) for q in self.order[: self.at + 1]]
        new = [x for x in done if self.written.get(x[0], {}).get("answer") != x[1] or not self.written[x[0]]["note"]]
        for item in brain.write_notes([(self.pushed.get(q) or self.own.get(q, q), a, p) for q, a, p in new], self.language, self.easy):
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
