"""One small wrapper around the Sarvam products this project uses.

The API key is read from the .env file. It never appears in the code.
"""
import base64
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from sarvamai import SarvamAI
from sarvamai.play import save

load_dotenv(Path(__file__).parent / ".env")

_client = None
RETRY = {"max_retries": 4}  # when Sarvam says "too many requests", wait and try again


def client():
    global _client
    if _client is None:
        key = os.getenv("SARVAM_API_KEY", "").strip()
        if not key or key == "paste_your_key_here":
            sys.exit("No API key yet. Open .env and paste your key after SARVAM_API_KEY=")
        _client = SarvamAI(api_subscription_key=key)
    return _client


def think(prompt, system="Answer clearly and briefly.", effort="low", **options):
    """Sarvam 105B: text in, text out. effort="none" is the fastest."""
    reply = client().chat.completions_v2(
        model="sarvam-105b",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        reasoning_effort=effort,
        **options,
        request_options=RETRY,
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


def speak_bytes(text, language, speaker, pace=1.0):
    """Bulbul: text in, MP3 bytes out, ready to send to a browser."""
    reply = client().text_to_speech.convert(
        text=text,
        language_code=language,
        model="bulbul:v4-flash",
        speaker=speaker,
        pace=pace,
        enable_preprocessing=True,
        output_audio_codec="mp3",
        speech_sample_rate=48000,  # the usual 22050 sounds dull
        request_options=RETRY,
    )
    return base64.b64decode(reply.audios[0])


def listen_bytes(wav, language, mode="codemix"):
    """Saaras: WAV bytes in (30 seconds at most), text out.

    codemix keeps English work words in English letters inside another language: "मुझे written instructions चाहिए".
    With transcribe, "NVDA" came back spelled out in Hindi or Tamil letters. tests/check_listening.py compares the two.
    """
    result = client().speech_to_text.transcribe(
        file=("answer.wav", wav, "audio/wav"),
        model="saaras:v4",
        mode=mode,
        language_code=language,
        request_options=RETRY,
    )
    return result.transcript or ""


def translate(text, source, target):
    """Sarvam Translate: text in one language in, the same text in another out. Knows all 22 official Indian languages."""
    result = client().text.translate(
        input=text[:2000],
        source_language_code=source,
        target_language_code=target,
        model="sarvam-translate:v1",
        speaker_gender="Male",  # in Urdu and Hindi this gives the polite plural, which is used for everyone
        request_options=RETRY,
    )
    return result.translated_text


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
        model="sarvam-prism", state=state, questions=questions, request_options=RETRY
    )
    return result.answers
