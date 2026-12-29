"""Translates every line on the screen, the questions and the setups.

    python tools/translate_words.py            only what is missing
    python tools/translate_words.py --redo     everything again, except checked lines

Sarvam 105B translates and Prism checks that the meaning is the same. Lines that
Prism doubts are listed under "_doubtful". When a native speaker has checked a
language, set "_checked_by_native_speaker" to true, and this script leaves it alone.
"""
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coach.brain import CONTENT, LANGUAGES, SCRIPT, SETUPS, clean  # noqa: E402
from sarvam_client import decide, think as ask_105b  # noqa: E402

GAP = 1.3  # seconds between 105B requests, because Sarvam allows 60 a minute
turn, last = threading.Lock(), [0.0]


def think(*args, **options):
    """Sarvam 105B, slowed down to stay under the request limit."""
    with turn:
        time.sleep(max(0, last[0] + GAP - time.monotonic()))
        last[0] = time.monotonic()
    return ask_105b(*args, **options)


JOB_DESCRIPTION = "Kiran, a woman, asks this. A job description is the text where a company explains a job. Use the words that job seekers use every day, or the English term in the language's own script. Do not use the word for an advertisement"
HINTS = {
    "First, which job are you preparing for? If you know the company, tell me that too. You can also paste a job description.": JOB_DESCRIPTION,
    "What job do you want? You can also paste a job description.": JOB_DESCRIPTION,
    "Voice and language by Sarvam AI": "a short label, like 'Photos by Asha'",
    "I am careful with numbers.": "a man answers an interview question about his strengths",
    "I kept the accounts for our college festival, and I found a mistake in a bill.": "a man answers an interview question",
    "I told our treasurer, and we paid the right amount.": "a man answers an interview question; the treasurer looks after the festival's money",
    "What did you do when you found it?": "an interviewer asks about a mistake that the reader found in a bill",
    "Listen to a practice": "a button: play an example of a practice interview",
    "Stop": "a button: stop the sound",
    "Delete": "a button: delete kept notes",
    "Hear me in your language": "a heading; Kiran, a woman, invites the reader to hear her voice",
    "Something to fiddle with": "a heading; something small to play with",
    "Move across the water. Press to drop a pebble.": "how to play with a picture of a pond: move your finger or mouse over it, and press to drop a small stone in",
    "On a keyboard, use the arrow keys and Space.": "a computer keyboard",
    "Press a name, and I say hello.": "Kiran, a woman, says this above a list of language names",
    "How it works": "a menu link to an explanation of this site",
    "Interview practice that adapts to you.": "the big heading on the home page: job interview practice that changes to suit the reader",
    "Built for job seekers with disabilities. Speak, type, or take a long pause.": "the line under the big heading; use the respectful, official word for people with disabilities",
    "Vetted by professional job coaches for persons with disabilities, and by people with disabilities.": "under the big heading on the home page: these people carefully checked this practice site; vetted means checked, not certified or approved by an authority",
    "The interview questions are vetted by professional job coaches for persons with disabilities, and by people with disabilities.": "under the big heading on the home page: these people carefully checked the questions; vetted means checked, not certified",
    "Free, with no account.": "the site costs nothing and needs no sign-up",
    "One question, set up for you": "a heading: the same interview question, shown in five different setups",
    "Pick one, and see what changes. You can mix the settings, and change them at any time.": "above a list of disabilities; each has its own settings",
    "Stuck? I help you begin": "a heading; Kiran, a woman, helps a reader who does not know how to begin an answer",
    "I ask the question more simply, and offer a few first words. The rest of the answer is yours.": "Kiran, a woman, says this to the reader",
    "Practise in the language you think in. Afterwards, you can hear your answer in English.": "Kiran, a woman, says this to the reader",
    "Start with these settings": "a button: begin the practice with the settings shown",
    "Watch it again": "a button: show the short example once more",
    "Play it with sound": "a button: play the short example with sound",
    "The question is shorter and plainer.": "plainer means easier to understand",
    "Less moves on the screen.": "there is less movement on the screen",
    "Hear me say hello": "a button: Kiran, a woman, says hello aloud",
    "I'm ready when you are.": "Kiran, a woman, says this to the reader",
    "Text and movement": "a menu with settings for text size and moving things on the screen",
    "Skip to the page": "a link that jumps past the menu to the main part of the page",
    "Close this": "a button that hides a panel",
    "Call": "before a phone number: phone this number",
    "Speak": "a button: press it to answer by voice",
    "Type": "a choice: answer with the keyboard",
    "Voice": "a button that turns the interviewer's voice on or off",
    "Captions": "a button that turns on-screen text of the speech on or off",
    "Start": "a button that starts the interview",
    "Go back to the interview": "a button: return to the interview",
    "Test my microphone": "a button: check that the microphone works",
    "Stop the test": "a button: stop checking the microphone",
    "Say a few words. The bar moves when I hear you.": "Kiran, a woman, asks the reader to speak; the bar is a moving sound level on screen",
    "I can hear your voice. Your microphone works.": "Kiran, a woman, says this when the microphone test succeeds",
    "Next": "a button: go to the next step",
    "Help me answer": "a button: the reader is stuck on an interview question and asks Kiran for help",
    "Ways to start": "a heading above sentence beginnings that the reader can use to begin their answer",
    "Press one to put it in your answer, then go on in your own words.": "above buttons, each with the first words of an answer",
    "You choose what to share.": "a reminder: you decide what private things you tell an interviewer",
    "Put this in your answer: {words}": "a button for screen readers: adds these words to the reader's answer box",
    "Say it in English": "a button: Kiran shows and says this example answer in the English language",
    "In English": "a heading above an example answer in the English language",
    "Back": "a button: go back to the step before",
    "Hi, I'm Kiran. Let's practise your interview.": "the big heading on the first screen; Kiran, the interviewer, says it to the reader",
    "What should I call you?": "Kiran asks for the reader's name, politely",
    "Nice to meet you, {name}.": "Kiran says this after the reader types their name",
    "Which language shall we use?": "a heading above a list of languages",
    "Step {step} of {steps}": "progress through four short screens",
    "I'm done": "a button: I have finished my answer",
    "Hard moment": "a label for a difficult interview question",
    "Your whole interview": "a heading above feedback on the whole practice interview",
    "What went well": "a heading above a list of good points",
    "What to work on": "a heading above a list of things to practise",
    "Read this aloud": "a button: Kiran reads this feedback aloud",
    "One thing to add": "a heading: one thing you could add to your answer",
    "What came through": "a heading: what the interviewer understood from your answer",
    "You could say": "a heading before an example sentence",
    "Fill the gap in brackets with your own details.": "under an example sentence that has gaps in square brackets",
    "Large": "text size", "Normal": "ordinary size or speed", "Fast": "speaking speed",
    "Kiran is talking": "a status line; Kiran is the interviewer's name",
    "Kiran is signing": "a status line; Kiran, a woman, is speaking in sign language with her hands, not writing a signature",
    "Finishing your words": "a status line: the app is still turning your last words into text",
    "Writing your notes": "a status line: the app is now writing feedback notes for you",
    "Listening. Pauses are fine.": "a status line: the app is listening to you, and you may pause",
    "Try this question again": "a button: practise answering this same interview question once more",
    "What is new this time": "a heading: what the second answer adds to the first",
    "Practising this question again": "a status line: the person is practising one interview question a second time",
    "Say it again": "a button: Kiran repeats the question",
    "Your words that worked": "a heading above a quote: the best part of what you said",
    "Let me end my turn by saying a phrase": "a setting you switch on: 'I can finish by saying a set phrase'",
    "Let me check my words before they are sent": "a setting you switch on: 'I can check my words before sending'",
    "Deaf or hard of hearing": "a group name to choose for yourself; use the respectful community term",
    "Blind or low vision": "a group name to choose for yourself; use the respectful community term",
    "Speech disability": "a group name to choose for yourself; use the respectful community term",
    "Physical disability": "a group name to choose for yourself; use the respectful community term",
}
# Tamil is written differently from how it is spoken, and 105B likes to mix the two.
FORMAL = {"ta-IN": "Write formal written Tamil, as in a newspaper, in every line. Never use spoken forms such as செய்யுற, இருக்கு, சொல்றீங்க, நீங்க, தெரிஞ்சுக்க, எங்க or அப்போ. "}
TERMS = json.loads((CONTENT / "words" / "terms.json").read_text(encoding="utf-8"))
GROUPS = [s["name"] for s in SETUPS["setups"]][1:]


