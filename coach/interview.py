"""One interview from start to finish. Lives in memory only and is never saved."""
import secrets
import time

from . import brain


class Interview:
    def __init__(self, language, easy=False, only_hard=False):
        self.id = secrets.token_urlsafe(16)
        self.language = language
        self.easy = easy
        self.order = [q["id"] for q in brain.SCRIPT["questions"] if q["kind"] == "hard" or not only_hard]
        self.at = 0
        self.follow_ups = []
        self.answers = {q: "" for q in self.order}
        self.points = {q: {} for q in self.order}
        self.lines = []  # everything the interviewer has said, so only these can be spoken
        self.finished = False
        self.touched = time.time()

    @property
    def question(self):
        return self.order[self.at]

    def say(self, text, question=None):
        """question is set when the line is a scripted question, so a signed clip can stand in for it."""
        self.lines.append(text)
        return {
            "line": len(self.lines) - 1,
            "text": text,
            "question": question,
            "step": self.at + 1,
            "steps": len(self.order),
            "finished": self.finished,
        }

    def _fixed(self, key):
        return brain.in_language(brain.SCRIPT[key], self.language, self.easy)

    def _ask(self):
        return brain.question_text(self.question, self.language, self.easy)

    def start(self):
        return [self.say(self._fixed("greeting")), self.say(self._ask(), self.question)]

    def answer(self, text):
        """Take a finished answer and return what the interviewer says next."""
        q = self.question
        so_far = f"{self.answers[q]} {text}".strip()
        result = brain.check(q, so_far if self.follow_ups else text)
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
        self.answers[q] = so_far
        self.points[q] = result["points"]
        missing = brain.next_missing(result["points"])
        if len(self.follow_ups) >= brain.MAX_FOLLOW_UPS:
            missing = None
        words = brain.react(q, so_far, missing, self.language, self.easy, self.follow_ups)
        if missing and words:
            self.follow_ups.append(words)
            return [self.say(words)]
        return self._move_on([self.say(words)] if words else [])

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
        done = [(q, self.answers[q], self.points[q]) for q in self.order[: self.at + 1]]
        notes = brain.write_notes(done, self.language, self.easy)
        for item in notes:
            if item["note"]:
                item["line"] = self.say(" ".join(filter(None, (item["question"], *(item["note"][k] for k in ("came_through", "add_next"))))))["line"]
        return notes
