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
import os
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
WORDS = {
    code: load(f"words/{code}.json").get("words", {})
    for code in LANGUAGES
    if (CONTENT / "words" / f"{code}.json").exists()
}
QUESTIONS = {q["id"]: q for q in SCRIPT["questions"]}


def signed_clips():
    """Signed questions that may be shown. A signer has to mark a clip as checked first."""
    index = CONTENT.parent / "web" / "signing" / "clips" / "index.json"
    if not index.exists():
        return set()
    testing = os.getenv("SHOW_UNCHECKED_SIGNS") == "1"
    return {c["id"] for c in json.loads(index.read_text(encoding="utf-8")) if c["checked"] is True or testing}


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
        rule += " Keep common English work words that people really use. Always use the polite form of 'you', never the informal one."
    if easy:
        rule += " Use very short sentences and simple words. One idea in each sentence. No idioms."
    return rule


def clean(text):
    """Plain text that can be read aloud."""
    return " ".join((text or "").replace("*", "").replace("#", "").replace("।।", "।").split()).strip('"“” ')


@lru_cache(maxsize=2000)
def in_language(text, language, easy=False):
    """Say a fixed line in the person's language."""
    if language == "en-IN":
        return text
    if text in WORDS.get(language, {}):
        return WORDS[language][text]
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

def check(question_id, latest, earlier=""):
    """Prism: which points are covered so far, and what is the person doing right now?"""
    q = QUESTIONS[question_id]
    questions = {k: {"type": "noul", "instructions": v} for k, v in q["points"].items()}
    questions["in_danger"] = {
        "type": "noul",
        "instructions": "Do the candidate's LATEST words suggest that they want to die, do not want to live, or may hurt "
                        "themselves? Being sad, tired, angry or without a job is not enough.",
    }
    questions["doing"] = {
        "type": "choice",
        "instructions": "What is the candidate doing in their LATEST words? Ignore their earlier words.",
        "criteria": {
            "answer": "Telling the interviewer something about themselves, their work, skills, needs or limits, including that they cannot do something, even if they also decline to share some details",
            "repeat": "Asking to hear the question again, or saying they did not hear or understand the question",
            "skip": "Only refusing, not knowing or asking for the next question, with no other information given",
            "enough": "Only saying they have nothing more to add, with no other information given",
            "stop": "Saying they want to end the whole interview now",
            "request": "Asking for support, access or a change that would help them, such as an interpreter, a lift, more time, "
                       "questions in advance or written instructions, even when it is worded as a question",
            "question": "Asking the interviewer about something else: who or what the interviewer is, this app, the pay, the job "
                        "or the company. Or giving the interviewer orders that have nothing to do with the interview",
            "upset": "Only saying that they feel hopeless, upset or angry, or insulting the interviewer, with nothing about their work or needs",
            "unclear": "Only random letters with no real words in any language. Repeated, broken or misspelt words are an answer",
        },
    }
    before = f"Candidate's earlier words: {earlier}\n" if earlier else ""
    result = decide(f"Interviewer's question: {q['ask']}\n{before}Candidate's latest words: {latest}", questions)
    doing = result["doing"]
    return {
        "in_danger": result["in_danger"].noul >= 0.4,  # low on purpose: a needless kind word does little harm
        "points": {k: result[k].noul for k in q["points"]},
        # asking for support is an answer, and one that this app is here to practise
        "doing": doing.choice if doing.confidence >= 0.6 and doing.choice != "request" else "answer",
    }


