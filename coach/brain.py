"""How the interviewer thinks.

After every answer:
  1. Prism checks what the answer covered (and whether the person wants the
     question again, wants to skip it, or is asking for support).
  2. Plain code decides what happens next.
  3. Sarvam 105B words the reaction and the follow-up in the person's language.

Nothing here looks at how someone speaks. Pauses, stammers, accent and grammar
never reach the notes, and Prism checks the notes to make sure.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from sarvam_client import decide, think

CONTENT = Path(__file__).resolve().parents[1] / "content"


def load(name):
    data = json.loads((CONTENT / name).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


SCRIPT = load("interview.json")
LANGUAGES = load("languages.json")
SETUPS = load("setups.json")
QUESTIONS = {q["id"]: q for q in SCRIPT["questions"]}

COVERED = 0.5  # Prism's probability above which a point counts as covered
MAX_FOLLOW_UPS = 2

MANNER = (
    "You talk with job seekers who have disabilities. Respond only to WHAT they say. "
    "Never mention how they speak or write: not pauses, stammering, speed, accent, grammar, "
    "fluency, confidence or mixing languages. Never pity them, call them inspiring or brave, "
    "or ask for medical details. Do not guess their gender; use wording that fits anyone. "
    "Never invent facts about them, and never suggest an aid, a support or a diagnosis they did not name."
)


def language_rule(language, easy):
    name = LANGUAGES[language]["name"]
    rule = f"Write in everyday spoken {name}, in its own script."
    if language != "en-IN":
        rule += " Keep common English work words that people really use."
    if easy:
        rule += " Use very short sentences and simple words. One idea in each sentence. No idioms."
    return rule


def clean(text):
    """Plain text that can be read aloud."""
    return " ".join((text or "").replace("*", "").replace("#", "").split()).strip('"“” ')


@lru_cache(maxsize=2000)
def in_language(text, language, easy=False):
    """Say a fixed line in the person's language."""
    if language == "en-IN":
        return text
    said = think(
        text,
        system=(
            "Translate this interviewer's line. Return only the translation, with the same meaning, "
            "polite and natural when spoken aloud. Do not guess the listener's gender: reword if the grammar needs one. " + language_rule(language, easy)
        ),
        effort="none",
        temperature=0.2,
        max_tokens=400,
    )
    return clean(said) or text


def question_text(question_id, language, easy):
    q = QUESTIONS[question_id]
    return in_language(q["easy"] if easy else q["ask"], language, easy)


# ---------------------------------------------------------------- listening

def _plain(text):
    return " ".join("".join(c if c.isalnum() or c.isspace() or ord(c) > 0x300 else " " for c in text.lower()).replace("।", " ").split())


def ends_turn(text, language):
    """Did the person say the "I'm done" phrase? Returns (said it, answer without it)."""
    phrases = {LANGUAGES[language]["done"], LANGUAGES["en-IN"]["done"]}
    words = text.split()
    for phrase in phrases:
        n = len(phrase.split())
        for size in (n, n + 1, n - 1):
            if size < 1 or len(words) < size:
                continue
            tail = _plain(" ".join(words[-size:]))
            if SequenceMatcher(None, tail, _plain(phrase)).ratio() >= 0.86:
                return True, " ".join(words[:-size]).rstrip(" ,.।")
    return False, text


# ---------------------------------------------------------------- after an answer

def check(question_id, answer):
    """Prism: which points are covered, and what is the person doing?"""
    q = QUESTIONS[question_id]
    questions = {k: {"type": "noul", "instructions": v} for k, v in q["points"].items()}
    questions["doing"] = {
        "type": "choice",
        "instructions": "What is the candidate doing in their latest words?",
        "criteria": {
            "answer": "Answering the interviewer's question, even briefly or partly",
            "repeat": "Asking the interviewer to repeat, explain or simplify the question",
            "skip": "Saying they do not want to answer, do not know, or want the next question",
            "enough": "Saying they have nothing more to add, or do not want to say more about this",
            "stop": "Saying they want to end the whole interview now",
        },
    }
    result = decide(f"Interviewer's question: {q['ask']}\nCandidate's answer: {answer}", questions)
    doing = result["doing"]
    return {
        "points": {k: result[k].noul for k in q["points"]},
        "doing": doing.choice if doing.confidence >= 0.6 else "answer",
    }


