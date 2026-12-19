"""
Pronunciation & Self-Intro Practice Service (#1952)
===================================================
Manages curated commonly mispronounced technical terms loaded from
`data/pronunciation_terms.json` and per-student / session custom names or terms.

Audio playback and recording stay 100% inside the browser (Web Speech API
SpeechSynthesis + MediaRecorder); no audio blobs are ever uploaded or stored
server-side.
"""

from __future__ import annotations

import copy
import json
import logging
import sqlite3
import uuid
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "pronunciation_terms.json"
CUSTOM_TERMS_TABLE = "custom_pronunciation_terms"
SESSION_CUSTOM_TERMS_KEY = "custom_pronunciation_terms"
MAX_TERM_LENGTH = 120
MAX_CUSTOM_TERMS_PER_STUDENT = 50


class PronunciationPracticeError(Exception):
    """Raised when curated terms cannot be loaded or custom term input is invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_custom_terms_table(conn: sqlite3.Connection) -> None:
    """Create the custom_pronunciation_terms table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS custom_pronunciation_terms (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            term TEXT NOT NULL,
            phonetic TEXT DEFAULT '',
            spoken_text TEXT DEFAULT '',
            category TEXT DEFAULT 'My Name & Terms',
            common_mistake TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def load_curated_pronunciation_terms(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load curated mispronounced technical terms and sample self-intro prompts."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.exists():
        raise PronunciationPracticeError(
            f"Pronunciation terms file not found: {target}", status_code=500
        )

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PronunciationPracticeError(
            f"Invalid pronunciation terms JSON: {exc}", status_code=500
        ) from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("terms"), list) or not raw["terms"]:
        raise PronunciationPracticeError(
            "Pronunciation data must include a non-empty 'terms' list.", status_code=500
        )

    return copy.deepcopy(raw)


def _list_custom_terms(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    clean_id = str(student_id or "").strip()
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_custom_terms_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                SELECT id, term, phonetic, spoken_text, category, common_mistake
                FROM custom_pronunciation_terms
                WHERE student_id = ?
                ORDER BY created_at DESC, rowid DESC
                """,
                (clean_id,),
            )
            rows = cursor.fetchall()
            items: List[Dict[str, Any]] = []
            for r in rows:
                if isinstance(r, sqlite3.Row):
                    item = dict(r)
                else:
                    item = {
                        "id": r[0],
                        "term": r[1],
                        "phonetic": r[2],
                        "spoken_text": r[3],
                        "category": r[4],
                        "common_mistake": r[5],
                    }
                item["is_custom"] = True
                items.append(item)
            return items
        except Exception as exc:
            logger.debug(f"Could not read custom pronunciation terms for {clean_id}: {exc}")
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, Mapping):
        stored = session_store.get(SESSION_CUSTOM_TERMS_KEY)
        if isinstance(stored, list):
            return [dict(item, is_custom=True) for item in stored if isinstance(item, dict)]
    return []


def get_pronunciation_practice_state(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return curated terms, self-intro practice lines, and student custom names/terms."""
    catalog = load_curated_pronunciation_terms(data_path=data_path)
    custom_terms = _list_custom_terms(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )
    categories = sorted({str(t.get("category") or "General") for t in catalog["terms"]})
    return {
        "last_reviewed": catalog.get("last_reviewed", ""),
        "curated_terms": catalog["terms"],
        "custom_terms": custom_terms,
        "self_intro_prompts": catalog.get("self_intro_prompts", []),
        "categories": categories,
    }


def add_custom_pronunciation_term(
    term: str,
    phonetic: str = "",
    spoken_text: str = "",
    category: str = "My Name & Terms",
    common_mistake: str = "",
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Save a student's own name or custom technical term (text only, no audio)."""
    clean_term = str(term or "").strip()
    if not clean_term:
        raise PronunciationPracticeError("Please enter your name or a technical term.", status_code=400)
    if len(clean_term) > MAX_TERM_LENGTH:
        raise PronunciationPracticeError(
            f"Term must be {MAX_TERM_LENGTH} characters or fewer.", status_code=400
        )

    clean_phonetic = str(phonetic or "").strip()[:160]
    clean_spoken = str(spoken_text or clean_term).strip()[:160]
    clean_category = str(category or "My Name & Terms").strip()[:60] or "My Name & Terms"
    clean_note = str(common_mistake or "").strip()[:240]

    existing = _list_custom_terms(student_id=student_id, session_store=session_store, conn=conn)
    if len(existing) >= MAX_CUSTOM_TERMS_PER_STUDENT:
        raise PronunciationPracticeError(
            f"You can save up to {MAX_CUSTOM_TERMS_PER_STUDENT} custom terms.", status_code=400
        )

    entry = {
        "id": f"custom-{uuid.uuid4().hex[:10]}",
        "term": clean_term,
        "phonetic": clean_phonetic,
        "spoken_text": clean_spoken,
        "category": clean_category,
        "common_mistake": clean_note,
        "is_custom": True,
    }

    clean_id = str(student_id or "").strip()
    persisted_to_db = False
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_custom_terms_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                INSERT INTO custom_pronunciation_terms
                (id, student_id, term, phonetic, spoken_text, category, common_mistake)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["id"],
                    clean_id,
                    entry["term"],
                    entry["phonetic"],
                    entry["spoken_text"],
                    entry["category"],
                    entry["common_mistake"],
                ),
            )
            db_conn.commit()
            persisted_to_db = True
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, MutableMapping):
        current = session_store.get(SESSION_CUSTOM_TERMS_KEY)
        next_list = [dict(x) for x in current if isinstance(x, dict)] if isinstance(current, list) else []
        next_list.insert(0, dict(entry))
        session_store[SESSION_CUSTOM_TERMS_KEY] = next_list[:MAX_CUSTOM_TERMS_PER_STUDENT]

    return {
        "term": entry,
        "persisted_to_db": persisted_to_db,
    }


def delete_custom_pronunciation_term(
    term_id: str,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Remove a custom pronunciation term for the owning student/session."""
    clean_term_id = str(term_id or "").strip()
    if not clean_term_id:
        return False

    deleted = False
    clean_id = str(student_id or "").strip()
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_custom_terms_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                "DELETE FROM custom_pronunciation_terms WHERE id = ? AND student_id = ?",
                (clean_term_id, clean_id),
            )
            db_conn.commit()
            deleted = cursor.rowcount > 0
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, MutableMapping):
        current = session_store.get(SESSION_CUSTOM_TERMS_KEY)
        if isinstance(current, list):
            filtered = [x for x in current if isinstance(x, dict) and x.get("id") != clean_term_id]
            if len(filtered) != len(current):
                deleted = True
            session_store[SESSION_CUSTOM_TERMS_KEY] = filtered

    return deleted