# Lines that a language goes without. They stay empty, and the page leaves out their place.
LEFT_OUT = {"hi-IN": ["Something to fiddle with"]}


def by_hand(language):
    """Lines that are written by people, in content/words/terms.json and languages.json."""
    fixed = {"I'm done": LANGUAGES[language]["done"]}  # the button and the spoken phrase match
    fixed |= dict.fromkeys(LEFT_OUT.get(language, []), "")
    if language in TERMS:
        fixed |= dict(zip(GROUPS, TERMS[language]["groups"]))
        fixed |= TERMS[language].get("lines", {})
        fixed["Question {step} of {steps}"] = TERMS[language]["question"] + " {step} / {steps}"
    return fixed


# Short English lines that a translator can misread, said in full.
CLEARER = {
    "Finishing your words": "Your last words are being written down.",
    "Writing your notes": "Your notes are being prepared.",
    "I have no words yet. Speak or type your answer, or skip this question.":
        "No words have come in yet. Speak or type your answer, or leave this question.",
    "I'm done": "My answer is finished",
    "Hard moment": "Difficult question",
    "Only the hard moments": "Only the difficult questions",
    "Being asked about your disability, and asking for support.":
        "When someone asks about your disability, and when you need to ask for support.",
    "Your words that worked": "The best part of what you said",
    "Let me end my turn by saying a phrase": "I can finish my answer by saying a set sentence",
    "Let me check my words before they are sent": "I can check my words before they are sent",
    "What came through": "What we understood from your answer",
    "Type": "By typing", "Speak (you can still type)": "By speaking (you can also type)",
}


