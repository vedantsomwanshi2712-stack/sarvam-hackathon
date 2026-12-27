"""One spoken answer in each language, through all four Sarvam products. Needs a key; costs a few rupees.

    python -m tests.check_languages          # every language
    python -m tests.check_languages hi-IN    # one language

For each language: Bulbul reads out a sample answer, Saaras writes down what it heard, then the interview runs on
that text: 105B asks a follow-up and writes a note, and Prism checks both. A voice made by a computer is easier to
understand than a person, so this shows that a language works from end to end, not how well it understands everyone.
"""
import sys
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from coach import brain
from sarvam_client import listen_bytes, speak, think

ANSWER = "I worked in a shop for two years. I am good at keeping accounts."
SCRIPTS = {"en": "LATIN", "hi": "DEVANAGARI", "mr": "DEVANAGARI", "bn": "BENGALI", "gu": "GUJARATI", "kn": "KANNADA",
           "ml": "MALAYALAM", "od": "ORIYA", "pa": "GURMUKHI", "ta": "TAMIL", "te": "TELUGU"}


def letters(text):
    return "".join(c for c in unicodedata.normalize("NFC", text).lower() if unicodedata.category(c)[0] in "LMN")


def alike(a, b):
    return SequenceMatcher(None, letters(a), letters(b), autojunk=False).ratio()


def in_script(text, language):
    """Are most of the words in the language's own script? English work words are allowed in between."""
    words = [next((c for c in word if unicodedata.category(c)[0] == "L"), None) for word in text.split()]
    words = [unicodedata.name(c, "") for c in words if c]
    return sum(name.startswith(SCRIPTS[language[:2]]) for name in words) > len(words) / 2


def hear(text, language, folder):
    file = Path(folder) / f"{language}-{abs(hash(text))}.wav"
    speak(text, str(file), language, brain.LANGUAGES[language]["voice"])
    return listen_bytes(file.read_bytes(), language)


def check(language):
    said = ANSWER if language == "en-IN" else brain.clean(think(
        ANSWER, system=f"Translate into everyday spoken {brain.LANGUAGES[language]['name']}, in its own script. Return only the translation.",
        effort="none", temperature=0))
    done = brain.LANGUAGES[language]["done"]
    with tempfile.TemporaryDirectory() as folder:
        heard, heard_done = hear(said, language, folder), hear(done, language, folder)
    points = brain.check("strengths", heard)["points"]
    started = time.time()
    follow_up = brain.write_follow_up("strengths", heard, "example", language, False)
    waited = time.time() - started
    note = brain.write_note("strengths", heard, points, language, False) or {"came_through": ""}
    return {
        "heard": alike(said, heard) > 0.8, "end phrase": alike(done, heard_done) > 0.8,
        "follow-up": bool(follow_up) and in_script(follow_up, language),
        "note": bool(note["came_through"]) and in_script(note["came_through"], language),
    }, (said, heard, done, heard_done, f"{follow_up} ({waited:.1f} s)", note["came_through"])


def main(languages):
    good = 0
    with ThreadPoolExecutor(3) as pool:
        for language, (passed, shown) in zip(languages, pool.map(check, languages)):
            good += all(passed.values())
            print(f"\n{brain.LANGUAGES[language]['name']}: " + ", ".join(f"{k} {'ok' if v else 'WRONG'}" for k, v in passed.items()))
            print(*(f"   {x}" for x in shown), sep="\n")
    print(f"\n{good} of {len(languages)} languages work from end to end")


if __name__ == "__main__":
    main(sys.argv[1:] or [k for k in brain.LANGUAGES if not k.startswith("_")])
