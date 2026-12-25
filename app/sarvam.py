"""Thin client for the Sarvam APIs Keli uses.

Docs (fetched 2026-12-23):
  POST /speech-to-text            saaras:v4, multipart, <=30s audio
  POST /text-to-speech            bulbul:v4-flash, JSON in, base64 wav out, <=2500 chars
  POST /v2/chat/completions       sarvam-105b, OpenAI-compatible
  POST /doc-ai/v1/job/digitise    async job; poll /doc-ai/v1/job/{id}/status; read /results
Auth: `api-subscription-key` header. 403 = bad/missing key on speech/text/chat,
401 on /doc-ai, 402 = no credits (retrying will not help).
"""
from __future__ import annotations

import base64
import io
import time
import wave
from pathlib import Path

import httpx

from . import config


class SarvamError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def _headers() -> dict:
    if not config.SARVAM_API_KEY:
        raise SarvamError(
            "SARVAM_API_KEY is not set. Put your Indus API key in .env "
            "(see README) or run with KELI_MOCK=1 for the offline demo."
        )
    return {"api-subscription-key": config.SARVAM_API_KEY}


def _post(path: str, *, json=None, data=None, files=None, timeout=180):
    url = f"{config.SARVAM_BASE_URL}{path}"
    last = None
    for attempt in range(4):
        try:
            r = httpx.post(url, headers=_headers(), json=json, data=data, files=files, timeout=timeout)
        except httpx.HTTPError as exc:  # network
            last = SarvamError(f"network error calling {path}: {exc}")
            time.sleep(1.5 * (attempt + 1))
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            last = SarvamError(f"{path} returned {r.status_code}", r.status_code, r.text[:400])
            time.sleep(1.5 * (attempt + 1))
            continue
        if r.status_code >= 400:
            hint = {
                401: "key rejected by the Document AI service",
                402: "no credits left on the account",
                403: "key rejected (check SARVAM_API_KEY)",
            }.get(r.status_code, "request failed")
            raise SarvamError(f"{path} returned {r.status_code}: {hint}", r.status_code, r.text[:400])
        return r
    raise last or SarvamError(f"{path} failed")


def _get(path: str, *, timeout=60):
    url = f"{config.SARVAM_BASE_URL}{path}"
    r = httpx.get(url, headers=_headers(), timeout=timeout)
    if r.status_code >= 400:
        raise SarvamError(f"{path} returned {r.status_code}", r.status_code, r.text[:400])
    return r


# ---------------------------------------------------------------- chat

def chat(messages: list[dict], *, response_schema: dict | None = None,
         temperature: float = 0.3, max_tokens: int = 3000) -> str:
    body = {
        "model": config.CHAT_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if response_schema:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "keli", "strict": True, "schema": response_schema},
        }
    r = _post("/v2/chat/completions", json=body)
    data = r.json()
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError) as exc:
        raise SarvamError(f"unexpected chat response shape: {str(data)[:300]}") from exc


# ---------------------------------------------------------------- tts

def _tts_once(text: str, *, language_code: str, speaker: str, pace: float) -> bytes:
    body = {
        "text": text,
        "language_code": language_code,
        "speaker": speaker,
        "model": config.TTS_MODEL,
        "pace": pace,
        "speech_sample_rate": 22050,
        "output_audio_codec": "wav",
        "enable_preprocessing": True,
    }
    try:
        r = _post("/text-to-speech", json=body)
    except SarvamError as exc:
        # A model the account cannot use right now (a limited-access voice model, an
        # expired preview, a renamed speaker) must not break the app: fall back to the
        # public model once, so a clone of this repo always speaks.
        if exc.status == 400 and config.TTS_MODEL != config.TTS_FALLBACK_MODEL:
            body["model"] = config.TTS_FALLBACK_MODEL
            r = _post("/text-to-speech", json=body)
        else:
            raise
    data = r.json()
    audios = data.get("audios") or []
    if not audios:
        raise SarvamError("text-to-speech returned no audio")
    return base64.b64decode("".join(audios))


