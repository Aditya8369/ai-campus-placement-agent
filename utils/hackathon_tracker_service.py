"""
Hackathons & Contests Achievement Tracker Service (#2220).

Allows students to record hackathons and competitive contests (`event_name`,
`event_date`, `role`, `project_name`, `result`, `project_link`), filter entries by
year and result, track which entries are not yet added to their resume, and
generate tailored resume bullet suggestions for each entry.
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from db.connection import get_connection
from utils.input_validator import HTML_TAGS_REGEX, URL_REGEX, ValidationError

RESULT_OPTIONS = (
    "Winner",
    "Runner-up",
    "Finalist",
    "Top 10",
    "Special Prize",
    "Shortlisted",
    "Participant",
)

_RESULT_CANONICAL_MAP = {r.lower(): r for r in RESULT_OPTIONS}

MAX_EVENT_NAME_LEN = 140
MAX_ROLE_LEN = 100
MAX_PROJECT_NAME_LEN = 140
MAX_RESULT_LEN = 80
MAX_LINK_LEN = 500

_DATE_REGEX = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def _clean_text(value: Any, field_name: str, min_len: int, max_len: int) -> str:
    raw = "" if value is None else str(value).strip()
    if len(raw) > max_len:
        raise ValidationError(
            f"{field_name} cannot exceed {max_len} characters.",
            {field_name: f"Maximum length is {max_len}."},
        )
    cleaned = HTML_TAGS_REGEX.sub("", raw).replace("<", "").replace(">", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < min_len:
        raise ValidationError(
            f"{field_name} must be at least {min_len} characters.",
            {field_name: f"Minimum length is {min_len}."},
        )
    return cleaned


def _parse_event_date(raw_date: Any) -> tuple[str, int]:
    val = "" if raw_date is None else str(raw_date).strip()
    match = _DATE_REGEX.match(val)
    if not match:
        raise ValidationError(
            "Event date must be in YYYY-MM-DD format.",
            {"event_date": "Use YYYY-MM-DD format (e.g. 2026-03-15)."},
        )
    year = int(match.group(1))
    month = int(match.group(2))
    day = int(match.group(3))
    try:
        date(year, month, day)
    except ValueError as exc:
        raise ValidationError(
            "Event date is not a valid calendar date.",
            {"event_date": "Enter a valid calendar date."},
        ) from exc
    if year < 1990 or year > 2100:
        raise ValidationError(
            "Event year must be between 1990 and 2100.",
            {"event_date": "Enter a realistic event year."},
        )
    return val, year


def _normalize_result(raw_result: Any) -> str:
    cleaned = _clean_text(raw_result, "result", 2, MAX_RESULT_LEN)
    return _RESULT_CANONICAL_MAP.get(cleaned.lower(), cleaned)


def _validate_project_link(raw_link: Any) -> str:
    val = "" if raw_link is None else str(raw_link).strip()
    if not val:
        return ""
    if len(val) > MAX_LINK_LEN:
        raise ValidationError(
            f"Project link cannot exceed {MAX_LINK_LEN} characters.",
            {"project_link": f"Maximum length is {MAX_LINK_LEN}."},
        )
    if not URL_REGEX.match(val):
        raise ValidationError(
            "Project link must start with http:// or https://.",
            {"project_link": "Provide a valid http:// or https:// URL."},
        )
    return val


def generate_resume_bullets(entry: Dict[str, Any]) -> List[str]:
    """
    Generates concrete, action-oriented resume bullets from a hackathon/contest entry.
    Always produces at least two tailored bullets quoting the exact event, year, role,
    project name, and verified result.
    """
    event_name = str(entry.get("event_name") or "").strip() or "Coding Hackathon"
    role = str(entry.get("role") or "").strip() or "Developer"
    project_name = str(entry.get("project_name") or "").strip() or "Solution Prototype"
    result = str(entry.get("result") or "").strip() or "Participant"
    event_date = str(entry.get("event_date") or "").strip()
    year = str(entry.get("event_year") or (event_date[:4] if len(event_date) >= 4 else "")).strip()
    year_suffix = f" ({year})" if year else ""
    project_link = str(entry.get("project_link") or "").strip()

    res_lower = result.lower()
    if any(k in res_lower for k in ("winner", "1st", "first", "champion")):
        verb_phrase = f"Won {result} at {event_name}{year_suffix}"
        outcome_phrase = f"securing {result} among competing teams"
    elif any(k in res_lower for k in ("runner", "2nd", "second", "3rd", "third", "finalist", "top", "prize", "shortlisted")):
        verb_phrase = f"Earned {result} at {event_name}{year_suffix}"
        outcome_phrase = f"finishing as {result}"
    else:
        verb_phrase = f"Represented team at {event_name}{year_suffix} ({result})"
        outcome_phrase = f"delivering a working submission ({result})"

    bullet_primary = (
        f"{verb_phrase} as {role} by designing and building {project_name}, {outcome_phrase}."
    )
    bullet_secondary = (
        f"Built {project_name} in {event_name}{year_suffix} serving as {role}; "
        f"demonstrated end-to-end prototype under timed competition constraints ({result})"
        + (f" [Link: {project_link}]." if project_link else ".")
    )
    return [bullet_primary, bullet_secondary]


def ensure_hackathon_tracker_schema(conn: Optional[sqlite3.Connection] = None) -> None:
    """Ensures hackathon_achievements table and indexes exist."""
    if conn is None:
        with get_connection() as managed_conn:
            ensure_hackathon_tracker_schema(managed_conn)
        return

    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hackathon_achievements (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            event_name TEXT NOT NULL,
            event_date TEXT NOT NULL,
            event_year INTEGER NOT NULL,
            role TEXT NOT NULL,
            project_name TEXT NOT NULL,
            result TEXT NOT NULL,
            project_link TEXT DEFAULT '',
            added_to_resume INTEGER NOT NULL DEFAULT 0,
            suggested_bullets_json TEXT NOT NULL DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_hackathons_student_year "
        "ON hackathon_achievements(student_id, event_year DESC, event_date DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_hackathons_student_result "
        "ON hackathon_achievements(student_id, result)"
    )
    conn.commit()


def _format_row(row: sqlite3.Row) -> Dict[str, Any]:
    rec = dict(row)
    raw_bullets = rec.pop("suggested_bullets_json", "[]")
    try:
        bullets = json.loads(raw_bullets) if raw_bullets else []
    except Exception:
        bullets = []
    if not isinstance(bullets, list) or not bullets:
        bullets = generate_resume_bullets(rec)

    return {
        "id": rec["id"],
        "student_id": rec["student_id"],
        "event_name": rec["event_name"],
        "event_date": rec["event_date"],
        "event_year": int(rec["event_year"]),
        "role": rec["role"],
        "project_name": rec["project_name"],
        "result": rec["result"],
        "project_link": rec.get("project_link") or "",
        "added_to_resume": bool(rec.get("added_to_resume")),
        "suggested_bullets": [str(b) for b in bullets],
        "created_at": rec.get("created_at"),
        "updated_at": rec.get("updated_at"),
    }


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_hackathon_entry(student_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Creates a new hackathon/contest achievement entry with generated resume bullets."""
    sid = str(student_id or "").strip()
    if not sid:
        raise ValidationError("Student identifier is required.")
    if not isinstance(payload, dict):
        raise ValidationError("Invalid entry payload.")

    event_name = _clean_text(payload.get("event_name"), "event_name", 2, MAX_EVENT_NAME_LEN)
    event_date, event_year = _parse_event_date(payload.get("event_date"))
    role = _clean_text(payload.get("role"), "role", 2, MAX_ROLE_LEN)
    project_name = _clean_text(
        payload.get("project_name") if payload.get("project_name") is not None else payload.get("project"),
        "project_name",
        2,
        MAX_PROJECT_NAME_LEN,
    )
    result = _normalize_result(payload.get("result"))
    raw_link = payload.get("project_link") if payload.get("project_link") is not None else payload.get("link")
    project_link = _validate_project_link(raw_link)
    added_to_resume = 1 if str(payload.get("added_to_resume", "")).lower() in ("1", "true", "yes", "on") or payload.get("added_to_resume") is True else 0

    entry_seed = {
        "event_name": event_name,
        "event_date": event_date,
        "event_year": event_year,
        "role": role,
        "project_name": project_name,
        "result": result,
        "project_link": project_link,
    }
    bullets = generate_resume_bullets(entry_seed)
    entry_id = f"hack-{uuid.uuid4().hex[:12]}"
    now = _utc_now_iso()

    with get_connection() as conn:
        ensure_hackathon_tracker_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO hackathon_achievements (
                id, student_id, event_name, event_date, event_year,
                role, project_name, result, project_link, added_to_resume,
                suggested_bullets_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry_id,
                sid,
                event_name,
                event_date,
                event_year,
                role,
                project_name,
                result,
                project_link,
                added_to_resume,
                json.dumps(bullets),
                now,
                now,
            ),
        )
        conn.commit()
        cursor.execute("SELECT * FROM hackathon_achievements WHERE id = ?", (entry_id,))
        return _format_row(cursor.fetchone())


