"""The web server. Keeps the Sarvam key away from the browser.

    uvicorn coach.server:app --reload
"""
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sarvamai.core.api_error import ApiError

from sarvam_client import client, listen_bytes, speak_bytes

from . import brain
from .interview import Interview, background


@asynccontextmanager
async def key_first(app):
    client()  # stops with a clear message when there is no key, before any visitor arrives
    yield


app = FastAPI(title="Interview practice coach", lifespan=key_first)
# Level 4, not the usual 9: the character is almost as small, and the slow free server sends it about ten times faster.
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=4)

KEEP_SECONDS = 60 * 60  # an interview is forgotten an hour after its last use
INDIA = timezone(timedelta(hours=5, minutes=30))
MAX_CLIP = 16000 * 2 * 29 + 1000  # Saaras takes up to 30 seconds at a time
PACES = {"slower": 0.7, "slow": 0.85, "normal": 1.0, "fast": 1.15}  # 1.0 is the voice's own speed; far from it, it sounds stiff

interviews = {}
lock = Lock()


class Budget:
    """Stops a public link from using up the credits. Prices are Sarvam's, in rupees."""

    limit = float(os.getenv("DAILY_RUPEES", "60"))
    each = float(os.getenv("INTERVIEW_RUPEES", "20"))  # so that one visitor cannot use up the whole day
    day = None
    spent = 0.0

    @classmethod
    def add(cls, rupees, interview=None):
        today = datetime.now(INDIA).date()
        with lock:
            if cls.day != today:
                cls.day, cls.spent = today, 0.0
            cls.spent += rupees
            if interview:
                interview.spent += rupees

    @classmethod
    def check(cls, interview=None, may_finish=False):
        """may_finish: someone already in an interview can finish it after the day's limit is reached."""
        cls.add(0)
        if interview and interview.spent >= cls.each:
            raise HTTPException(503, "This interview has reached its limit. Please end it to see your notes.")
        if cls.spent >= cls.limit and not may_finish:
            raise HTTPException(503, "Today's free practice limit has been reached. Please come back tomorrow.")


@app.exception_handler(ApiError)
async def sarvam_failed(request, error):
    print("Sarvam error", error.status_code, str(error.body)[:300])
    return Response('{"detail":"The AI service did not answer. Please try again."}', 502, media_type="application/json")


def find(interview_id):
    now = time.time()
    with lock:
        for key in [k for k, v in interviews.items() if now - v.touched > KEEP_SECONDS]:
            del interviews[key]
        interview = interviews.get(interview_id)
    if not interview:
        raise HTTPException(404, "This interview has ended. Please start again.")
    interview.touched = now
    return interview


class Start(BaseModel):
    language: str
    easy: bool = False
    practice: Literal["all", "short", "hard", "signed"] = "all"
    name: str = Field("", max_length=40)


class Again(BaseModel):
    question: str


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=6000)


@app.get("/api/options")
def options():
    languages = [{"code": k, **{x: v[x] for x in ("name", "own", "done")}} for k, v in brain.LANGUAGES.items()]
    also = [{"code": k, "name": v["name"], "own": v["own"]} for k, v in (brain.LANGUAGES | brain.SECOND_LANGUAGES).items()]
    return {"languages": languages, "also": also, "signed": bool(brain.signed_clips()), "hard": brain.hard_moments() > 1, **brain.SETUPS}


@app.get("/api/words/{language}")
def words(language: str):
    """The screen in another language."""
    return brain.WORDS.get(language, {})


@app.post("/api/interviews")
def start(body: Start):
    if body.language not in brain.LANGUAGES:
        raise HTTPException(400, "That language is not available yet.")
    if body.practice == "signed" and not brain.signed_clips():
        raise HTTPException(400, "There is nothing to say here.")
    Budget.check()
    interview = Interview(body.language, body.easy, body.practice, body.name)
    lines = interview.start()
    Budget.add(0.05)
    with lock:
        interviews[interview.id] = interview
    return {"id": interview.id, "lines": lines}


@app.post("/api/interviews/{interview_id}/listen")
async def listen(interview_id: str, request: Request):
    """One stretch of speech in, its words out. A pause never ends the turn."""
    interview = find(interview_id)
    Budget.check(interview, may_finish=True)
    wav = b""
    async for part in request.stream():
        wav += part
        if len(wav) > MAX_CLIP:
            raise HTTPException(413, "That clip is too long.")
    text = await run_in_threadpool(listen_bytes, wav, interview.language)
    Budget.add(len(wav) / 32000 / 60 * 0.49, interview)
    done, text = brain.ends_turn(text.strip(), interview.language)
    return {"text": text, "done": done}


