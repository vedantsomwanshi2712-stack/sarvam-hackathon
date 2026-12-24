# Interview practice coach

Interview practice for job seekers with disabilities, in Indian languages. It never interrupts, and it never grades how you speak.

Built for the Sarvam Year-End Hackathon. Work in progress.

## Setup

Needs Python 3.9 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # then paste your Sarvam API key into .env
python try_it.py
```

## Sarvam products used

| Product | Model | Used for |
|---|---|---|
| Sarvam 105B | `sarvam-105b` | Reacting to answers and wording the notes |
| Saaras | `saaras:v4` | Turning spoken answers into text |
| Bulbul | `bulbul:v4-flash` | The interviewer's voice |
| Prism | `sarvam-prism` | Checking what an answer covered |

## Demo

_Live link and demo video go here._

## The character

A cartoon interviewer with full hands and an expressive face, shared by the voice interview and the sign language questions. See [web/character](web/character/README.md).
