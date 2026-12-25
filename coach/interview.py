"""One interview from start to finish. Lives in memory only and is never saved."""
import secrets
import time
import unicodedata
from threading import Lock

from . import brain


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
        self.follow_ups = []
        self.answers = {q: "" for q in self.order}
        self.points = {q: {} for q in self.order}
        self.lines = []  # everything the interviewer has said, so only these can be spoken
        self.finished = False
        self.trying = None  # the question being practised again from the notes
        self.tries = {}  # question id -> (new answer, its points)
        self.written = {}  # notes already written, so asking again is instant
        self.touched = time.time()
        self.spent = 0.0  # rupees
        self.lock = Lock()

    def _belongs(self, q, setup):
        if self.practice == "signed":
            return q.get("clip") in brain.signed_clips()
        if self.practice == "hard":
            return q["kind"] == "hard" and q.get("for", setup) == setup
        return "for" not in q and "clip" not in q

    @property
    def question(self):
        return self.trying or self.order[self.at]

    def say(self, text, question=None):
        """question is set when the line is a scripted question, so a signed clip can stand in for it."""
        self.lines.append(text)
        return {
            "line": len(self.lines) - 1,
            "text": text,
            "question": question,
            "clip": brain.QUESTIONS[question].get("clip") if question else None,
            "step": 1 if self.trying else self.at + 1,
            "steps": 1 if self.trying else len(self.order),
            "finished": self.finished,
            "care": False,
        }

    def _pause(self, result):
        """Some replies are not answers. Kiran says one fixed line and waits, and the words are not kept."""
        if result.get("in_danger"):
            return [self.say(self._fixed("care")) | {"care": True}]  # the page shows who to talk to
        if result["doing"] in ("question", "upset", "unclear"):
            return [self.say(self._fixed(result["doing"]))]
        return None

    def _fixed(self, key):
        return brain.in_language(brain.SCRIPT[key], self.language, self.easy)

    def _ask(self):
        return brain.question_text(self.question, self.language, self.easy)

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

    def _second_answer(self, text):
        """One answer, no follow-ups, then straight back to the notes."""
        q = self.trying
        result = brain.check(q, text)
        if pause := self._pause(result):
            return pause
        if result["doing"] == "repeat":
            return [self.say(brain.question_text(q, self.language, True), q)]
        said = None
        if result["doing"] == "answer":
            self.tries[q] = (text, result["points"])
            said = brain.react(q, text, None, self.language, self.easy, [])
        lines = [self.say(said)] if said else []
        self.finished = True
        lines.append(self.say(self._fixed("tried" if q in self.tries else "skip")))
        self.trying = None
        return lines

    def answer(self, text):
        """Take a finished answer and return what the interviewer says next."""
        if self.trying:
            return self._second_answer(text)
        q = self.question
        so_far = f"{self.answers[q]} {text}".strip()
        result = brain.check(q, text, self.answers[q])
        if pause := self._pause(result):
            return pause
        doing = result["doing"]
        if doing == "repeat":
            simpler = brain.question_text(q, self.language, True)
            return [self.say(self.follow_ups[-1] if self.follow_ups else simpler, None if self.follow_ups else q)]
        if doing == "stop":
            return self._finish([])
        if doing == "skip":
            return self._move_on([self.say(self._fixed("skip"))])

        if doing == "enough" and self.answers[q]:
            return self._move_on([])  # no more pushing
        missing = brain.next_missing(result["points"])
        if len(self.follow_ups) >= brain.MAX_FOLLOW_UPS:
            missing = None
        words = brain.react(q, so_far, missing, self.language, self.easy, self.follow_ups)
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
        for item in brain.write_notes(new, self.language, self.easy):
            self.written[item["id"]] = item
        for q, (text, points) in self.tries.items():
            again = self.written[q].get("again")
            if not again or again["answer"] != text:
                change = brain.write_change(q, (self.answers[q], self.points[q]), (text, points), self.language, self.easy)
                self.written[q]["again"] = {"answer": text, "change": change}
        notes = [self.written[q] for q, _, _ in done]
        for item in notes:
            if item["note"] and "line" not in item:
                item["line"] = self.say(" ".join(filter(None, (item["question"], *(item["note"][k] for k in ("came_through", "add_next"))))))["line"]
        return notes
