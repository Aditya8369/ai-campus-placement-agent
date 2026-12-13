"""
Reading Comfort & Accessibility Typography Service (#1223)
==========================================================
Validates, normalizes, and persists per-user reading comfort settings:
- font_size_step (4 discrete steps: 14px, 16px, 18px, 20px)
- line_spacing (1.4, 1.6, 1.8, 2.0)
- letter_spacing (0.0em, 0.02em, 0.05em, 0.08em)
- dyslexic_font (self-hosted OpenDyslexic toggle)
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, Optional

FONT_SIZE_STEPS: Dict[int, Dict[str, Any]] = {
    1: {"step": 1, "label": "Small", "px": 14},
    2: {"step": 2, "label": "Default", "px": 16},
    3: {"step": 3, "label": "Large", "px": 18},
    4: {"step": 4, "label": "Extra Large", "px": 20},
}

LINE_SPACING_CHOICES = (1.4, 1.6, 1.8, 2.0)
LETTER_SPACING_CHOICES = (0.0, 0.02, 0.05, 0.08)

DEFAULT_FONT_FAMILY = "'Outfit', 'Inter', -apple-system, sans-serif"
DYSLEXIC_FONT_FAMILY = "'OpenDyslexic', 'Outfit', 'Inter', -apple-system, sans-serif"

DEFAULT_PREFERENCES: Dict[str, Any] = {
    "font_size_step": 2,
    "line_spacing": 1.6,
    "letter_spacing": 0.0,
    "dyslexic_font": False,
}


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_reading_comfort_table(conn: sqlite3.Connection) -> None:
    """Ensures `reading_comfort_preferences` table exists."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS reading_comfort_preferences (
            student_id TEXT PRIMARY KEY,
            font_size_step INTEGER NOT NULL DEFAULT 2,
            line_spacing REAL NOT NULL DEFAULT 1.6,
            letter_spacing REAL NOT NULL DEFAULT 0.0,
            dyslexic_font INTEGER NOT NULL DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def _nearest_float(value: Any, allowed: tuple[float, ...], default: float) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return min(allowed, key=lambda opt: abs(opt - num))


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return False


def normalize_reading_preferences(raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate and clamp incoming reading comfort settings to safe discrete bounds."""
    data = raw if isinstance(raw, dict) else {}

    try:
        step = int(data.get("font_size_step", DEFAULT_PREFERENCES["font_size_step"]))
    except (TypeError, ValueError):
        step = DEFAULT_PREFERENCES["font_size_step"]
    step = max(1, min(4, step))

    line_spacing = _nearest_float(
        data.get("line_spacing", DEFAULT_PREFERENCES["line_spacing"]),
        LINE_SPACING_CHOICES,
        DEFAULT_PREFERENCES["line_spacing"],
    )
    letter_spacing = _nearest_float(
        data.get("letter_spacing", DEFAULT_PREFERENCES["letter_spacing"]),
        LETTER_SPACING_CHOICES,
        DEFAULT_PREFERENCES["letter_spacing"],
    )
    dyslexic_font = _coerce_bool(data.get("dyslexic_font", False))

    step_meta = FONT_SIZE_STEPS[step]
    return {
        "font_size_step": step,
        "font_size_px": step_meta["px"],
        "font_size_label": step_meta["label"],
        "line_spacing": line_spacing,
        "letter_spacing": letter_spacing,
        "dyslexic_font": dyslexic_font,
        "css_vars": {
            "--reading-root-font-size": f"{step_meta['px']}px",
            "--reading-line-height": str(line_spacing),
            "--reading-letter-spacing": f"{letter_spacing}em",
            "--reading-font-family": DYSLEXIC_FONT_FAMILY if dyslexic_font else DEFAULT_FONT_FAMILY,
        },
    }


def get_reading_preferences(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Fetch stored reading comfort preferences for `student_id`, falling back to defaults."""
    sid = str(student_id or "").strip()
    if not sid:
        return normalize_reading_preferences(DEFAULT_PREFERENCES)

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_reading_comfort_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT font_size_step, line_spacing, letter_spacing, dyslexic_font
            FROM reading_comfort_preferences
            WHERE student_id = ?
            """,
            (sid,),
        )
        row = cursor.fetchone()
        if not row:
            return normalize_reading_preferences(DEFAULT_PREFERENCES)

        return normalize_reading_preferences(
            {
                "font_size_step": row[0],
                "line_spacing": row[1],
                "letter_spacing": row[2],
                "dyslexic_font": bool(row[3]),
            }
        )
    finally:
        if close_after:
            conn.close()


def save_reading_preferences(
    student_id: str,
    payload: Optional[Dict[str, Any]],
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Validate and persist reading comfort preferences for `student_id`."""
    sid = str(student_id or "").strip()
    if not sid:
        raise ValueError("student_id is required to persist reading preferences.")

    normalized = normalize_reading_preferences(payload)
    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_reading_comfort_table(conn)
        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            INSERT INTO reading_comfort_preferences (
                student_id, font_size_step, line_spacing, letter_spacing, dyslexic_font, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                font_size_step = excluded.font_size_step,
                line_spacing = excluded.line_spacing,
                letter_spacing = excluded.letter_spacing,
                dyslexic_font = excluded.dyslexic_font,
                updated_at = excluded.updated_at
            """,
            (
                sid,
                normalized["font_size_step"],
                normalized["line_spacing"],
                normalized["letter_spacing"],
                1 if normalized["dyslexic_font"] else 0,
                now_iso,
            ),
        )
        conn.commit()
        return normalized
    finally:
        if close_after:
            conn.close()