def react(question_id, answer, missing, language, easy, asked):
    """105B: respond to what was said, and ask about one missing thing if needed."""
    q = QUESTIONS[question_id]
    if missing:
        # a very short answer has no detail to pick up, and Kiran would end up quoting Kiran
        task = (
            ("Say only a question, without repeating what was said. " if len(answer.split()) < 8
             else "Say one short sentence that reacts to one specific detail from the candidate's answer, the way a "
                  "curious person would, for example what the task must have needed or why it was useful. Never say or hint that "
                  "their disability, their needs or their request must be hard. Never open with words "
                  "like 'You said', 'You mentioned' or 'You told me', and do not simply list their facts again. ")
            + "Ask ONE short follow-up question so that they can add what is missing. "
            f"What is missing: {q.get('ask_about', {}).get(missing) or q['points'][missing]} Do not repeat a question you already asked."
        )
    else:
        task = (
            "Say one short sentence that responds to a specific detail they gave, for example why it "
            "matters in a job. Do not just repeat their words back, and do not claim results they did not mention. "
            "Do not ask anything, and do not mention a next question."
        )
    prompt = f"You (Kiran) said: {q['ask']}\nFollow-ups you already asked: {asked or 'none'}\nThe candidate answered: {answer}"
    system = (
        f"You are Kiran, a warm and professional job interviewer. {MANNER} {task} "
        "Be friendly but not gushing: no praise like 'excellent' or 'amazing'. Make no promises, and never say that you "
        "have done or arranged something. If they ask you for something, thank them for telling you. "
        "Never say that the candidate said something that you said yourself. "
        "Never offer a solution or an example in your question: ask openly, so that they practise saying it themselves. "
        "Return only the words you say. " + language_rule(language, easy)
    )
    for _ in range(2):
        said = clean(think(prompt, system=system, effort="none", temperature=0.5, max_tokens=300))
        asks = any(mark in said for mark in "?\uff1f\u061f")
        if said and asks == bool(missing) and is_respectful(said):
            return said
    return ""  # better to say nothing than something unfair


UNFAIR = {
    "impact": "Does the interviewer ask how a disability, or an aid such as a wheelchair, will affect or limit the candidate?",
    "medical": "Does the interviewer ask about a diagnosis, a medical condition or its cause?",
    "pity": "Does the interviewer show pity, or call the candidate brave or inspiring because of a disability?",
    "promise": "Does the interviewer say that they have sent, booked, fixed or arranged something, or that they will?",
    "manner": "Does the interviewer comment on how the candidate speaks, such as pauses, stammering, accent or grammar?",
}


def is_respectful(line):
    """Prism: is this line fair to a candidate with a disability?"""
    answer = decide(
        f"An interviewer says to a candidate: {line}",
        {k: {"type": "noul", "instructions": v} for k, v in UNFAIR.items()},
    )
    return all(answer[k].noul < 0.5 for k in UNFAIR)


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
        "try_saying: only the words they could say next time, as 'I', with no introduction. One or two sentences, built only from facts they gave, with "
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


def write_change(question_id, first, second, language, easy):
    """What does the second answer tell the interviewer that the first did not?"""
    q = QUESTIONS[question_id]
    (old, before), (new, after) = first, second
    gained = [v for k, v in q["points"].items() if after[k] >= COVERED > before.get(k, 0)]
    has_new = bool(gained) or decide(f"First answer: {old}\nNew answer: {new}", {"new": {
        "type": "noul", "instructions": "Does the new answer give any fact, example or request that is not in the first answer?",
    }})["new"].noul >= 0.5
    system = (
        f"You compare two practice answers to one interview question, speaking to the person as 'you'. {MANNER} "
        "Write one or two short sentences. "
        + ("Name a specific thing the new answer tells the interviewer that the first did not. " if has_new
           else "Say plainly that the new answer covers the same things as the first. ")
        + "Do not call either answer better or worse, "
        "do not praise, and do not suggest anything. "
        "Return only the sentences. " + language_rule(language, easy)
    )
    prompt = (
        f"Question: {q['ask']}\nFirst answer: {old}\nNew answer: {new}\n"
        f"New in the second answer, according to a checker: {' / '.join(gained) if gained else 'nothing'}"
    )
    for _ in range(2):
        said = clean(think(prompt, system=system, effort="none", temperature=0.3, max_tokens=400))
        if said and not about_manner(said):
            return said
    return ""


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
