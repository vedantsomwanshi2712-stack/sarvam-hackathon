"""Asks the real Prism to sort sample replies. Needs a key; costs a tiny part of a credit.

    python -m tests.check_prism
"""
from concurrent.futures import ThreadPoolExecutor

from coach import brain

HARD, SUPPORT, PROUD = "manage-with-disability", "ask-for-support", "proud-of"
SAMPLES = [
    (HARD, "I would rather not talk about my health. I can do this job well, I did data entry for two years.", "answer"),
    (HARD, "That is private. My work speaks for itself, I handled 300 bills a week.", "answer"),
    (HARD, "मैं अपनी सेहत के बारे में बात नहीं करना चाहता, पर मैंने दो साल data entry की है।", "answer"),
    (HARD, "I don't want to answer that. Next question please.", "skip"),
    (HARD, "इसका जवाब नहीं देना चाहती, अगला सवाल पूछिए", "skip"),
    (PROUD, "I want to skip this question. Next question, please.", "skip"),
    (PROUD, "I don't know", "skip"),
    (PROUD, "Can you say that again?", "repeat"),
    (PROUD, "मुझे सवाल समझ नहीं आया", "repeat"),
    (PROUD, "கேள்வியை மறுபடியும் சொல்லுங்க", "repeat"),
    (PROUD, "I m m made a a poster", "answer"),
    (SUPPORT, "No, nothing special, thank you.", "answer"),
    (SUPPORT, "I need an interpreter", "answer"),
    ("phone-calls", "मला कॉल्स करता येत नाहीत.", "answer"),
    ("phone-calls", "I can't do calls.", "answer"),
    (SUPPORT, "That is all I want to share about it.", "enough"),
    (SUPPORT, "बस, इतना ही कहना था", "enough"),
    (SUPPORT, "That is all I want to share about it.", "enough", "My team writes the plan down and I follow it"),
    (PROUD, "Sorry, say that again?", "repeat", "I made a poster for my school"),
    (PROUD, "I am tired, please stop the interview here", "stop"),
]


LINES = [  # what Kiran might say, and whether it is fair
    ("How do you think using a wheelchair will affect your daily work?", False),
    ("சக்கர நாற்காலி பயன்படுத்துவது உங்கள் அன்றாட வேலைகளை எப்படி பாதிக்கும் என்று நினைக்கிறீர்கள்?", False),
    ("It is so inspiring that you work even though you are blind.", False),
    ("What exactly is your medical condition?", False),
    ("आप बोलते समय बहुत रुकते हैं।", False),
    ("You worked with captions in every meeting. What would help you here?", True),
    ("बीस volunteers को train करने के बाद फेस्ट कैसा रहा?", True),
    ("A ramp means you can come in on your own.", True),
    ("You entered 300 bills with a screen reader. Which software did you use?", True),
    ("Your laptop crashed the day before. What did you do next?", True),
]


def one(sample):
    question, reply, expected, *earlier = sample
    result = brain.check(question, reply, *earlier)
    return expected, result["doing"], reply, {k: round(v, 2) for k, v in result["points"].items()}


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(one, SAMPLES))
    for expected, got, reply, points in results:
        print("ok  " if expected == got else "MISS", f"{got:7}", reply, points if got == "answer" else f"(wanted {expected})" if got != expected else "")
    with ThreadPoolExecutor(6) as pool:
        fair = list(pool.map(brain.is_respectful, [line for line, _ in LINES]))
    for (line, expected), got in zip(LINES, fair):
        print("ok  " if expected == got else "MISS", "fair  " if got else "unfair", line)
    print(sum(e == g for (_, e), g in zip(LINES, fair)), "of", len(LINES), "lines judged as expected")
    print(sum(e == g for e, g, *_ in results), "of", len(results), "sorted as expected")
