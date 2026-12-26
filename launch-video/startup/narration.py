"""Records the narrator (n1 to n12) and the candidate (p1, p2) of the second film with Bulbul, into ../build/vo. Needs a Sarvam key.

Each passage is read in one go, at the voice's own speed, then cut between sentences. Lines recorded one by one,
or slowed down, sound stiff. Every passage is read a few times, and the smoothest reading is kept: right words,
fewest breaks inside a sentence, most movement in the voice.
    python narration.py [voice] [n10 ...]
"""
import base64
import io
import itertools
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent))
from sarvam_client import RETRY, client, listen_bytes  # noqa: E402

VOICE = sys.argv[1] if len(sys.argv) > 1 else "simran_en_narration"
OUT, R, TAKES = HERE.parent / "build" / "vo", 48000, 4
PASSAGES = [
    ["You're in an interview, and you stop to think.", "If you have a disability, you might need a little longer.", "So we built an interviewer that waits."],
    ["This is interview practice, for people with disabilities."],
    ["You can type instead of talking.", "Make the words bigger.", "Slow it down.", "Or go hands-free."],
    ["You can practise the hard moments too."],
    ["What support or help do you need in the workplace?"],
    ["You get notes on what you said, never on how you said it."],
    ["What job would you like to practise for?"],
]
CANDIDATE = "dev_en_conversational", ["On the first day, only two children came.", "By March, it was forty."]


def words(text):
    text = text.lower().replace("you are", "you're").replace("practice", "practise").replace("didn't", "did not")
    text = text.replace("1st", "first").replace(" 2 ", " two ").replace("40", "forty")
    return re.sub(r"[^a-z ]", "", text.replace("-", " ")).split()


def wav(x):
    f = io.BytesIO()
    wavfile.write(f, R, (x * 32767).astype(np.int16))
    return f.getvalue()


def heard(x):
    quiet = np.zeros(int(0.3 * R))
    return words(listen_bytes(wav(np.concatenate([quiet, x, quiet])), "en-IN"))


def pauses(x):
    """Where the voice is silent, as (start, end) in samples."""
    step = R // 100
    low = [np.sqrt(np.mean(x[i:i + step] ** 2)) < 0.012 for i in range(0, len(x), step)]
    runs, at = [], 0
    for quiet, group in itertools.groupby(low):
        n = len(list(group))
        if quiet and n >= 10:
            runs.append((at * step, (at + n) * step))
        at += n
    return runs


def trim(x):
    loud = np.flatnonzero(np.abs(x) > 0.012)
    x = x[max(0, loud[0] - R // 50): loud[-1] + R // 12].copy()
    n = R // 100
    x[:n] *= np.linspace(0, 1, n)
    x[-n * 3:] *= np.linspace(1, 0, n * 3)
    return x


def take(passage, voice):
    reply = client().text_to_speech.convert(
        text=" ".join(passage), language_code="en-IN", model="bulbul:v4-flash", speaker=voice, pace=1.0,
        output_audio_codec="wav", speech_sample_rate=R, request_options=RETRY)
    x = wavfile.read(io.BytesIO(base64.b64decode(reply.audios[0])))[1].astype(float)
    x = trim(x / np.abs(x).max())
    if heard(x) != words(" ".join(passage)):
        return None
    inside = [p for p in pauses(x) if p[0] > 0 and p[1] < len(x)]
    if len(passage) == 1:
        return len(inside), [x], len(x) / R
    # find the pauses that fall between sentences: every piece has to say its own sentence
    share = np.cumsum([len(s) for s in passage])[:-1] / sum(len(s) for s in passage)
    guess = [sorted(inside, key=lambda p: abs(p[0] / len(x) - s))[:3] for s in share]
    for cuts in itertools.product(*guess):
        ends = [0, *((a + b) // 2 for a, b in cuts), len(x)]
        if ends != sorted(set(ends)):
            continue
        parts = [trim(x[a:b]) for a, b in zip(ends, ends[1:])]
        if all(heard(p) == words(s) for p, s in zip(parts, passage)):
            return len(inside) - len(cuts), parts, len(x) / R
    return None


number = {"n": itertools.count(1), "p": itertools.count(1)}
jobs = [([f"{who}{next(number[who])}" for _ in p], voice, p) for who, voice, p in [("n", VOICE, p) for p in PASSAGES] + [("p", *CANDIDATE)]]
with ThreadPoolExecutor(3) as pool:
    for names, voice, passage in jobs:
        if len(sys.argv) > 2 and not set(names) & set(sys.argv[2:]):  # narration.py simran_en_narration n10 records only that passage
            continue
        takes = [t for t in pool.map(take, [passage] * TAKES, [voice] * TAKES) if t]
        if not takes:
            sys.exit(f"No clean reading of: {passage}")
        best = min(takes, key=lambda t: (t[0], t[2]))
        for name, sentence, part in zip(names, passage, best[1]):
            (OUT / f"{name}.wav").write_bytes(wav(part * 0.95))
            print(name, f"{len(part) / R:.2f} s", f"{best[0]} breaks inside, {len(takes)} of {TAKES} clean", sentence)
