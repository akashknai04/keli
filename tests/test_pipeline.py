import json
import pytest

from app import config, pipeline, sarvam


def test_prepare_source_collapses_and_caps():
    raw = "  line one \t\t here \n\n\n\n line two " + "x" * 50
    out = pipeline.prepare_source(raw, limit=40)
    assert len(out) <= 40
    assert "  " not in out
    assert "\n\n\n" not in out


def test_extract_json_plain_fenced_and_noisy():
    assert pipeline._extract_json('{"a": 1}') == {"a": 1}
    assert pipeline._extract_json('```json\n{"a": 2}\n```') == {"a": 2}
    assert pipeline._extract_json('Sure! Here it is: {"a": 3} hope that helps') == {"a": 3}
    with pytest.raises(sarvam.SarvamError):
        pipeline._extract_json("no json at all")


def test_build_lesson_uses_schema_and_returns_payload(monkeypatch):
    captured = {}

    def fake_chat(messages, response_schema=None, temperature=0.3, max_tokens=3000):
        captured["messages"] = messages
        captured["schema"] = response_schema
        return json.dumps({
            "title": "ಶೀರ್ಷಿಕೆ",
            "summary": "ಸಾರಾಂಶ",
            "sections": [{"heading": "ಒಂದು", "script": "ಮೊದಲ ಭಾಗ"}, {"heading": "ಎರಡು", "script": "ಎರಡನೇ ಭಾಗ"}],
            "questions": [{"prompt": "ಪ್ರಶ್ನೆ?", "answer": "ಉತ್ತರ", "hint": "ಸುಳಿವು"}] * 3,
        }, ensure_ascii=False)

    monkeypatch.setattr(sarvam, "chat", fake_chat)
    lesson = pipeline.build_lesson("some source text", subject="ML")
    assert lesson["title"] == "ಶೀರ್ಷಿಕೆ"
    assert captured["schema"] is pipeline.LESSON_SCHEMA
    assert captured["schema"]["properties"]["questions"]["maxItems"] == 6
    assert "some source text" in captured["messages"][-1]["content"]
    assert "Subject: ML" in captured["messages"][-1]["content"]


def test_build_lesson_rejects_empty_lesson(monkeypatch):
    monkeypatch.setattr(sarvam, "chat", lambda *a, **k: '{"title":"t","summary":"s","sections":[],"questions":[]}')
    with pytest.raises(sarvam.SarvamError):
        pipeline.build_lesson("text")


def test_grade_answer_empty_transcript_is_incorrect_without_calling_model(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model must not be called for an empty answer")

    monkeypatch.setattr(sarvam, "chat", boom)
    out = pipeline.grade_answer({"prompt": "q", "answer": "a"}, "   ")
    assert out["verdict"] == "incorrect"
    assert out["model_answer"] == "a"


def test_grade_answer_parses_model_json(monkeypatch):
    monkeypatch.setattr(
        sarvam, "chat",
        lambda *a, **k: '{"verdict":"partial","feedback":"ಸರಿ ಅರ್ಧ","model_answer":"ಪೂರ್ಣ ಉತ್ತರ"}',
    )
    out = pipeline.grade_answer({"prompt": "q", "answer": "a"}, "some spoken answer")
    assert out["verdict"] == "partial"
    assert out["feedback"] == "ಸರಿ ಅರ್ಧ"


def test_split_for_tts_keeps_chunks_under_limit():
    text = " ".join(["ಇದು ಒಂದು ವಾಕ್ಯ."] * 200)
    chunks = sarvam._split_for_tts(text, limit=300)
    assert all(len(c) <= 300 for c in chunks)
    assert len(chunks) > 1
