"""Contract tests: the client must speak the documented Sarvam shapes.

A local stub server stands in for api.sarvam.ai so request paths, headers and bodies
are checked without a key and without spending credits.
"""
import base64
import io
import json
import threading
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import config, sarvam

SEEN = []


def _wav_bytes() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"\x00\x00" * 22050)
    return buf.getvalue()


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        SEEN.append(("GET", self.path, dict(self.headers), b""))
        if self.path.endswith("/status"):
            self._json(200, {"job_id": "job1", "status": "completed"})
        elif self.path.endswith("/results"):
            self._json(200, {
                "type": "digitise",
                "status": "completed",
                "documents": [{"pages": [{"blocks": [{"text": "ಪುಟ ಒಂದು"}, {"text": "page two"}]}]}],
            })
        else:
            self._json(404, {"detail": "nope"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        SEEN.append(("POST", self.path, dict(self.headers), raw))
        if self.path == "/v2/chat/completions":
            self._json(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})
        elif self.path == "/text-to-speech":
            self._json(200, {"request_id": "r1", "audios": [base64.b64encode(_wav_bytes()).decode()]})
        elif self.path == "/speech-to-text":
            self._json(200, {"request_id": "r2", "transcript": "ನಮಸ್ಕಾರ", "language_code": "kn-IN"})
        elif self.path == "/doc-ai/v1/job/digitise":
            self._json(201, {"job_id": "job1", "status": "pending", "run_id": "run1"})
        else:
            self._json(404, {"detail": "nope"})


@pytest.fixture(scope="module")
def stub():
    server = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(autouse=True)
def point_at_stub(monkeypatch, stub):
    monkeypatch.setattr(config, "SARVAM_BASE_URL", stub)
    monkeypatch.setattr(config, "SARVAM_API_KEY", "test-key")
    SEEN.clear()


def last(path):
    for method, p, headers, body in reversed(SEEN):
        if p == path:
            return method, headers, body
    raise AssertionError(f"{path} was never called: {[s[1] for s in SEEN]}")


def test_chat_sends_key_header_and_json_schema():
    out = sarvam.chat([{"role": "user", "content": "hi"}], response_schema={"type": "object"})
    assert out == '{"ok": true}'
    _, headers, body = last("/v2/chat/completions")
    assert headers.get("api-subscription-key") == "test-key"
    payload = json.loads(body)
    assert payload["model"] == "sarvam-105b"
    assert payload["response_format"]["type"] == "json_schema"
    assert payload["messages"][0]["content"] == "hi"


def test_tts_returns_wav_and_sends_documented_fields(tmp_path):
    out = tmp_path / "a.wav"
    sarvam.tts("ನಮಸ್ಕಾರ", out, speaker="chaitra_kn_conversation")
    assert out.read_bytes()[:4] == b"RIFF"
    _, headers, body = last("/text-to-speech")
    payload = json.loads(body)
    assert payload["model"] == "bulbul:v4-flash"
    assert payload["language_code"] == "kn-IN"
    assert payload["speaker"] == "chaitra_kn_conversation"
    assert payload["output_audio_codec"] == "wav"


def test_tts_splits_long_text_into_several_calls(tmp_path):
    out = tmp_path / "long.wav"
    sarvam.tts("ಇದು ಒಂದು ವಾಕ್ಯ. " * 300, out)
    calls = [s for s in SEEN if s[1] == "/text-to-speech"]
    assert len(calls) > 1
    assert out.read_bytes()[:4] == b"RIFF"


def test_transcribe_posts_multipart_with_model_and_language(tmp_path):
    clip = tmp_path / "answer.webm"
    clip.write_bytes(b"fake-webm-bytes")
    out = sarvam.transcribe(clip)
    assert out["transcript"] == "ನಮಸ್ಕಾರ"
    _, headers, body = last("/speech-to-text")
    assert headers.get("api-subscription-key") == "test-key"
    assert b'name="model"' in body and b"saaras:v4" in body
    assert b'name="language_code"' in body and b"kn-IN" in body
    assert b'filename="answer.webm"' in body


def test_digitise_polls_status_then_reads_blocks(tmp_path):
    pdf = tmp_path / "chapter.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    text = sarvam.digitise(pdf, poll_seconds=0)
    assert text == "ಪುಟ ಒಂದು\npage two"
    assert [s[1] for s in SEEN][0] == "/doc-ai/v1/job/digitise"
    assert any(p == "/doc-ai/v1/job/job1/status" for _, p, _, _ in SEEN)


def test_missing_key_raises_clear_error(monkeypatch):
    monkeypatch.setattr(config, "SARVAM_API_KEY", "")
    with pytest.raises(sarvam.SarvamError) as err:
        sarvam.chat([{"role": "user", "content": "hi"}])
    assert "SARVAM_API_KEY" in str(err.value)
