"""Lesson generation and answer grading, on top of Sarvam 105B."""
from __future__ import annotations

import json
import re

from . import config, sarvam

LESSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "summary", "sections", "questions"],
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "sections": {
            "type": "array",
            "minItems": 2,
            "maxItems": 4,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["heading", "script"],
                "properties": {"heading": {"type": "string"}, "script": {"type": "string"}},
            },
        },
        "questions": {
            "type": "array",
            "minItems": 3,
            "maxItems": 6,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["prompt", "answer", "hint"],
                "properties": {
                    "prompt": {"type": "string"},
                    "answer": {"type": "string"},
                    "hint": {"type": "string"},
                },
            },
        },
    },
}

GRADE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["verdict", "feedback", "model_answer"],
    "properties": {
        "verdict": {"type": "string", "enum": ["correct", "partial", "incorrect"]},
        "feedback": {"type": "string"},
        "model_answer": {"type": "string"},
    },
}


def _lang_name() -> str:
    return config.LESSON_LANG_NAME.get(config.LESSON_LANG, "Kannada")


def prepare_source(text: str, limit: int | None = None) -> str:
    """Normalise whitespace and cap the source so one lesson stays one sitting."""
    limit = limit or config.MAX_SOURCE_CHARS
    cleaned = re.sub(r"[ \t]+", " ", text or "")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned[:limit]


def _extract_json(raw: str) -> dict:
    """Models occasionally wrap JSON in prose or fences; recover the object."""
    raw = (raw or "").strip()
    if raw.startswith("{"):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.S)
    if fenced:
        return json.loads(fenced.group(1))
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        return json.loads(raw[start : end + 1])
    raise sarvam.SarvamError(f"could not read JSON from the model: {raw[:200]}")


def build_lesson(source_text: str, *, subject: str = "", questions: int | None = None) -> dict:
    questions = questions or config.QUESTIONS_PER_LESSON
    lang = _lang_name()
    system = (
        f"You are a patient {lang} teacher preparing a lesson a student will LISTEN to, "
        "then answer questions about out loud. Everything you write must be in "
        f"{lang} script. Keep sentences short and spoken-word natural, because the text "
        "is read aloud by a speech model. No markdown, no bullet points, no emoji, no "
        "English words unless the source uses them as technical terms."
    )
    user = (
        f"Source material:\n\n{prepare_source(source_text)}\n\n"
        f"Write a lesson in {lang} with 2 to 4 sections. Each section's 'script' must be "
        "60 to 110 words, explain one idea from the source, and stand on its own when "
        f"heard once. Then write exactly {questions} questions a student can answer by "
        "speaking one or two sentences. Base every question strictly on the source. "
        "'answer' is the model answer in one sentence, 'hint' is a short nudge in "
        f"{lang}. 'title' is under 8 words. 'summary' is one sentence."
    )
    if subject:
        user = f"Subject: {subject}\n\n" + user
    raw = sarvam.chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_schema=LESSON_SCHEMA,
        temperature=0.4,
        max_tokens=3500,
    )
    lesson = _extract_json(raw)
    lesson.setdefault("sections", [])
    lesson.setdefault("questions", [])
    if not lesson["sections"] or not lesson["questions"]:
        raise sarvam.SarvamError("the model returned a lesson with no sections or questions")
    return lesson


def grade_answer(question: dict, transcript: str) -> dict:
    """Mark a spoken answer. Lenient on phrasing, strict on meaning."""
    lang = _lang_name()
    if not (transcript or "").strip():
        return {
            "verdict": "incorrect",
            "feedback": "ನಾನು ಏನನ್ನೂ ಕೇಳಿಸಲಿಲ್ಲ. ಇನ್ನೊಮ್ಮೆ ಹೇಳಿ." if config.LESSON_LANG == "kn-IN" else "I could not hear an answer.",
            "model_answer": question.get("answer", ""),
        }
    system = (
        f"You are marking a spoken answer in {lang}. Compare the student's answer with the "
        "expected answer on meaning, not wording. Be encouraging and brief. Reply in "
        f"{lang} script only."
    )
    user = (
        f"Question: {question.get('prompt','')}\n"
        f"Expected answer: {question.get('answer','')}\n"
        f"Student said (speech-to-text, may contain errors): {transcript}\n\n"
        "Return verdict 'correct' if the key idea is right, 'partial' if part of it is "
        "right, 'incorrect' if it misses. 'feedback' is one or two spoken sentences that "
        "say what was right or what to fix. 'model_answer' restates the answer in one "
        "sentence."
    )
    raw = sarvam.chat(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_schema=GRADE_SCHEMA,
        temperature=0.2,
        max_tokens=500,
    )
    return _extract_json(raw)
