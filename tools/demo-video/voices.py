"""Records the narrator and the candidate with Bulbul, into build/voices. Needs a Sarvam key.

The candidates are computer voices for now (c_ in Hindi, e_ in English). To use a real person, put their recording at build/voices/<name>.wav
and film again (node film.js record, then node film.js film).
    python voices.py [name ...]
"""
import base64
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
from sarvam_client import RETRY, client  # noqa: E402

SPEAKERS = {"n": ("shubh_en_narration", "en-IN"), "s": ("shubh_en_narration", "en-IN"), "c": ("kabir_hi_conversational", "hi-IN"), "e": ("zarina_en_conversation", "en-IN")}


def record(item):
    name, text = item
    speaker, language = SPEAKERS[name[0]]
    reply = client().text_to_speech.convert(text=text, language_code=language, model="bulbul:v4-flash", speaker=speaker, pace=1.0,
                                            output_audio_codec="wav", speech_sample_rate=48000, request_options=RETRY)
    (HERE / "build/voices" / f"{name}.wav").write_bytes(base64.b64decode(reply.audios[0]))


(HERE / "build/voices").mkdir(parents=True, exist_ok=True)
lines = json.loads((HERE / "script.json").read_text())
wanted = {k: v["say"] for k, v in lines.items() if not sys.argv[1:] or k in sys.argv[1:]}
with ThreadPoolExecutor(3) as pool:
    list(pool.map(record, wanted.items()))
