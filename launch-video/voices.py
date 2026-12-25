"""Records every voice in the film with Bulbul, into build/vo. Needs a Sarvam key.

The person's answer is a computer voice too. Swap c1 to c4 for a real recording when there is one.
"""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from sarvam_client import RETRY, client  # noqa: E402

KIRAN, PERSON, BOT = "simran_en_conversation", "dev_en_conversational", "shubh_en_numbers"
LINES = {
    "bot1": ("Tell me about something you are proud of.", BOT, 1.05),
    "bot2": ("Thank you. Next question.", BOT, 1.15),
    "c1": ("I started a reading hour at my local library.", PERSON, 0.95),
    "c2": ("On the first day, only two children came.", PERSON, 0.92),
    "c3": ("By March, it was forty.", PERSON, 0.9),
    "c4": ("That is my answer.", PERSON, 0.95),
    "k1": ("Hi, I'm Kiran, an interview coach for people with disabilities.", KIRAN, 0.95),
    "k3": ("Your turn ends when you say so. Not when you go quiet.", KIRAN, 0.95),
    "k4": ("I write you notes on what you said. Never on how you said it.", KIRAN, 0.95),
    "k5": ("And we practise the hard moments.", KIRAN, 0.95),
    "k6": ("We did not arrange an interpreter today. Shall we just begin?", KIRAN, 0.95),
    "k7a": ("Type instead of talking.", KIRAN, 0.95),
    "k7b": ("Go slower.", KIRAN, 0.9),
    "k7c": ("Go bigger.", KIRAN, 0.95),
    "k7d": ("Go hands free.", KIRAN, 0.95),
    "d1": ("In an interview, you stop to think.", KIRAN, 0.92),
    "d2": ("And if you have a disability, you may need longer.", KIRAN, 0.92),
    "d3": ("So we built an interviewer that waits.", KIRAN, 0.92),
    "s1": ("Interview practice, for people with disabilities.", KIRAN, 0.98),
    "s2": ("What job would you like to practise for?", KIRAN, 0.95),
    "k8": ("So, whenever you are ready.", KIRAN, 0.9),
}


def record(name, text, language, speaker, pace):
    reply = client().text_to_speech.convert(
        text=text, language_code=language, model="bulbul:v4-flash", speaker=speaker, pace=pace,
        enable_preprocessing=True, output_audio_codec="wav", speech_sample_rate=48000, request_options=RETRY,
    )
    (HERE / "build" / "vo" / f"{name}.wav").write_bytes(base64.b64decode(reply.audios[0]))


(HERE / "build" / "vo").mkdir(parents=True, exist_ok=True)
only = sys.argv[1:]  # python voices.py k8 records just that line
for name, (text, speaker, pace) in LINES.items():
    if not only or name in only:
        record(name, text, "en-IN", speaker, pace)
languages = json.loads((HERE.parent / "content" / "languages.json").read_text())
for code, language in languages.items():
    if code != "_note" and not only:
        record(f"l_{code[:2]}", language["own"], code, language["voice"], 0.95)
