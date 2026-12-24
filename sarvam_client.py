"""One small wrapper around the Sarvam products this project uses.

The API key is read from the .env file. It never appears in the code.
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sarvamai import SarvamAI
from sarvamai.play import save

load_dotenv(Path(__file__).parent / ".env")

_client = None


def client():
    global _client
    if _client is None:
        key = os.getenv("SARVAM_API_KEY", "").strip()
        if not key or key == "paste_your_key_here":
            sys.exit("No API key yet. Open .env and paste your key after SARVAM_API_KEY=")
        _client = SarvamAI(api_subscription_key=key)
    return _client


def think(prompt, system="Answer clearly and briefly."):
    """Sarvam 105B: text in, text out."""
    reply = client().chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        reasoning_effort="low",
    )
    return reply.choices[0].message.content


def speak(text, filename="output.wav", language="hi-IN", speaker="simran_enhi_customer"):
    """Bulbul: text in, audio file out."""
    audio = client().text_to_speech.convert(
        text=text,
        language_code=language,
        model="bulbul:v4-flash",
        speaker=speaker,
        output_audio_codec="wav",
    )
    save(audio, filename)
    return filename


def listen(filename, mode="transcribe", language="unknown"):
    """Saaras: audio file in (30 seconds at most), text out.

    mode: transcribe, translate (to English), verbatim, translit or codemix
    """
    with open(filename, "rb") as f:
        result = client().speech_to_text.transcribe(
            file=f,
            model="saaras:v4",
            mode=mode,
            language_code=language,
        )
    return result.transcript


def decide(state, questions):
    """Prism: a situation and some questions in, answers with probabilities out."""
    result = client().decisions.create(
        model="sarvam-prism", state=state, questions=questions
    )
    return result.answers