@app.post("/api/interviews/{interview_id}/answer")
def answer(interview_id: str, body: Answer):
    interview = find(interview_id)
    Budget.check(interview, may_finish=True)
    with interview.lock:  # one answer at a time, even if it is sent twice
        if interview.finished:
            raise HTTPException(409, "This interview is finished.")
        lines = interview.answer(body.text)
        interview.prepare_notes()
    Budget.add(0.1, interview)
    return {"lines": lines}


@app.post("/api/interviews/{interview_id}/help")
def help_me(interview_id: str):
    """For someone who is stuck on the question."""
    interview = find(interview_id)
    with interview.lock:
        if interview.finished:
            raise HTTPException(409, "This interview is finished.")
        return interview.help()


@app.get("/api/interviews/{interview_id}/also/{line}")
def also(interview_id: str, line: int, language: str):
    """The question in one of Kiran's lines, in a second language."""
    interview = find(interview_id)
    if language not in brain.LANGUAGES | brain.SECOND_LANGUAGES or line not in interview.asks:
        raise HTTPException(404, "There is nothing to say here.")
    Budget.check(interview, may_finish=True)
    said = interview.in_second_language(line, language)
    Budget.add(len(interview.asks[line][0]) * 0.002, interview)
    return said


@app.post("/api/interviews/{interview_id}/english")
def english(interview_id: str, body: Again):
    """The example answer from one note, in English."""
    interview = find(interview_id)
    Budget.check(interview, may_finish=True)
    with interview.lock:
        made = interview.in_english(body.question)
    Budget.add(0.05, interview)
    if not made:
        raise HTTPException(502, "It did not work this time. Please try again.")
    return made


@app.post("/api/interviews/{interview_id}/again")
def again(interview_id: str, body: Again):
    """Practise one answered question again."""
    interview = find(interview_id)
    if not interview.answers.get(body.question):
        raise HTTPException(404, "There is nothing to say here.")
    Budget.check(interview)
    with interview.lock:
        return {"lines": interview.try_again(body.question)}


@app.get("/api/interviews/{interview_id}/voice/{line}")
def voice(interview_id: str, line: int, pace: str = "normal"):
    interview = find(interview_id)
    if not 0 <= line < len(interview.lines) or pace not in PACES:
        raise HTTPException(404, "There is nothing to say here.")
    Budget.check(interview, may_finish=True)
    text = interview.lines[line]
    language = "en-IN" if line in interview.english_lines else interview.language
    sound = speak_bytes(text, language, brain.LANGUAGES[language]["voice"], PACES[pace])
    Budget.add(len(text) * 0.002, interview)
    return Response(sound, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.post("/api/interviews/{interview_id}/notes")
def notes(interview_id: str):
    interview = find(interview_id)
    if interview.spent >= Budget.each + 2:  # notes still open after the limit, but not forever
        Budget.check(interview)
    with interview.lock:
        message = background.submit(interview.employer_message)
        interview.start_overall()
        found = interview.notes()
        try:
            request = message.result(timeout=25)
        except Exception:  # the notes matter more
            request = None
        try:
            overall = interview.overall()
        except Exception:
            overall = None
        if overall:
            words = " ".join([overall["summary"], *overall["went_well"], *overall["work_on"]])
            overall = overall | {"line": interview.say(words)["line"]}
    Budget.add(0.5, interview)
    return {"notes": found, "overall": overall, "request": request, "next": interview.practise_next()}


@app.get("/api/interviews/{interview_id}/still-here", status_code=204)
def still_here(interview_id: str):
    """The page calls this every few minutes, so a long break never ends the interview."""
    find(interview_id)


@app.delete("/api/interviews/{interview_id}")
def forget(interview_id: str):
    with lock:
        interviews.pop(interview_id, None)
    return {"forgotten": True}


@app.middleware("http")
async def remember_big_files(request, call_next):
    """The character and the 3D library rarely change, so a phone downloads them once a day at most.
    Everything else is checked with the server on each visit. Without that, a browser can mix an old page with a new one after an update."""
    reply = await call_next(request)
    if request.url.path.startswith(("/vendor/", "/fonts/anek-", "/fonts/names-", "/fonts/display-", "/fonts/bignames-", "/hello/", "/sample/", "/try/", "/character/character.glb")) and reply.status_code == 200:
        reply.headers["Cache-Control"] = "public, max-age=86400"
    else:
        reply.headers.setdefault("Cache-Control", "no-cache")  # an unchanged file is not downloaded again
    return reply


class Site(StaticFiles):
    async def get_response(self, path, scope):
        """The pages for checking signs show clips no signer has approved, so visitors to the live site can't open them.
        The path arrives here already tidied, so an address like //signing/check.html is caught too."""
        page = path == "signing" or (path.startswith("signing/") and path.endswith(".html"))
        if page and os.getenv("SHOW_UNCHECKED_SIGNS") != "1":
            raise HTTPException(404)
        return await super().get_response(path, scope)


app.mount("/", Site(directory=Path(__file__).resolve().parents[1] / "web", html=True))
