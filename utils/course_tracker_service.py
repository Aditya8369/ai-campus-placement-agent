"""
Student Course Progress Tracker & Roadmap Skill Linkage Service (#2233)
=======================================================================
Tracks external/self-paced courses added by students (title, platform, URL,
target skill, progress percentage 0-100), derives completion state, generates a
copy-ready resume bullet line when a course is completed, and links course
progress onto roadmap skills and personal data exports.
"""

from __future__ import annotations

import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from utils.database import get_db_connection

COURSE_STATUS_VALUES = ("not_started", "in_progress", "completed")

RECOMMENDED_PLATFORMS = (
    "Coursera",
    "edX",
    "Udemy",
    "NPTEL",
    "freeCodeCamp",
    "MIT OpenCourseWare",
    "DeepLearning.AI",
    "YouTube",
    "Official Docs",
    "Other",
)

_MAX_TITLE_LEN = 160
_MAX_PLATFORM_LEN = 80
_MAX_SKILL_LEN = 100
_MAX_URL_LEN = 500
_MAX_NOTES_LEN = 1000
_MAX_RESUME_LINE_LEN = 400


class CourseTrackerValidationError(ValueError):
    """Raised when a course tracker payload violates field constraints."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_student_courses_table(cursor: sqlite3.Cursor) -> None:
    """Create the student_courses table idempotently if missing."""
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_courses (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            course_title TEXT NOT NULL,
            platform TEXT NOT NULL DEFAULT '',
            course_url TEXT NOT NULL DEFAULT '',
            target_skill TEXT NOT NULL DEFAULT '',
            progress_pct INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'not_started',
            resume_line TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            completed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_student_courses_student "
        "ON student_courses(student_id, updated_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_student_courses_skill "
        "ON student_courses(student_id, target_skill)"
    )


def _clean_text(value: Any, max_len: int, field_name: str, required: bool = False) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if required and not text:
        raise CourseTrackerValidationError(f"{field_name} is required.")
    if len(text) > max_len:
        raise CourseTrackerValidationError(
            f"{field_name} must be at most {max_len} characters."
        )
    return text


def validate_course_url(url: Any) -> str:
    """Validate optional course URL allowing only empty string or http(s) URLs."""
    cleaned = str(url or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > _MAX_URL_LEN:
        raise CourseTrackerValidationError(
            f"course_url must be at most {_MAX_URL_LEN} characters."
        )
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise CourseTrackerValidationError(
            "course_url must start with http:// or https:// and include a valid host."
        )
    return cleaned


def normalize_progress_pct(value: Any) -> int:
    """Coerce and validate a course completion percentage in the 0-100 range."""
    if value is None or value == "":
        return 0
    if isinstance(value, bool):
        raise CourseTrackerValidationError("progress_pct must be an integer between 0 and 100.")
    try:
        pct = int(float(value)) if isinstance(value, str) and "." in value else int(value)
    except (TypeError, ValueError) as exc:
        raise CourseTrackerValidationError("progress_pct must be an integer between 0 and 100.") from exc
    if pct < 0 or pct > 100:
        raise CourseTrackerValidationError("progress_pct must be between 0 and 100.")
    return pct


def derive_course_status(progress_pct: int) -> str:
    """Derive canonical course status from integer percentage (0..100)."""
    if progress_pct >= 100:
        return "completed"
    if progress_pct > 0:
        return "in_progress"
    return "not_started"


def generate_course_resume_line(
    course_title: str,
    platform: str = "",
    target_skill: str = "",
) -> str:
    """Generate a concise, ATS-friendly resume bullet line for a completed course."""
    title = re.sub(r"\s+", " ", str(course_title or "")).strip() or "Technical Course"
    plat = re.sub(r"\s+", " ", str(platform or "")).strip()
    skill = re.sub(r"\s+", " ", str(target_skill or "")).strip()

    if plat and skill:
        return f"Completed {title} ({plat}), applying practical concepts in {skill}."
    if plat:
        return f"Completed {title} ({plat}), strengthening role-relevant technical fundamentals."
    if skill:
        return f"Completed {title}, building hands-on proficiency in {skill}."
    return f"Completed {title}, strengthening role-relevant technical readiness."


def normalize_skill_key(skill_name: Any) -> str:
    """Normalize a skill label for case-insensitive roadmap matching."""
    return re.sub(r"\s+", " ", str(skill_name or "")).strip().lower()


def _serialize_course_row(row: sqlite3.Row | Dict[str, Any]) -> Dict[str, Any]:
    rec = dict(row)
    pct = int(rec.get("progress_pct") or 0)
    status = rec.get("status") or derive_course_status(pct)
    completed = status == "completed" or pct >= 100
    stored_resume_line = str(rec.get("resume_line") or "").strip()
    suggested = (
        stored_resume_line
        or generate_course_resume_line(
            rec.get("course_title", ""),
            rec.get("platform", ""),
            rec.get("target_skill", ""),
        )
    ) if completed else None

    return {
        "id": rec["id"],
        "student_id": rec["student_id"],
        "course_title": rec["course_title"],
        "platform": rec.get("platform") or "",
        "course_url": rec.get("course_url") or "",
        "target_skill": rec.get("target_skill") or "",
        "progress_pct": pct,
        "status": status,
        "is_completed": completed,
        "resume_line": stored_resume_line if completed else "",
        "suggested_resume_line": suggested,
        "notes": rec.get("notes") or "",
        "completed_at": rec.get("completed_at"),
        "created_at": rec.get("created_at"),
        "updated_at": rec.get("updated_at"),
    }


def create_student_course(
    student_id: str,
    course_title: str,
    platform: str = "",
    course_url: str = "",
    target_skill: str = "",
    progress_pct: Any = 0,
    notes: str = "",
    resume_line: Optional[str] = None,
) -> Dict[str, Any]:
    """Create and persist a tracked course record for a student."""
    sid = _clean_text(student_id, 128, "student_id", required=True)
    title = _clean_text(course_title, _MAX_TITLE_LEN, "course_title", required=True)
    plat = _clean_text(platform, _MAX_PLATFORM_LEN, "platform")
    url = validate_course_url(course_url)
    skill = _clean_text(target_skill, _MAX_SKILL_LEN, "target_skill")
    pct = normalize_progress_pct(progress_pct)
    note_text = _clean_text(notes, _MAX_NOTES_LEN, "notes")
    status = derive_course_status(pct)
    now = _utc_now_iso()
    completed_at = now if status == "completed" else None

    custom_resume = _clean_text(resume_line, _MAX_RESUME_LINE_LEN, "resume_line") if resume_line else ""
    final_resume_line = (
        custom_resume or generate_course_resume_line(title, plat, skill)
        if status == "completed"
        else ""
    )

    course_id = f"crs_{uuid.uuid4().hex[:12]}"
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_student_courses_table(cursor)
        cursor.execute(
            """
            INSERT INTO student_courses (
                id, student_id, course_title, platform, course_url,
                target_skill, progress_pct, status, resume_line, notes,
                completed_at, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                course_id,
                sid,
                title,
                plat,
                url,
                skill,
                pct,
                status,
                final_resume_line,
                note_text,
                completed_at,
                now,
                now,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM student_courses WHERE id = ? AND student_id = ?",
            (course_id, sid),
        )
        row = cursor.fetchone()
    return _serialize_course_row(row)


