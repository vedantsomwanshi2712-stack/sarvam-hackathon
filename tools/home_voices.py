"""Records the voices for the home page, once in each language. Needs a key; costs a few rupees in all.

    python tools/home_voices.py            every language
    python tools/home_voices.py hi-IN      one language

hello/<language>.mp3    Kiran says hello
sample/<language>.mp3   a short example of a practice, with a real pause in the middle of an answer
try/<language>-*.mp3     the question and the answer that people can try in five setups
sample/<language>.json  who speaks when, and how loud, so the page can draw the voices
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coach.brain import LANGUAGES, in_language  # noqa: E402
from sarvam_client import speak_bytes  # noqa: E402

RATE = 24000
STEP = 0.05  # seconds in each level
HELLO = "Hi, I'm Kiran. Let's practise your interview."
# "try it yourself": the question, the plain question at the slow pace, an answer, and the phrase that ends a turn
TRY = {"ask": ("kiran", "What are your strengths?", 0.95), "plain": ("kiran", "What are you good at?", 0.8), "answer": ("person", "I am careful with numbers.", 0.95), "end": ("person", None, 0.95)}
# who, what, and the quiet time after it
SAMPLE = [
    ("kiran", "What are your strengths?", 0.9),
    ("person", "I am careful with numbers.", 4.2),  # the pause that never ends the turn
    ("person", "I kept the accounts for our college festival, and I found a mistake in a bill.", 1.1),
    ("kiran", "What did you do when you found it?", 0.9),
    ("person", "I told our treasurer, and we paid the right amount.", 0.6),
]
# a man's voice, so that the two are easy to tell apart. Bulbul has none made for Malayalam or Odia, so those borrow a Hindi one.
PEOPLE = {
    "en": "deven_en_conversation", "hi": "rahul_hi_conversational", "bn": "arnab_bn_conversation", "gu": "bhavik_gu_conversation",
    "kn": "chetan_kn_conversation", "ml": "rahul_hi_conversational", "mr": "nilesh_mr_conversation", "od": "rahul_hi_conversational",
    "pa": "anand_pa_conversation", "ta": "gokul_ta_narration", "te": "tarun_te_narration",
}


def ffmpeg(data, *options):
    return subprocess.run(["ffmpeg", "-v", "error", "-i", "pipe:0", *options, "pipe:1"], input=data, stdout=subprocess.PIPE, check=True).stdout


def samples(mp3):
    sound = np.frombuffer(ffmpeg(mp3, "-f", "s16le", "-ac", "1", "-ar", str(RATE)), np.int16).astype(np.float32) / 32768
    loud = np.flatnonzero(np.abs(sound) > 0.01)
    return sound[max(0, loud[0] - 1200): loud[-1] + 3600]


def pack(sound):
    raw = (sound * 32767).astype(np.int16).tobytes()
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0", "-b:a", "48k", "-f", "mp3", "pipe:1"], input=raw, stdout=subprocess.PIPE, check=True).stdout


for code in sys.argv[1:] or LANGUAGES:
    kiran = LANGUAGES[code]["voice"]
    (ROOT / "web/hello").mkdir(exist_ok=True)
    (ROOT / "web/sample").mkdir(exist_ok=True)
    (ROOT / "web/hello" / f"{code}.mp3").write_bytes(ffmpeg(speak_bytes(in_language(HELLO, code), code, kiran, 0.95), "-ac", "1", "-b:a", "48k", "-f", "mp3"))
    (ROOT / "web/try").mkdir(exist_ok=True)
    for name, (who, text, pace) in TRY.items():
        said = in_language(text, code) if text else LANGUAGES[code]["done"]
        part = samples(speak_bytes(said, code, kiran if who == "kiran" else PEOPLE[code[:2]], pace))
        (ROOT / "web/try" / f"{code}-{name}.mp3").write_bytes(pack(part))
    sound, lines = [np.zeros(int(RATE * 0.2), np.float32)], []
    for who, text, quiet in SAMPLE:
        part = samples(speak_bytes(in_language(text, code), code, kiran if who == "kiran" else PEOPLE[code[:2]], 0.95))
        start = sum(map(len, sound)) / RATE
        lines.append({"who": who, "text": text, "from": round(start, 2), "to": round(start + len(part) / RATE, 2)})
        sound += [part, np.zeros(int(RATE * quiet), np.float32)]
    sound = np.concatenate(sound)
    size = int(RATE * STEP)
    pieces = sound[: len(sound) // size * size].reshape(-1, size)
    levels = np.minimum(1, np.sqrt((pieces**2).mean(axis=1)) * 4)
    mp3 = pack(sound)
    (ROOT / "web/sample" / f"{code}.mp3").write_bytes(mp3)
    (ROOT / "web/sample" / f"{code}.json").write_text(json.dumps({"seconds": round(len(sound) / RATE, 2), "lines": lines, "levels": [round(float(x), 2) for x in levels]}) + "\n")
    print(code, round(len(sound) / RATE, 1), "s", len(mp3) // 1024, "KB", flush=True)