def english():
    screen = json.loads((CONTENT / "words" / "en-IN.json").read_text(encoding="utf-8"))["screen"]
    setups = [s[k] for s in SETUPS["setups"] for k in ("name", "about")]
    said = [SCRIPT[k] for k in ("greeting", "greeting_named", "hard_greeting", "closing", "skip", "thanks", "thanks_2", "thanks_3", "asked_back", "tried", "care", "question", "upset", "unclear", "job_known", "job_open", "help")]
    said += [q[k] for q in SCRIPT["questions"] for k in ("ask", "easy") if k in q]
    said += [x for q in SCRIPT["questions"] for x in q.get("ask_about", {}).values()]
    starts = [x for q in SCRIPT["questions"] for x in q["start"].values()]
    return list(dict.fromkeys(screen + setups + said + starts)), set(said)


def rules(language):
    name = LANGUAGES[language]["name"]
    return (
        f"Translate from English into everyday {name}, in its own script. The reader may have a disability "
        "or little schooling, so use plain, common words. English words that people really use are fine, but spell them "
        f"in the {name} script. Use the standard polite written form, not slang spellings. "
        "Address the reader politely as 'you'. Do not guess anyone's gender: reword if the grammar needs one. "
        "Copy anything in {curly brackets} exactly as it is, and never add brackets or English glosses of your own. "
        "Kiran, the interviewer, speaks as a woman. "
        f"For 'disability' always use the word {TERMS.get(language, {}).get('disability', 'that disabled people prefer')}. "
        "Keep each line about as short as the English. "
        + FORMAL.get(language, "")
    )


def kind(text, said):
    if text.endswith(" …"):
        return ("the first words of a job seeker's spoken answer; they go on in their own words where the … is. Word it so that it is natural to go on from there, "
                "with … at the very end, for example with 'is that' or 'is this:'. Verbs must not show if the speaker is a man or a woman, so build it on a noun, as in 'my first step is', and never write both forms with a slash")
    return "a friendly interviewer says this aloud, in relaxed, everyday speech" if text in said else HINTS.get(text, "text on an app screen")


def translate_many(lines, said, language):
    """Up to 12 lines in one request, because Sarvam allows 60 requests a minute."""
    ask = {str(i): {"english": CLEARER.get(x, x), "what it is": kind(x, said)} for i, x in enumerate(lines)}
    shape = {"type": "json_schema", "json_schema": {"name": "lines", "schema": {
        "type": "object", "properties": {k: {"type": "string"} for k in ask},
        "required": list(ask), "additionalProperties": False,
    }}}
    name = LANGUAGES[language]["name"]
    system = rules(language) + f"Return JSON with the same keys. Each value is only the {name} translation of that line, never the English."
    try:
        reply = json.loads(think(f"Translate each line into {name}:\n" + json.dumps(ask, ensure_ascii=False), system=system, effort="none",
                                 temperature=0.2, max_tokens=9000, response_format=shape))
    except (TypeError, ValueError):
        return {}
    return {x: clean(reply.get(str(i), "")) for i, x in enumerate(lines)}