def list_student_courses(
    student_id: str,
    status_filter: Optional[str] = None,
    skill_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List tracked courses belonging to the specified student."""
    if not student_id or not str(student_id).strip():
        return []
    sid = str(student_id).strip()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_student_courses_table(cursor)
        if status_filter and status_filter in COURSE_STATUS_VALUES:
            cursor.execute(
                "SELECT * FROM student_courses WHERE student_id = ? AND status = ? "
                "ORDER BY updated_at DESC, created_at DESC",
                (sid, status_filter),
            )
        else:
            cursor.execute(
                "SELECT * FROM student_courses WHERE student_id = ? "
                "ORDER BY updated_at DESC, created_at DESC",
                (sid,),
            )
        rows = cursor.fetchall()

    items = [_serialize_course_row(r) for r in rows]
    if skill_filter and str(skill_filter).strip():
        needle = normalize_skill_key(skill_filter)
        items = [c for c in items if normalize_skill_key(c["target_skill"]) == needle]
    return items


def get_student_course(student_id: str, course_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a single course record scoped to the owning student."""
    if not student_id or not course_id:
        return None
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_student_courses_table(cursor)
        cursor.execute(
            "SELECT * FROM student_courses WHERE id = ? AND student_id = ?",
            (str(course_id).strip(), str(student_id).strip()),
        )
        row = cursor.fetchone()
    return _serialize_course_row(row) if row else None


def update_student_course(
    student_id: str,
    course_id: str,
    updates: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Update mutable fields of a student's tracked course and refresh completion state."""
    existing = get_student_course(student_id, course_id)
    if not existing:
        return None

    title = (
        _clean_text(updates["course_title"], _MAX_TITLE_LEN, "course_title", required=True)
        if "course_title" in updates
        else existing["course_title"]
    )
    plat = (
        _clean_text(updates["platform"], _MAX_PLATFORM_LEN, "platform")
        if "platform" in updates
        else existing["platform"]
    )
    url = (
        validate_course_url(updates["course_url"])
        if "course_url" in updates
        else existing["course_url"]
    )
    skill = (
        _clean_text(updates["target_skill"], _MAX_SKILL_LEN, "target_skill")
        if "target_skill" in updates
        else existing["target_skill"]
    )
    pct = (
        normalize_progress_pct(updates["progress_pct"])
        if "progress_pct" in updates
        else existing["progress_pct"]
    )
    note_text = (
        _clean_text(updates["notes"], _MAX_NOTES_LEN, "notes")
        if "notes" in updates
        else existing["notes"]
    )

    new_status = derive_course_status(pct)
    now = _utc_now_iso()
    if new_status == "completed":
        completed_at = existing["completed_at"] or now
        auto_prev = generate_course_resume_line(
            existing["course_title"], existing["platform"], existing["target_skill"]
        )
        if "resume_line" in updates and updates["resume_line"] is not None:
            final_resume_line = (
                _clean_text(updates["resume_line"], _MAX_RESUME_LINE_LEN, "resume_line")
                or generate_course_resume_line(title, plat, skill)
            )
        elif existing["resume_line"] and existing["resume_line"] != auto_prev:
            final_resume_line = existing["resume_line"]
        else:
            final_resume_line = generate_course_resume_line(title, plat, skill)
    else:
        completed_at = None
        final_resume_line = ""

    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_student_courses_table(cursor)
        cursor.execute(
            """
            UPDATE student_courses
            SET course_title = ?,
                platform = ?,
                course_url = ?,
                target_skill = ?,
                progress_pct = ?,
                status = ?,
                resume_line = ?,
                notes = ?,
                completed_at = ?,
                updated_at = ?
            WHERE id = ? AND student_id = ?
            """,
            (
                title,
                plat,
                url,
                skill,
                pct,
                new_status,
                final_resume_line,
                note_text,
                completed_at,
                now,
                course_id,
                student_id,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM student_courses WHERE id = ? AND student_id = ?",
            (course_id, student_id),
        )
        row = cursor.fetchone()
    return _serialize_course_row(row) if row else None


def delete_student_course(student_id: str, course_id: str) -> bool:
    """Delete a tracked course only if owned by student_id."""
    if not student_id or not course_id:
        return False
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_student_courses_table(cursor)
        cursor.execute(
            "DELETE FROM student_courses WHERE id = ? AND student_id = ?",
            (str(course_id).strip(), str(student_id).strip()),
        )
        conn.commit()
        return cursor.rowcount > 0


def summarize_linked_skill_progress(
    student_id: Optional[str] = None,
    courses: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Aggregate course progress per normalized target_skill key.

    Status rules per linked skill:
    - ``completed`` if at least one linked course reached 100% (completed)
    - ``in_progress`` if any linked course has progress > 0%
    - ``not_started`` otherwise
    """
    items = courses if courses is not None else (list_student_courses(student_id) if student_id else [])
    grouped: Dict[str, Dict[str, Any]] = {}

    for course in items:
        raw_skill = str(course.get("target_skill") or "").strip()
        key = normalize_skill_key(raw_skill)
        if not key:
            continue
        entry = grouped.setdefault(
            key,
            {
                "skill": raw_skill,
                "skill_key": key,
                "status": "not_started",
                "max_progress_pct": 0,
                "total_courses": 0,
                "completed_count": 0,
                "in_progress_count": 0,
                "completed_courses": [],
                "courses": [],
            },
        )
        pct = int(course.get("progress_pct") or 0)
        entry["total_courses"] += 1
        entry["max_progress_pct"] = max(entry["max_progress_pct"], pct)
        entry["courses"].append(course)
        if course.get("status") == "completed" or pct >= 100:
            entry["completed_count"] += 1
            entry["completed_courses"].append(course)
        elif pct > 0 or course.get("status") == "in_progress":
            entry["in_progress_count"] += 1

    for entry in grouped.values():
        if entry["completed_count"] > 0:
            entry["status"] = "completed"
        elif entry["max_progress_pct"] > 0 or entry["in_progress_count"] > 0:
            entry["status"] = "in_progress"
        else:
            entry["status"] = "not_started"

    return grouped


def get_course_tracker_summary(
    student_id: Optional[str] = None,
    courses: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Return full course tracker snapshot: courses, completed list, linked skills, and counts."""
    items = courses if courses is not None else (list_student_courses(student_id) if student_id else [])
    skill_map = summarize_linked_skill_progress(courses=items)
    completed_courses = [c for c in items if c.get("status") == "completed" or int(c.get("progress_pct") or 0) >= 100]
    in_progress_courses = [
        c for c in items if c.get("status") == "in_progress" or (0 < int(c.get("progress_pct") or 0) < 100)
    ]
    not_started_courses = [c for c in items if c not in completed_courses and c not in in_progress_courses]

    return {
        "courses": items,
        "completed_courses": completed_courses,
        "skill_progress_map": skill_map,
        "linked_skills": sorted(skill_map.values(), key=lambda s: (s["status"] != "completed", s["skill"].lower())),
        "stats": {
            "total": len(items),
            "completed": len(completed_courses),
            "in_progress": len(in_progress_courses),
            "not_started": len(not_started_courses),
            "linked_skills_total": len(skill_map),
            "linked_skills_completed": sum(1 for v in skill_map.values() if v["status"] == "completed"),
        },
    }


def _match_skill_entry(skill_label: str, skill_map: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    key = normalize_skill_key(skill_label)
    if not key:
        return None
    if key in skill_map:
        return skill_map[key]
    for candidate_key, entry in skill_map.items():
        if re.search(rf"(?<![a-z0-9+#.]){re.escape(candidate_key)}(?![a-z0-9+#.])", key):
            return entry
        if re.search(rf"(?<![a-z0-9+#.]){re.escape(key)}(?![a-z0-9+#.])", candidate_key):
            return entry
    return None


def apply_course_progress_to_roadmap(
    roadmap_plan: Optional[List[Dict[str, Any]]],
    student_id: Optional[str] = None,
    courses: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Attach linked course & skill status metadata onto each week of ``roadmap_plan``.
    """
    summary = get_course_tracker_summary(student_id=student_id, courses=courses)
    skill_map = summary["skill_progress_map"]

    if isinstance(roadmap_plan, list):
        for week in roadmap_plan:
            if not isinstance(week, dict):
                continue
            raw_skills = week.get("skills") if isinstance(week.get("skills"), list) else []
            skill_statuses: List[Dict[str, Any]] = []
            seen_course_ids = set()
            linked_courses: List[Dict[str, Any]] = []
            completed_week_courses: List[Dict[str, Any]] = []

            for raw_skill in raw_skills:
                skill_name = str(raw_skill or "").strip()
                if not skill_name:
                    continue
                matched = _match_skill_entry(skill_name, skill_map)
                if matched:
                    skill_statuses.append(
                        {
                            "skill": skill_name,
                            "status": matched["status"],
                            "max_progress_pct": matched["max_progress_pct"],
                            "completed_count": matched["completed_count"],
                            "total_courses": matched["total_courses"],
                            "completed_courses": matched["completed_courses"],
                        }
                    )
                    for crs in matched["courses"]:
                        cid = crs.get("id")
                        if cid not in seen_course_ids:
                            seen_course_ids.add(cid)
                            linked_courses.append(crs)
                            if crs.get("status") == "completed":
                                completed_week_courses.append(crs)
                else:
                    skill_statuses.append(
                        {
                            "skill": skill_name,
                            "status": "unlinked",
                            "max_progress_pct": 0,
                            "completed_count": 0,
                            "total_courses": 0,
                            "completed_courses": [],
                        }
                    )

            week["skill_statuses"] = skill_statuses
            week["linked_courses"] = linked_courses
            week["completed_courses"] = completed_week_courses

    return {
        "plan": roadmap_plan or [],
        **summary,
    }
