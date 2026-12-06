"""Local persistence for the OCR chatbot MVP.

SQLite keeps the first version self-contained. This module is isolated so
PostgreSQL/pgvector can replace it without changing the UI or OCR pipeline.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
DATABASE_PATH = DATA_DIR / "document_chat.db"


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(exist_ok=True)
    UPLOADS_DIR.mkdir(exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database() -> None:
    with _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                original_name TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                mime_type TEXT,
                page_count INTEGER NOT NULL DEFAULT 0,
                document_type TEXT NOT NULL DEFAULT 'general_document',
                type_confidence REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                extracted_text TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                page_number INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
                document_type TEXT NOT NULL,
                pipeline TEXT NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                ground_truth TEXT,
                exact_match INTEGER,
                latency_ms INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(documents)")}
        if "document_type" not in columns:
            connection.execute("ALTER TABLE documents ADD COLUMN document_type TEXT NOT NULL DEFAULT 'general_document'")
        if "type_confidence" not in columns:
            connection.execute("ALTER TABLE documents ADD COLUMN type_confidence REAL NOT NULL DEFAULT 0")
        if "ocr_confidence" not in columns:  # NULL = unknown (document predates confidence tracking)
            connection.execute("ALTER TABLE documents ADD COLUMN ocr_confidence REAL")


def save_document(document_id: str, original_name: str, stored_path: Path,
                  mime_type: str | None, page_texts: list[str], document_type: str,
                  type_confidence: float, ocr_confidence: float | None = None) -> None:
    now = datetime.now(UTC).isoformat()
    with _connect() as connection:
        connection.execute(
            """INSERT INTO documents
               (id, original_name, stored_path, mime_type, page_count, document_type, type_confidence, ocr_confidence, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (document_id, original_name, str(stored_path), mime_type, len(page_texts), document_type, type_confidence, ocr_confidence, now),
        )
        for page_number, text in enumerate(page_texts, start=1):
            normalized_text = " ".join(text.split())
            connection.execute(
                "INSERT INTO pages (document_id, page_number, extracted_text) VALUES (?, ?, ?)",
                (document_id, page_number, normalized_text),
            )
            for chunk_index, chunk in enumerate(chunk_text(normalized_text)):
                connection.execute(
                    """INSERT INTO chunks (document_id, page_number, chunk_index, content)
                       VALUES (?, ?, ?, ?)""",
                    (document_id, page_number, chunk_index, chunk),
                )


def chunk_text(text: str, chunk_size: int = 850, overlap: int = 150) -> list[str]:
    """Create overlapping word-based chunks suited to retrieval."""
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    current: list[str] = []
    current_length = 0
    for word in words:
        addition = len(word) + (1 if current else 0)
        if current and current_length + addition > chunk_size:
            chunks.append(" ".join(current))
            overlap_words: list[str] = []
            overlap_length = 0
            for previous_word in reversed(current):
                if overlap_length + len(previous_word) + 1 > overlap:
                    break
                overlap_words.append(previous_word)
                overlap_length += len(previous_word) + 1
            current = list(reversed(overlap_words))
            current_length = len(" ".join(current))
        current.append(word)
        current_length += addition
    if current:
        chunks.append(" ".join(current))
    return chunks


def list_documents() -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            """SELECT id, original_name, stored_path, page_count, document_type, type_confidence, ocr_confidence, created_at
               FROM documents ORDER BY created_at DESC"""
        ).fetchall()
    return [dict(row) for row in rows]


def get_document(document_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    return dict(row) if row else None


def get_document_text(document_id: str) -> str:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT extracted_text FROM pages WHERE document_id = ? ORDER BY page_number", (document_id,)
        ).fetchall()
    return "\n".join(row["extracted_text"] for row in rows)


def update_document_classification(document_id: str, document_type: str, type_confidence: float) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE documents SET document_type = ?, type_confidence = ? WHERE id = ?",
            (document_type, type_confidence, document_id),
        )


