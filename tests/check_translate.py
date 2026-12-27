"""Does a question keep its meaning in the second languages? Uses credits: about 120 calls a language.

    python -m tests.check_translate            # every second language
    python -m tests.check_translate ur-IN      # one of them

Each question goes from English to the language and back, and Prism says if it still asks the same thing.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from coach import brain
from sarvam_client import decide, translate

SAME = {"same": {"type": "noul", "instructions": "Do A and B ask the same thing?"}}
FOLLOW_UPS = ["How did you do that?", "What happened after that?", "How did you help the customer?", "What would you do first?", "Can you give me one example?"]


def patiently(call, *args):
    for wait in (4, 8, 16):
        try:
            return call(*args)
        except Exception:  # too many requests in one minute
            time.sleep(wait)
    return call(*args)


def there_and_back(question, language):
    there = patiently(brain.in_second_language, question, "en-IN", language)
    back = patiently(translate, there, language, "en-IN")
    return question, there, back, patiently(decide, f"A: {question}\nB: {back}", SAME)["same"].noul


def main(languages):
    questions = [q["easy"] for q in brain.SCRIPT["questions"]] + FOLLOW_UPS
    for language in languages:
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda q: there_and_back(q, language), questions))
        lost = [r for r in results if r[3] < 0.5]
        print(f"{language}: {len(questions) - len(lost)} of {len(questions)} kept their meaning, average {sum(r[3] for r in results) / len(results):.2f}")
        for question, there, back, same in lost:
            print(f"   {same:.2f}  {question}  ->  {there}  ->  {back}")


if __name__ == "__main__":
    main(sys.argv[1:] or list(brain.SECOND_LANGUAGES))
