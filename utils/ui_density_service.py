"""
Table Density Preference Service (#2446)
========================================
Validates, normalizes, and persists per-student table row density preferences
(`comfortable` default vs `compact`) across tracker, history, and question bank
views.

Default behaviour is unchanged (`comfortable`) when unset.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Mapping, MutableMapping
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

VALID_TABLE_DENSITIES: Tuple[str, ...] = ("comfortable", "compact")
DEFAULT_TABLE_DENSITY = "comfortable"
SESSION_TABLE_DENSITY_KEY = "table_density"
PREFERENCES_TABLE = "student_ui_preferences"


def validate_table_density(value: Any) -> Tuple[bool, str]:
    """Validate incoming table density value against the supported choices."""
    if not isinstance(value, str):
        return False, DEFAULT_TABLE_DENSITY
    cleaned = value.strip().lower()
    if cleaned in VALID_TABLE_DENSITIES:
        return True, cleaned
    return False, DEFAULT_TABLE_DENSITY


def normalize_table_density(value: Any) -> str:
    """Return a safe table density value (`comfortable` or `compact`)."""
    is_valid, cleaned = validate_table_density(value)
    return cleaned if is_valid else DEFAULT_TABLE_DENSITY


def _get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection(db_path)


def _enable_sqlite_foreign_keys(conn: Any) -> None:
    try:
        conn.execute("PRAGMA foreign_keys = ON")
    except Exception:
        pass


def ensure_table_density_table(conn: Any) -> None:
    """Ensure the `student_ui_preferences` table exists."""
    _enable_sqlite_foreign_keys(conn)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_ui_preferences (
            student_id TEXT PRIMARY KEY,
            table_density TEXT NOT NULL DEFAULT 'comfortable'
                CHECK (table_density IN ('comfortable', 'compact')),
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _clean_student_id(student_id: Optional[str]) -> str:
    return str(student_id or "").strip()


def get_table_density_preference(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[Any] = None,
    db_path: Optional[str] = None,
) -> str:
    """
    Return the saved table density preference for the student/session.

    Checks SQLite first when `student_id` is present, then falls back to
    `session_store`, and finally `comfortable` (default behaviour unchanged).
    """
    clean_id = _clean_student_id(student_id)
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection(db_path=db_path)
        try:
            ensure_table_density_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                "SELECT table_density FROM student_ui_preferences WHERE student_id = ?",
                (clean_id,),
            )
            row = cursor.fetchone()
            if row is not None:
                raw_val = row["table_density"] if isinstance(row, sqlite3.Row) else row[0]
                return normalize_table_density(raw_val)
        except Exception as exc:
            logger.debug("Could not read table density preference for %s: %s", clean_id, exc)
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, Mapping) and SESSION_TABLE_DENSITY_KEY in session_store:
        return normalize_table_density(session_store.get(SESSION_TABLE_DENSITY_KEY))

    return DEFAULT_TABLE_DENSITY


def set_table_density_preference(
    density: Any,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[Any] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validate and persist the table density preference for a student and session.
    Raises ValueError when `density` is outside `('comfortable', 'compact')`.
    """
    is_valid, normalized = validate_table_density(density)
    if not is_valid:
        raise ValueError("table_density must be 'comfortable' or 'compact'.")

    if isinstance(session_store, MutableMapping):
        session_store[SESSION_TABLE_DENSITY_KEY] = normalized

    clean_id = _clean_student_id(student_id)
    persisted_to_db = False
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection(db_path=db_path)
        try:
            ensure_table_density_table(db_conn)
            cursor = db_conn.cursor()
            now_iso = datetime.now(timezone.utc).isoformat()
            cursor.execute(
                """
                INSERT INTO student_ui_preferences (student_id, table_density, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    table_density = excluded.table_density,
                    updated_at = excluded.updated_at
                """,
                (clean_id, normalized, now_iso),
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
        "table_density": normalized,
        "persisted_to_db": persisted_to_db,
    }