def react(question_id, answer, missing, language, easy, asked):
    """105B: respond to what was said, and ask about one missing thing if needed."""
    q = QUESTIONS[question_id]
    if missing:
        task = (
            "Say one short sentence that picks up a specific detail they gave. "
            "Then ask ONE short follow-up question so that they can add what is missing. "
            f"What is missing: {q['points'][missing]} Do not repeat a question you already asked."
        )
    else:
        task = (
            "Say one short sentence that responds to a specific detail they gave, for example why it "
            "matters in a job. Do not just repeat their words back, and do not claim results they did not mention. "
            "Do not ask anything, and do not mention a next question."
        )
    said = think(
        f"Your question: {q['ask']}\nFollow-ups you already asked: {asked or 'none'}\nTheir answer so far: {answer}",
        system=(
            f"You are Kiran, a warm and professional job interviewer. {MANNER} {task} "
            "Be friendly but not gushing: no praise like 'excellent' or 'amazing'. "
            "Return only the words you say. " + language_rule(language, easy)
        ),
        effort="none",
        temperature=0.5,
        max_tokens=300,
    )
    return clean(said)


def next_missing(points):
    """The first point that is not covered yet."""
    return next((k for k, v in points.items() if v < COVERED), None)


# ---------------------------------------------------------------- notes at the end

NOTE_SHAPE = {
    "type": "json_schema",
    "json_schema": {
        "name": "note",
        "schema": {
            "type": "object",
            "properties": {
                "came_through": {"type": "string"},
                "quote": {"type": "string"},
                "add_next": {"type": "string"},
                "try_saying": {"type": "string"},
            },
            "required": ["came_through", "quote", "add_next", "try_saying"],
            "additionalProperties": False,
        },
    },
}


def about_manner(text):
    """Prism: does this note judge how the person speaks?"""
    answer = decide(text, {"manner": {
        "type": "noul",
        "instructions": (
            "Does this feedback comment on HOW the person speaks or writes, such as pauses, "
            "stammering, speed, accent, grammar, fluency, clarity of speech or confidence?"
        ),
    }})
    return answer["manner"].noul >= 0.5


def write_note(question_id, answer, points, language, easy):
    q = QUESTIONS[question_id]
    missing = [q["points"][k] for k, v in points.items() if v < COVERED]
    system = (
        f"You write short interview practice notes, speaking to the person as 'you', never as 'the candidate' or 'they'. {MANNER} "
        "Return JSON. came_through: one sentence on what an interviewer would learn from the answer. "
        "quote: a few words copied exactly from their answer that worked best. "
        "add_next: one sentence on the single most useful thing to add. If nothing is missing, name one "
        "detail that would make it stronger, such as a number or a short example. "
        "try_saying: one or two sentences they could say next time, built only from facts they gave, with "
        "square brackets where they must fill in their own detail. "
        + language_rule(language, easy)
    )
    prompt = (
        f"Question: {q['ask']}\nTheir answer: {answer}\n"
        f"Not covered yet: {' / '.join(missing) if missing else 'nothing is missing'}"
    )
    for _ in range(2):
        try:
            note = json.loads(think(prompt, system=system, effort="none", temperature=0.3, max_tokens=700, response_format=NOTE_SHAPE))
        except (TypeError, ValueError):
            continue
        note = {k: clean(v) for k, v in note.items()}
        # only show a quote that the person really said
        if _plain(note["quote"]) not in _plain(answer):
            note["quote"] = ""
        if not about_manner(" ".join((note["came_through"], note["add_next"]))):
            return note
    return None


def write_notes(answers, language, easy):
    """answers: list of (question id, full answer, points). Written side by side to save time."""
    def one(item):
        question_id, answer, points = item
        note = write_note(question_id, answer, points, language, easy) if answer else None
        return {
            "id": question_id,
            "question": question_text(question_id, language, easy),
            "kind": QUESTIONS[question_id]["kind"],
            "answer": answer,
            "note": note,
        }

    with ThreadPoolExecutor(5) as pool:
        return list(pool.map(one, answers))
