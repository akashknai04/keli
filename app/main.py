"""Keli (ಕೇಳಿ) - study by ear. FastAPI app.

Flow: upload a chapter or paste text -> Document AI reads it -> Sarvam 105B writes a
spoken Kannada lesson and questions -> Bulbul speaks it -> the student answers out
loud -> Saaras transcribes -> 105B marks it and Bulbul speaks the feedback.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config, mockdata, pipeline, sarvam, store

@asynccontextmanager
async def lifespan(_app):
    store.init()
    yield


app = FastAPI(title="Keli", docs_url=None, redoc_url=None, lifespan=lifespan)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

UPLOAD_DIR = config.DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

GATE_COOKIE = "keli_pass"


def _pass_token() -> str:
    return hashlib.sha256(config.ACCESS_CODE.encode()).hexdigest()


def _unlocked(request: Request) -> bool:
    if not config.ACCESS_CODE:
        return True
    return hmac.compare_digest(request.cookies.get(GATE_COOKIE, ""), _pass_token())


@app.middleware("http")
async def access_gate(request: Request, call_next):
    """When KELI_ACCESS_CODE is set, nothing is served without the code."""
    path = request.url.path
    open_paths = {"/unlock", "/healthz", "/favicon.ico"}
    if _unlocked(request) or path in open_paths or path.startswith("/static"):
        return await call_next(request)
    if path.startswith("/api/"):
        return JSONResponse({"detail": "locked"}, status_code=401)
    return RedirectResponse("/unlock", status_code=303)


UNLOCK_HTML = """<!doctype html><html lang="kn"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Keli</title>
<style>body{background:#141317;color:#f4f1ea;font-family:system-ui,sans-serif;display:grid;
place-items:center;height:100vh;margin:0}form{background:#1d1c22;padding:2rem;border-radius:14px;
width:min(90vw,22rem)}h1{margin:0 0 .4rem;font-size:1.3rem}p{color:#b9b3a7;font-size:.9rem}
input{width:100%;padding:.7rem;border-radius:8px;border:1px solid #3a3742;background:#141317;
color:#fff;font-size:1rem;margin:.8rem 0}button{width:100%;padding:.7rem;border:0;border-radius:8px;
background:#e8a33d;color:#20180c;font-weight:600;font-size:1rem}</style>
<h1>ಕೇಳಿ · Keli</h1><p>Enter the access code from the submission.</p>
<form method="post" action="/unlock"><input name="code" autocomplete="off" autofocus
placeholder="access code"><button type="submit">Open</button></form></html>"""


@app.get("/unlock", response_class=HTMLResponse)
def unlock_page():
    return HTMLResponse(UNLOCK_HTML)


@app.post("/unlock")
def unlock(code: str = Form(default="")):
    if config.ACCESS_CODE and hmac.compare_digest(code.strip(), config.ACCESS_CODE):
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(
            GATE_COOKIE, _pass_token(), max_age=60 * 60 * 24 * 30,
            httponly=True, samesite="lax",
        )
        return response
    return HTMLResponse(UNLOCK_HTML.replace("Enter the access code from the submission.",
                                            "Wrong code, try again."), status_code=401)


def _audio(name: str) -> Path:
    return config.AUDIO_DIR / name


def _media_url(name: str) -> str:
    return f"/media/{name}"


def _read_source(upload: UploadFile | None, text: str) -> tuple[str, str]:
    """Return (source_text, kind). PDFs go through Document AI, pasted text is used as is."""
    if upload is not None and upload.filename:
        raw = upload.file.read()
        if not raw:
            raise HTTPException(400, "the uploaded file was empty")
        suffix = Path(upload.filename).suffix.lower()
        stored = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
        stored.write_bytes(raw)
        if suffix == ".pdf":
            if config.MOCK:
                return " ".join(s["script"] for s in mockdata.LESSON["sections"]), "pdf (mock)"
            try:
                return sarvam.digitise(stored), "pdf (Document AI)"
            except sarvam.SarvamError:
                # Fall back to the embedded text layer if Document AI is unavailable.
                from pypdf import PdfReader

                reader = PdfReader(io.BytesIO(raw))
                text = "\n".join((p.extract_text() or "") for p in reader.pages)
                if not text.strip():
                    raise HTTPException(
                        502,
                        "Document AI could not read this PDF and it has no text layer. "
                        "Try a text-based PDF or paste the text instead.",
                    )
                return text, "pdf (text layer fallback)"
        return raw.decode("utf-8", errors="replace"), "text file"
    if text and text.strip():
        return text, "pasted text"
    raise HTTPException(400, "upload a PDF or paste some text")


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "lessons": store.list_lessons(),
            "mock": config.MOCK,
            "key_ready": bool(config.SARVAM_API_KEY) or config.MOCK,
            "lang": config.LESSON_LANG,
            "voice": config.VOICE_LESSON,
        },
    )


@app.get("/healthz")
def healthz():
    return {"ok": True, "mock": config.MOCK, "key": bool(config.SARVAM_API_KEY)}


@app.post("/api/lessons")
async def create_lesson(
    file: UploadFile | None = File(default=None),
    text: str = Form(default=""),
    subject: str = Form(default=""),
):
    used = store.count_lessons_since(time.time() - 24 * 60 * 60)
    if used >= config.DAILY_LESSON_CAP:
        raise HTTPException(
            429,
            "ಇಂದಿನ ಪಾಠಗಳ ಮಿತಿ ಮುಗಿದಿದೆ · the daily lesson limit for this demo has been reached. "
            "Try again tomorrow, or run it locally from the repo.",
        )
    source_text, kind = _read_source(file, text)
    lesson_id = uuid.uuid4().hex[:12]

    if config.MOCK:
        lesson = mockdata.LESSON
    else:
        try:
            lesson = pipeline.build_lesson(source_text, subject=subject)
        except sarvam.SarvamError as exc:
            raise HTTPException(502, str(exc))

    # Speak every section once, up front, so the lesson is instant to play.
    for i, section in enumerate(lesson["sections"]):
        target = _audio(f"{lesson_id}_s{i}.wav")
        if config.MOCK:
            mockdata.audio_placeholder(target)
        else:
            try:
                sarvam.tts(section["script"], target, speaker=config.VOICE_LESSON)
            except sarvam.SarvamError as exc:
                raise HTTPException(502, f"text-to-speech failed: {exc}")
        section["audio"] = _media_url(target.name)

    store.save_lesson(lesson_id, lesson, subject=subject, source_chars=len(source_text), source_kind=kind)
    return {"id": lesson_id, "title": lesson["title"], "redirect": f"/lessons/{lesson_id}"}


def _latest_attempts(lesson_id: str) -> dict:
    """Newest attempt per question, so a returning student sees their last answers."""
    latest: dict = {}
    for a in store.attempts_for(lesson_id):
        latest[a["question_index"]] = a
    return latest


@app.get("/lessons/{lesson_id}")
def lesson_page(request: Request, lesson_id: str):
    lesson = store.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    return templates.TemplateResponse(
        request,
        "lesson.html",
        {
            "lesson": lesson,
            "progress": store.progress(lesson_id, len(lesson["questions"])),
            "latest": _latest_attempts(lesson_id),
            "mock": config.MOCK,
            "lang": config.LESSON_LANG,
        },
    )


@app.get("/api/lessons/{lesson_id}")
def lesson_json(lesson_id: str):
    lesson = store.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    return JSONResponse(lesson)


@app.get("/api/lessons/{lesson_id}/question-audio/{index}")
def question_audio(lesson_id: str, index: int):
    lesson = store.get_lesson(lesson_id)
    if not lesson or index >= len(lesson["questions"]):
        raise HTTPException(404, "question not found")
    target = _audio(f"{lesson_id}_q{index}.wav")
    if not target.exists():
        prompt = lesson["questions"][index]["prompt"]
        if config.MOCK:
            mockdata.audio_placeholder(target)
        else:
            try:
                sarvam.tts(prompt, target, speaker=config.VOICE_LESSON, pace=0.9)
            except sarvam.SarvamError as exc:
                raise HTTPException(502, f"text-to-speech failed: {exc}")
    return FileResponse(target, media_type="audio/wav")


@app.post("/api/lessons/{lesson_id}/attempts")
async def submit_attempt(lesson_id: str, index: int = Form(...), audio: UploadFile = File(...)):
    lesson = store.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    if index < 0 or index >= len(lesson["questions"]):
        raise HTTPException(400, "question index out of range")
    question = lesson["questions"][index]

    raw = await audio.read()
    if len(raw) < 1200:
        raise HTTPException(400, "recording too short, hold the button and speak")
    clip = _audio(f"{lesson_id}_a{index}_{uuid.uuid4().hex[:6]}.webm")
    clip.write_bytes(raw)

    if config.MOCK:
        transcript, grade = mockdata.TRANSCRIPT, dict(mockdata.GRADE)
    else:
        try:
            transcript = sarvam.transcribe(clip, language_code=config.LESSON_LANG)["transcript"]
        except sarvam.SarvamError as exc:
            raise HTTPException(502, f"speech-to-text failed: {exc}")
        try:
            grade = pipeline.grade_answer(question, transcript)
        except sarvam.SarvamError as exc:
            raise HTTPException(502, f"grading failed: {exc}")

    fb_audio = _audio(f"{lesson_id}_fb{index}.wav")
    if config.MOCK:
        mockdata.audio_placeholder(fb_audio)
    else:
        try:
            sarvam.tts(grade["feedback"], fb_audio, speaker=config.VOICE_FEEDBACK, pace=0.95)
        except sarvam.SarvamError:
            fb_audio = None  # feedback text still shows without audio

    attempt = store.add_attempt(lesson_id, index, transcript, grade)
    return {
        "attempt": attempt,
        "feedback_audio": _media_url(fb_audio.name) if fb_audio else None,
        "progress": store.progress(lesson_id, len(lesson["questions"])),
    }


@app.get("/api/lessons/{lesson_id}/progress")
def lesson_progress(lesson_id: str):
    lesson = store.get_lesson(lesson_id)
    if not lesson:
        raise HTTPException(404, "lesson not found")
    return store.progress(lesson_id, len(lesson["questions"]))


@app.get("/media/{name}")
def media(name: str):
    if "/" in name or ".." in name:
        raise HTTPException(400, "bad name")
    path = _audio(name)
    if not path.exists():
        raise HTTPException(404, "no such audio")
    return FileResponse(path, media_type="audio/wav")