def list_hackathon_entries(
    student_id: str,
    year: Optional[Any] = None,
    result: Optional[str] = None,
    resume_status: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Lists a student's hackathon/contest entries with optional filtering by year,
    result, and resume inclusion status (`pending` / `added`), alongside summary metrics.
    """
    sid = str(student_id or "").strip()
    if not sid:
        raise ValidationError("Student identifier is required.")

    clean_year: Optional[int] = None
    if year is not None and str(year).strip() and str(year).strip().lower() != "all":
        try:
            clean_year = int(str(year).strip())
        except ValueError as exc:
            raise ValidationError("Filter year must be an integer (e.g. 2026).") from exc

    clean_result = (result or "").strip()
    if clean_result.lower() == "all":
        clean_result = ""

    clean_resume = (resume_status or "").strip().lower()

    with get_connection() as conn:
        ensure_hackathon_tracker_schema(conn)
        cursor = conn.cursor()

        # Fetch all student entries first to build accurate summary and filter facets
        cursor.execute(
            "SELECT * FROM hackathon_achievements WHERE student_id = ? ORDER BY event_year DESC, event_date DESC, created_at DESC",
            (sid,),
        )
        all_rows = [_format_row(r) for r in cursor.fetchall()]

        available_years = sorted({r["event_year"] for r in all_rows}, reverse=True)
        available_results = sorted({r["result"] for r in all_rows})
        pending_resume_count = sum(1 for r in all_rows if not r["added_to_resume"])
        added_resume_count = sum(1 for r in all_rows if r["added_to_resume"])

        filtered = []
        for item in all_rows:
            if clean_year is not None and item["event_year"] != clean_year:
                continue
            if clean_result and item["result"].lower() != clean_result.lower():
                continue
            if clean_resume in ("pending", "not_added", "false", "0") and item["added_to_resume"]:
                continue
            if clean_resume in ("added", "true", "1") and not item["added_to_resume"]:
                continue
            filtered.append(item)

        return {
            "entries": filtered,
            "summary": {
                "total": len(all_rows),
                "matched": len(filtered),
                "pending_resume_count": pending_resume_count,
                "added_to_resume_count": added_resume_count,
                "available_years": available_years,
                "available_results": available_results,
            },
        }


def update_hackathon_entry(
    student_id: str, entry_id: str, payload: Dict[str, Any]
) -> Dict[str, Any]:
    """Updates an existing owner-scoped hackathon entry and regenerates suggested resume bullets."""
    sid = str(student_id or "").strip()
    eid = str(entry_id or "").strip()
    if not sid or not eid:
        raise ValidationError("Student identifier and entry id are required.")
    if not isinstance(payload, dict):
        raise ValidationError("Invalid update payload.")

    with get_connection() as conn:
        ensure_hackathon_tracker_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM hackathon_achievements WHERE id = ? AND student_id = ?",
            (eid, sid),
        )
        existing = cursor.fetchone()
        if not existing:
            raise KeyError(f"Hackathon entry '{eid}' not found.")

        existing_dict = dict(existing)

        event_name = (
            _clean_text(payload["event_name"], "event_name", 2, MAX_EVENT_NAME_LEN)
            if "event_name" in payload
            else existing_dict["event_name"]
        )
        if "event_date" in payload:
            event_date, event_year = _parse_event_date(payload["event_date"])
        else:
            event_date = existing_dict["event_date"]
            event_year = int(existing_dict["event_year"])

        role = (
            _clean_text(payload["role"], "role", 2, MAX_ROLE_LEN)
            if "role" in payload
            else existing_dict["role"]
        )
        if "project_name" in payload or "project" in payload:
            raw_proj = payload["project_name"] if "project_name" in payload else payload.get("project")
            project_name = _clean_text(raw_proj, "project_name", 2, MAX_PROJECT_NAME_LEN)
        else:
            project_name = existing_dict["project_name"]

        result = (
            _normalize_result(payload["result"])
            if "result" in payload
            else existing_dict["result"]
        )
        if "project_link" in payload or "link" in payload:
            raw_link = payload["project_link"] if "project_link" in payload else payload.get("link")
            project_link = _validate_project_link(raw_link)
        else:
            project_link = existing_dict.get("project_link") or ""

        if "added_to_resume" in payload:
            raw_added = payload["added_to_resume"]
            added_to_resume = (
                1
                if str(raw_added).lower() in ("1", "true", "yes", "on") or raw_added is True
                else 0
            )
        else:
            added_to_resume = int(existing_dict.get("added_to_resume") or 0)

        updated_seed = {
            "event_name": event_name,
            "event_date": event_date,
            "event_year": event_year,
            "role": role,
            "project_name": project_name,
            "result": result,
            "project_link": project_link,
        }
        bullets = generate_resume_bullets(updated_seed)
        now = _utc_now_iso()

        cursor.execute(
            """
            UPDATE hackathon_achievements
            SET event_name = ?, event_date = ?, event_year = ?, role = ?,
                project_name = ?, result = ?, project_link = ?, added_to_resume = ?,
                suggested_bullets_json = ?, updated_at = ?
            WHERE id = ? AND student_id = ?
            """,
            (
                event_name,
                event_date,
                event_year,
                role,
                project_name,
                result,
                project_link,
                added_to_resume,
                json.dumps(bullets),
                now,
                eid,
                sid,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM hackathon_achievements WHERE id = ? AND student_id = ?",
            (eid, sid),
        )
        return _format_row(cursor.fetchone())


def toggle_hackathon_resume_status(
    student_id: str, entry_id: str, added_to_resume: Optional[bool] = None
) -> Dict[str, Any]:
    """Marks or toggles whether a hackathon entry has been added to the student's resume."""
    sid = str(student_id or "").strip()
    eid = str(entry_id or "").strip()
    if not sid or not eid:
        raise ValidationError("Student identifier and entry id are required.")

    with get_connection() as conn:
        ensure_hackathon_tracker_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT added_to_resume FROM hackathon_achievements WHERE id = ? AND student_id = ?",
            (eid, sid),
        )
        row = cursor.fetchone()
        if not row:
            raise KeyError(f"Hackathon entry '{eid}' not found.")

        next_val = (0 if row["added_to_resume"] else 1) if added_to_resume is None else (1 if added_to_resume else 0)
        now = _utc_now_iso()
        cursor.execute(
            "UPDATE hackathon_achievements SET added_to_resume = ?, updated_at = ? WHERE id = ? AND student_id = ?",
            (next_val, now, eid, sid),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM hackathon_achievements WHERE id = ? AND student_id = ?",
            (eid, sid),
        )
        return _format_row(cursor.fetchone())


def delete_hackathon_entry(student_id: str, entry_id: str) -> bool:
    """Deletes an owner-scoped hackathon entry."""
    sid = str(student_id or "").strip()
    eid = str(entry_id or "").strip()
    if not sid or not eid:
        raise ValidationError("Student identifier and entry id are required.")

    with get_connection() as conn:
        ensure_hackathon_tracker_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM hackathon_achievements WHERE id = ? AND student_id = ?",
            (eid, sid),
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        return deleted
