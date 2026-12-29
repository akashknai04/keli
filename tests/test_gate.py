"""The public-deployment gate and the daily lesson cap."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import config, main, store


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path / "audio")
    monkeypatch.setattr(config, "MOCK", True)
    (tmp_path / "audio").mkdir()
    store.init()
    return TestClient(main.app)


def test_no_code_means_no_gate(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "")
    assert client.get("/").status_code == 200


def test_gate_redirects_and_unlocks(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "s3cret")
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/unlock"

    assert client.get("/unlock").status_code == 200
    assert client.post("/unlock", data={"code": "nope"}).status_code == 401
    assert client.get("/api/lessons/abc").status_code == 401

    ok = client.post("/unlock", data={"code": "s3cret"}, follow_redirects=False)
    assert ok.status_code == 303
    assert client.get("/").status_code == 200


def test_daily_cap_blocks_new_lessons(client, monkeypatch):
    monkeypatch.setattr(config, "ACCESS_CODE", "")
    monkeypatch.setattr(config, "DAILY_LESSON_CAP", 0)
    r = client.post("/api/lessons", data={"text": "Overfitting and regularisation."})
    assert r.status_code == 429
