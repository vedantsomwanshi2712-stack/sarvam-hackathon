"""Try each Sarvam product once. Costs well under 1 credit in total.

    python try_it.py          run all five
    python try_it.py think    run just one (think, speak, listen, decide or translate)
"""
import sys
from pathlib import Path

from sarvam_client import decide, listen, speak, think, translate

SAMPLE = "नमस्ते! आज से हमारा hackathon शुरू है। क्या आप ready हैं?"


def try_think():
    print("105B says:", think("Say hello in Hindi and in Marathi, one line each."))


def try_speak():
    print("Bulbul saved:", speak(SAMPLE, "hello.wav"))


def try_listen():
    if not Path("hello.wav").exists():
        try_speak()
    print("Saaras heard:", listen("hello.wav"))


def try_decide():
    answers = decide(
        "I led a team of four and we finished the project two days early.",
        {
            "specific": {
                "type": "noul",
                "instructions": "Does this answer give a specific result?",
            }
        },
    )
    print("Prism says:", answers["specific"])


def try_translate():
    print("Sarvam Translate says:", translate("What are your strengths?", "en-IN", "ur-IN"))


STEPS = {"think": try_think, "speak": try_speak, "listen": try_listen, "decide": try_decide, "translate": try_translate}

if __name__ == "__main__":
    chosen = sys.argv[1:] or list(STEPS)
    for name in chosen:
        if name not in STEPS:
            sys.exit(f"Unknown step '{name}'. Choose from: {', '.join(STEPS)}")
        STEPS[name]()