def translate(text, said, language):
    system = f"{rules(language)}What it is: {kind(text, said)}. Return only the translation."
    return clean(think(CLEARER.get(text, text), system=system, effort="none", temperature=0.6, max_tokens=1500))


def check_many(pairs):
    """Prism checks up to 12 translations in one request."""
    state = "\n\n".join(f"Pair {i}\nEnglish: {CLEARER.get(a, a)}\nTranslation: {b}" for i, (a, b) in enumerate(pairs))
    answer = decide(state, {str(i): {
        "type": "noul", "instructions": f"In pair {i}, does the translation mean the same as the English, with nothing important missing or added?",
    } for i in range(len(pairs))})
    return [answer[str(i)].noul for i in range(len(pairs))]


def same_meaning(text, translated):
    answer = decide(f"English: {CLEARER.get(text, text)}\nTranslation: {translated}", {"same": {
        "type": "noul", "instructions": "Does the translation mean the same as the English, with nothing important missing or added?",
    }})
    return answer["same"].noul


def usable(text, translated):
    if not re.search(r"[\u0900-\u0dff]", translated or ""):
        return False  # still in English
    if re.search(r"[\[\]]|[A-Za-z]{2,}", re.sub(r"\{\w+\}|Sarvam AI|ADHD|\bAI\b", "", translated)):
        return False  # brackets that were not there, or English left in
    if text.endswith(" …") and (not translated.endswith("…") or "/" in translated):
        return False  # the person goes on where the … is, and two forms with a slash cannot be said aloud
    return set(re.findall(r"\{[^}]*\}?", translated)) == set(re.findall(r"\{[^}]*\}", text))


def one(job):
    """Check a first translation, and try again if it is missing or doubtful."""
    text, first, score, said, language = job
    best = first
    for _ in range(3):
        if score >= 0.7:
            break
        again = translate(text, said, language)
        if usable(text, again) and (agrees := same_meaning(text, again)) > score:
            best, score = again, agrees
    return text, best, score


def main():
    lines, said = english()
    redo = "--redo" in sys.argv
    only = [x for x in sys.argv[1:] if x in LANGUAGES]
    with ThreadPoolExecutor(4) as pool:
        for language in only or LANGUAGES:
            if language == "en-IN":
                continue
            path = CONTENT / "words" / f"{language}.json"
            old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if old.get("_checked_by_native_speaker"):
                continue
            words = {} if redo else old.get("words", {})
            doubtful = {} if redo else old.get("_doubtful", {})
            todo = [x for x in lines if x not in words and x not in by_hand(language)]
            groups = [todo[i:i + 12] for i in range(0, len(todo), 12)]
            first = {}
            for part in pool.map(lambda g: translate_many(g, said, language), groups):
                first.update({k: v for k, v in part.items() if usable(k, v)})
            pairs = list(first.items())
            groups = [pairs[i:i + 12] for i in range(0, len(pairs), 12)]
            scores = [x for part in pool.map(check_many, groups) for x in part]
            score = {k: x for (k, _), x in zip(pairs, scores)}
            for text, translated, sure in pool.map(one, [(x, first.get(x), score.get(x, -1.0), said, language) for x in todo]):
                if translated:
                    words[text] = translated
                    if sure < 0.6:
                        doubtful[text] = round(sure, 2)
            words |= by_hand(language)
            doubtful = {k: v for k, v in doubtful.items() if k not in by_hand(language)}
            for text, translated in words.items():
                if text[-1] not in ".?!":  # a label, not a sentence
                    words[text] = translated.rstrip(" .।")
            path.write_text(json.dumps({
                "_checked_by_native_speaker": False,
                "_doubtful": {k: v for k, v in doubtful.items() if k in lines},
                "words": {k: words[k] for k in lines if k in words},
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(language, len(todo), "translated,", len(doubtful), "doubtful,", len(lines) - len(words), "missing", flush=True)


if __name__ == "__main__":
    main()
