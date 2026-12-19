"""
Simple English Feedback Preference Service & Prompt Directives (#1955)
======================================================================
Manages the per-student "Simple English" feedback toggle and builds prompt
instructions asking AI models to explain resume, interview, and roadmap
feedback using short sentences and everyday words while keeping technical
terms with a brief plain-English explanation.

Default behaviour is unchanged when the setting is disabled (default: False).
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Mapping, MutableMapping
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

SESSION_SIMPLE_ENGLISH_KEY = "simple_english_feedback"
PREFERENCES_TABLE = "feedback_language_preferences"

SIMPLE_ENGLISH_DIRECTIVE = (
    "SIMPLE ENGLISH FEEDBACK REQUIREMENT:\n"
    "- Write all natural-language feedback, summaries, tips, suggestions, and "
    "roadmap task descriptions using short sentences (aim for 15 words or fewer "
    "per sentence) and common, everyday words.\n"
    "- Write clearly for students who are still learning English.\n"
    "- Keep technical terms, skill names, frameworks, and tools exact (for "
    "example: ATS, API, REST, SQL, Docker, Git, Big-O, STAR, CI/CD, React).\n"
    "- Whenever you use a technical term, add a short plain-English explanation "
    "in parentheses or in the next short sentence (for example: \"ATS (software "
    "that scans resumes)\" or \"REST API (a way for apps to share data)\").\n"
    "- Keep all JSON keys, score numbers, and output schema structure unchanged."
)


def coerce_simple_english(value: Any) -> bool:
    """Coerce flexible boolean inputs (bool, int, form checkbox strings) safely."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on", "enabled"}
    return False


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_simple_english_table(conn: sqlite3.Connection) -> None:
    """Create the feedback_language_preferences table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS feedback_language_preferences (
            student_id TEXT PRIMARY KEY,
            simple_english INTEGER NOT NULL DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def _clean_student_id(student_id: Optional[str]) -> str:
    return str(student_id or "").strip()


def get_simple_english_preference(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """
    Return the saved Simple English preference for the student/session.

    Checks SQLite first when ``student_id`` is provided, then falls back to
    ``session_store``. Defaults to ``False`` so default behaviour is unchanged.
    """
    clean_id = _clean_student_id(student_id)
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_simple_english_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                "SELECT simple_english FROM feedback_language_preferences WHERE student_id = ?",
                (clean_id,),
            )
            row = cursor.fetchone()
            if row is not None:
                raw_val = row["simple_english"] if isinstance(row, sqlite3.Row) else row[0]
                return bool(int(raw_val or 0))
        except Exception as exc:
            logger.debug(f"Could not read Simple English preference for {clean_id}: {exc}")
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, Mapping) and SESSION_SIMPLE_ENGLISH_KEY in session_store:
        return coerce_simple_english(session_store.get(SESSION_SIMPLE_ENGLISH_KEY))

    return False


def set_simple_english_preference(
    enabled: Any,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """
    Persist the Simple English feedback toggle in ``session_store`` and SQLite.
    """
    enabled_bool = coerce_simple_english(enabled)

    if isinstance(session_store, MutableMapping):
        session_store[SESSION_SIMPLE_ENGLISH_KEY] = enabled_bool

    clean_id = _clean_student_id(student_id)
    persisted_to_db = False
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_simple_english_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                INSERT INTO feedback_language_preferences (student_id, simple_english, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id) DO UPDATE SET
                    simple_english = excluded.simple_english,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (clean_id, 1 if enabled_bool else 0),
            )
            db_conn.commit()
            persisted_to_db = True
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    return {
        "simple_english": enabled_bool,
        "student_id": clean_id or None,
        "persisted_to_db": persisted_to_db,
    }


def resolve_simple_english_setting(
    explicit: Any = None,
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Resolve Simple English flag from explicit override, DB, or session store."""
    if explicit is not None and str(explicit).strip() != "":
        return coerce_simple_english(explicit)
    return get_simple_english_preference(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )


def resolve_request_simple_english(student_id: Optional[str] = None) -> bool:
    """
    Safely resolve the active Simple English preference inside a Flask request
    context, falling back cleanly to ``False`` outside request contexts.
    """
    try:
        from flask import has_request_context, request, session as flask_session
    except Exception:
        return get_simple_english_preference(student_id=student_id)

    if not has_request_context():
        return get_simple_english_preference(student_id=student_id)

    explicit: Any = None
    try:
        if request.form and "simple_english" in request.form:
            explicit = request.form.get("simple_english")
        elif "simple_english" in request.args:
            explicit = request.args.get("simple_english")
        elif request.is_json:
            payload = request.get_json(silent=True)
            if isinstance(payload, Mapping) and "simple_english" in payload:
                explicit = payload.get("simple_english")
    except Exception:
        explicit = None

    resolved_student_id = (
        _clean_student_id(student_id)
        or _clean_student_id(flask_session.get("user_id"))
        or _clean_student_id(flask_session.get("student_id"))
        or None
    )

    return resolve_simple_english_setting(
        explicit=explicit,
        student_id=resolved_student_id,
        session_store=flask_session,
    )


def get_simple_english_instruction(enabled: bool = False) -> str:
    """Return the AI prompt directive when enabled, or '' when disabled."""
    if not enabled:
        return ""
    return SIMPLE_ENGLISH_DIRECTIVE


def apply_simple_english_instruction(
    system_instruction: str,
    enabled: bool = False,
) -> str:
    """
    Append the Simple English directive to ``system_instruction`` when enabled.
    Returns ``system_instruction`` completely unchanged when disabled.
    """
    base = system_instruction or ""
    if not enabled:
        return base
    if "SIMPLE ENGLISH FEEDBACK REQUIREMENT:" in base:
        return base
    directive = get_simple_english_instruction(True)
    return f"{base.rstrip()}\n\n{directive}" if base.strip() else directive
