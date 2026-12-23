import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app import config, main, store

    monkeypatch.setattr(config, "MOCK", True)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "keli.db")
    (tmp_path / "audio").mkdir(parents=True, exist_ok=True)
    importlib.reload(store)
    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c


def test_create_lesson_and_open_page(client):
    r = client.post("/api/lessons", data={"text": "overfitting", "subject": "ML"})
    assert r.status_code == 200
    body = r.json()
    assert body["redirect"].startswith("/lessons/")
    page = client.get(body["redirect"])
    assert page.status_code == 200
    assert "ಓವರ್‌ಫಿಟ್ಟಿಂಗ್" in page.text


def test_attempt_is_graded_and_scored(client):
    lid = client.post("/api/lessons", data={"text": "overfitting"}).json()["id"]
    r = client.post(
        f"/api/lessons/{lid}/attempts",
        data={"index": 0},
        files={"audio": ("answer.webm", b"x" * 4000, "audio/webm")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["attempt"]["verdict"] == "correct"
    assert body["progress"]["score"] == 2
    assert body["progress"]["answered"] == 1


def test_short_recording_is_rejected(client):
    lid = client.post("/api/lessons", data={"text": "overfitting"}).json()["id"]
    r = client.post(
        f"/api/lessons/{lid}/attempts",
        data={"index": 0},
        files={"audio": ("answer.webm", b"tiny", "audio/webm")},
    )
    assert r.status_code == 400


def test_empty_lesson_request_is_rejected(client):
    r = client.post("/api/lessons", data={"text": "   "})
    assert r.status_code == 400


def test_healthz(client):
    assert client.get("/healthz").json()["mock"] is True