def _split_for_tts(text: str, limit: int = 1200) -> list[str]:
    """bulbul accepts 2500 chars per call; keep sentences whole and stay well under."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return [text] if text else []
    parts, cur = [], ""
    for sentence in text.replace("?", "?|").replace("!", "!|").replace(".", ".|").split("|"):
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(cur) + len(sentence) + 1 <= limit:
            cur = f"{cur} {sentence}".strip()
        else:
            if cur:
                parts.append(cur)
            cur = sentence if len(sentence) <= limit else sentence[:limit]
    if cur:
        parts.append(cur)
    return parts


def _wav_pcm(data: bytes) -> tuple[bytes, int]:
    with wave.open(io.BytesIO(data), "rb") as w:
        return w.readframes(w.getnframes()), w.getframerate()


def tts(text: str, out_path: Path, *, language_code: str | None = None,
        speaker: str | None = None, pace: float = 0.95) -> Path:
    """Synthesise `text` and write one wav to out_path, joining chunks if needed."""
    language_code = language_code or config.LESSON_LANG
    speaker = speaker or config.VOICE_LESSON
    chunks = _split_for_tts(text)
    if not chunks:
        raise SarvamError("nothing to speak")
    if len(chunks) == 1:
        out_path.write_bytes(_tts_once(chunks[0], language_code=language_code, speaker=speaker, pace=pace))
        return out_path
    frames, rate = b"", None
    for chunk in chunks:
        pcm, chunk_rate = _wav_pcm(_tts_once(chunk, language_code=language_code, speaker=speaker, pace=pace))
        if rate is None:
            rate = chunk_rate
        frames += pcm
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate or 22050)
        w.writeframes(frames)
    out_path.write_bytes(buf.getvalue())
    return out_path


# ---------------------------------------------------------------- stt

def transcribe(audio_path: Path, *, language_code: str = "kn-IN", mode: str = "transcribe") -> dict:
    mime = "audio/webm" if audio_path.suffix.lower() in {".webm", ".weba"} else "audio/wav"
    with audio_path.open("rb") as fh:
        files = {"file": (audio_path.name, fh, mime)}
        data = {"model": config.STT_MODEL, "language_code": language_code, "mode": mode}
        r = _post("/speech-to-text", data=data, files=files, timeout=120)
    payload = r.json()
    return {"transcript": payload.get("transcript", ""), "language_code": payload.get("language_code")}


# ---------------------------------------------------------------- document ai

def digitise(pdf_path: Path, *, language: str = "en-IN", poll_seconds: float = 2.0,
             timeout_seconds: float = 180.0) -> str:
    """Run a Document AI digitise job and return the text of every page in reading order."""
    with pdf_path.open("rb") as fh:
        files = {"file": (pdf_path.name, fh, "application/pdf")}
        r = _post("/doc-ai/v1/job/digitise", data={"language": language}, files=files, timeout=120)
    job_id = r.json().get("job_id")
    if not job_id:
        raise SarvamError(f"digitise did not return a job_id: {r.text[:300]}")

    deadline = time.time() + timeout_seconds
    status = "pending"
    while time.time() < deadline:
        s = _get(f"/doc-ai/v1/job/{job_id}/status").json()
        status = s.get("status", "")
        if status in {"completed", "partially_completed"}:
            break
        if status in {"failed", "rejected"}:
            raise SarvamError(f"digitise job {job_id} ended {status}")
        time.sleep(poll_seconds)
    else:
        raise SarvamError(f"digitise job {job_id} timed out (last status {status})")

    res = _get(f"/doc-ai/v1/job/{job_id}/results").json()
    lines: list[str] = []
    for doc in res.get("documents", []):
        for page in doc.get("pages", []):
            for block in page.get("blocks", []):
                text = (block.get("text") or "").strip()
                if text:
                    lines.append(text)
    return "\n".join(lines)