def save_evaluation(document_id: str | None, document_type: str, pipeline: str, question: str,
                    answer: str, ground_truth: str, latency_ms: int) -> None:
    normalized_answer = " ".join(answer.lower().split())
    normalized_truth = " ".join(ground_truth.lower().split())
    exact_match = int(bool(normalized_truth) and normalized_truth in normalized_answer)
    with _connect() as connection:
        connection.execute(
            """INSERT INTO evaluations
               (document_id, document_type, pipeline, question, answer, ground_truth, exact_match, latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (document_id, document_type, pipeline, question, answer, ground_truth or None,
             exact_match if ground_truth else None, latency_ms, datetime.now(UTC).isoformat()),
        )


def list_evaluations() -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            """SELECT e.pipeline, e.document_type, e.question, e.ground_truth, e.exact_match,
                      e.latency_ms, e.created_at, d.original_name
               FROM evaluations AS e LEFT JOIN documents AS d ON d.id = e.document_id
               ORDER BY e.id DESC LIMIT 100"""
        ).fetchall()
    return [dict(row) for row in rows]


def list_untracked_uploads(extensions: set[str]) -> list[Path]:
    """Return files copied into data/uploads that have not been OCR processed."""
    with _connect() as connection:
        rows = connection.execute("SELECT stored_path FROM documents").fetchall()
    tracked_paths = {Path(row["stored_path"]).resolve() for row in rows}
    return sorted(
        path for path in UPLOADS_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in extensions and path.resolve() not in tracked_paths
    )


def delete_document(document_id: str) -> None:
    with _connect() as connection:
        row = connection.execute("SELECT stored_path FROM documents WHERE id = ?", (document_id,)).fetchone()
        connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    if row:
        path = Path(row["stored_path"])
        if path.is_file() and path.parent.resolve() == UPLOADS_DIR.resolve():
            path.unlink()


_STOPWORDS = frozenset(
    "a an and are as at be by can do does for from has have how i in is it its me of on or "
    "that the this to was what when where which who why will with about tell explain describe".split()
)


def query_terms(query: str) -> set[str]:
    """Meaningful keywords in a question (filler words removed)."""
    return set(re.findall(r"[\w'-]+", query.lower())) - _STOPWORDS


def search_chunks(query: str, limit: int = 5, document_id: str | None = None) -> list[dict[str, Any]]:
    """Rank chunks with a transparent local lexical score for the MVP."""
    terms = query_terms(query)
    with _connect() as connection:
        if document_id:
            rows = connection.execute(
                """SELECT c.content, c.page_number, d.id AS document_id, d.original_name
                   FROM chunks AS c JOIN documents AS d ON d.id = c.document_id
                   WHERE d.id = ?""", (document_id,)
            ).fetchall()
        else:
            rows = connection.execute(
                """SELECT c.content, c.page_number, d.id AS document_id, d.original_name
                   FROM chunks AS c JOIN documents AS d ON d.id = c.document_id"""
            ).fetchall()
    scored: list[dict[str, Any]] = []
    for row in rows:
        words = re.findall(r"[\w'-]+", row["content"].lower())
        overlap = sum(words.count(term) for term in terms)
        if overlap:
            scored.append({**dict(row), "score": overlap / (len(words) ** 0.5)})
    if scored:
        return sorted(scored, key=lambda item: item["score"], reverse=True)[:limit]
    # Generic questions ("what is this about?") share no keywords: fall back to the document's opening chunks.
    ordered = sorted(rows, key=lambda row: row["page_number"])
    return [{**dict(row), "score": 0.0} for row in ordered[:limit]]


def add_chat_message(role: str, content: str) -> None:
    with _connect() as connection:
        connection.execute(
            "INSERT INTO chat_messages (role, content, created_at) VALUES (?, ?, ?)",
            (role, content, datetime.now(UTC).isoformat()),
        )


def get_chat_history() -> list[dict[str, str]]:
    with _connect() as connection:
        rows = connection.execute("SELECT role, content FROM chat_messages ORDER BY id").fetchall()
    return [dict(row) for row in rows]


def clear_chat_history() -> None:
    with _connect() as connection:
        connection.execute("DELETE FROM chat_messages")
