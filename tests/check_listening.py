"""Which Saaras mode keeps the words that matter in an interview? Needs a key; costs a few rupees.

    python -m tests.check_listening

People in India mix English work words into every language: "मुझे written instructions चाहिए". Bulbul reads out two such
answers in each language, and Saaras writes them down in both modes. We count how many of the English words come back
in English letters, and check that the "I'm done" phrase still ends the turn.
"""
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from coach import brain
from sarvam_client import listen_bytes, speak

MODES = ("transcribe", "codemix")  # the app uses codemix
SAID = [  # language, answer, the English words in it
    ("hi-IN", "मैं NVDA से काम करता हूँ और Excel में हिसाब रखता हूँ।", ["NVDA", "Excel"]),
    ("hi-IN", "मुझे ground floor desk और written instructions चाहिए।", ["ground floor", "written instructions"]),
    ("mr-IN", "मी NVDA वापरतो आणि Excel मध्ये हिशोब ठेवतो.", ["NVDA", "Excel"]),
    ("mr-IN", "मला sign language interpreter आणि captions लागतील.", ["sign language interpreter", "captions"]),
    ("bn-IN", "আমি NVDA ব্যবহার করি আর Excel-এ হিসাব রাখি।", ["NVDA", "Excel"]),
    ("bn-IN", "আমার sign language interpreter আর captions লাগবে।", ["sign language interpreter", "captions"]),
    ("gu-IN", "હું NVDA વાપરું છું અને Excel માં હિસાબ રાખું છું.", ["NVDA", "Excel"]),
    ("gu-IN", "મને written instructions અને extra time જોઈએ છે.", ["written instructions", "extra time"]),
    ("pa-IN", "ਮੈਂ ਦੋ ਸਾਲ data entry ਕੀਤੀ ਹੈ ਅਤੇ NVDA ਵਰਤਦਾ ਹਾਂ।", ["data entry", "NVDA"]),
    ("pa-IN", "ਮੈਨੂੰ written instructions ਅਤੇ extra time ਚਾਹੀਦਾ ਹੈ।", ["written instructions", "extra time"]),
    ("od-IN", "ମୁଁ NVDA ବ୍ୟବହାର କରେ ଏବଂ Excel ରେ ହିସାବ ରଖେ।", ["NVDA", "Excel"]),
    ("od-IN", "ମୋତେ written instructions ଏବଂ extra time ଦରକାର।", ["written instructions", "extra time"]),
    ("ta-IN", "நான் NVDA பயன்படுத்தி Excel இல் கணக்கு எழுதுவேன்.", ["NVDA", "Excel"]),
    ("ta-IN", "எனக்கு written instructions மற்றும் extra time வேண்டும்.", ["written instructions", "extra time"]),
    ("te-IN", "నేను NVDA తో పని చేస్తాను, Excel లో లెక్కలు చూస్తాను.", ["NVDA", "Excel"]),
    ("te-IN", "నాకు written instructions మరియు extra time కావాలి.", ["written instructions", "extra time"]),
    ("kn-IN", "ನಾನು NVDA ಬಳಸುತ್ತೇನೆ ಮತ್ತು Excel ನಲ್ಲಿ ಲೆಕ್ಕ ಬರೆಯುತ್ತೇನೆ.", ["NVDA", "Excel"]),
    ("kn-IN", "ನನಗೆ written instructions ಮತ್ತು extra time ಬೇಕು.", ["written instructions", "extra time"]),
    ("ml-IN", "ഞാൻ NVDA ഉപയോഗിക്കുന്നു, Excel ൽ കണക്ക് എഴുതുന്നു.", ["NVDA", "Excel"]),
    ("ml-IN", "എനിക്ക് written instructions ഉം extra time ഉം വേണം.", ["written instructions", "extra time"]),
]


def say(text, language, folder, name):
    file = Path(folder) / f"{name}.wav"
    speak(text, str(file), language, brain.LANGUAGES[language]["voice"])
    return file.read_bytes()


def kept(terms, heard):
    return sum(term.lower() in heard.lower() for term in terms)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(3) as pool:
        def answer(n):
            language, text, terms = SAID[n]
            wav = say(text, language, folder, n)
            return language, text, terms, {mode: listen_bytes(wav, language, mode) for mode in MODES}

        def ending(language):
            heard = listen_bytes(say(brain.LANGUAGES[language]["done"], language, folder, language), language)
            return language, heard, brain.ends_turn(heard, language)[0]

        answers, endings = list(pool.map(answer, range(len(SAID)))), list(pool.map(ending, brain.LANGUAGES))
    for language, text, terms, heard in answers:
        print(f"\n{language}  {text}", *(f"   {mode:10} {kept(terms, x)} of {len(terms)}  {x}" for mode, x in heard.items()), sep="\n")
    print()
    for language, heard, ended in endings:
        print("ok  " if ended else "MISS", language, heard)
    total = sum(len(terms) for _, _, terms, _ in answers)
    for mode in MODES:
        print(f"{mode}: {sum(kept(terms, heard[mode]) for _, _, terms, heard in answers)} of {total} English words kept in English")
    print(f"{sum(ended for *_, ended in endings)} of {len(endings)} end phrases still end the turn")
