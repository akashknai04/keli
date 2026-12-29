"""Tiny SQLite store: lessons, sections, questions, attempts."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
  id TEXT PRIMARY KEY,
  created_at REAL NOT NULL,
  title TEXT NOT NULL,
  summary TEXT,
  subject TEXT,
  source_chars INTEGER,
  source_kind TEXT,
  lang TEXT,
  payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lesson_id TEXT NOT NULL,
  question_index INTEGER NOT NULL,
  created_at REAL NOT NULL,
  transcript TEXT,
  verdict TEXT,
  feedback TEXT,
  model_answer TEXT
);
CREATE INDEX IF NOT EXISTS attempts_lesson ON attempts(lesson_id, question_index);
"""


@contextmanager
def db():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    with db() as conn:
        conn.executescript(SCHEMA)


def count_lessons_since(ts: float) -> int:
    """How many lessons were created since `ts`, for the daily cap."""
    with db() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM lessons WHERE created_at >= ?", (ts,)).fetchone()
    return int(row["n"])


def save_lesson(lesson_id: str, lesson: dict, *, subject: str, source_chars: int,
                source_kind: str) -> None:
    with db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO lessons (id, created_at, title, summary, subject,"
            " source_chars, source_kind, lang, payload) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                lesson_id,
                time.time(),
                lesson.get("title", "Untitled lesson"),
                lesson.get("summary", ""),
                subject,
                source_chars,
                source_kind,
                config.LESSON_LANG,
                json.dumps(lesson, ensure_ascii=False),
            ),
        )


def get_lesson(lesson_id: str) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not row:
        return None
    lesson = json.loads(row["payload"])
    lesson["id"] = row["id"]
    lesson["created_at"] = row["created_at"]
    lesson["subject"] = row["subject"]
    lesson["attempts"] = attempts_for(lesson_id)
    return lesson


def list_lessons(limit: int = 20) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT id, title, summary, subject, created_at FROM lessons ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_attempt(lesson_id: str, question_index: int, transcript: str, grade: dict) -> dict:
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO attempts (lesson_id, question_index, created_at, transcript, verdict,"
            " feedback, model_answer) VALUES (?,?,?,?,?,?,?)",
            (
                lesson_id,
                question_index,
                time.time(),
                transcript,
                grade.get("verdict"),
                grade.get("feedback"),
                grade.get("model_answer"),
            ),
        )
        attempt_id = cur.lastrowid
    return {"id": attempt_id, **grade, "transcript": transcript}


def attempts_for(lesson_id: str) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT question_index, transcript, verdict, feedback, model_answer, created_at"
            " FROM attempts WHERE lesson_id = ? ORDER BY created_at",
            (lesson_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def progress(lesson_id: str, question_count: int) -> dict:
    """Best verdict per question, so a retry can improve the score."""
    best: dict[int, str] = {}
    rank = {"incorrect": 0, "partial": 1, "correct": 2}
    for a in attempts_for(lesson_id):
        q = a["question_index"]
        v = a["verdict"] or "incorrect"
        if q not in best or rank.get(v, 0) > rank.get(best[q], 0):
            best[q] = v
    score = sum(rank.get(v, 0) for v in best.values())
    return {
        "answered": len(best),
        "questions": question_count,
        "score": score,
        "max_score": question_count * 2,
        "by_question": {str(k): v for k, v in sorted(best.items())},
    }
