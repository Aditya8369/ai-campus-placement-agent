"""
Personal Calendar Subscription Feed Service (#1136)
===================================================
Manages per-user revocable secret tokens and generates live read-only
RFC 5545 iCalendar (webcal / .ics) feeds aggregating the student's:
1. Placement preparation calendar events (`preparation_calendar_events`).
2. Active application deadlines (`job_applications.deadline_date`).
3. Unacknowledged deadline reminders (`application_deadline_reminders`).
4. Campus drives for followed/applied companies (`company_profiles.drive_date`).

Privacy & Caching Guarantees:
- Sensitive/private user notes (`notes`, `description`, `job_description`) are
  strictly excluded from every emitted VEVENT.
- Stable per-item UIDs ensure calendar clients update events in place across
  refreshes and token rotations without duplicates.
- Responses support conditional ETags and sensible private cache headers.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from utils.database import get_db_connection
from utils.ics_builder import escape_ics_text, fold_ics_line

logger = logging.getLogger(__name__)

UID_DOMAIN = "ai-campus-placement-agent"
FEED_CACHE_MAX_AGE_SECONDS = 300
MIN_TOKEN_LENGTH = 16
MAX_TOKEN_LENGTH = 128


def _hash_feed_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def ensure_calendar_feed_tables(conn: sqlite3.Connection) -> None:
    """Ensures `user_calendar_feed_tokens` table and indexes exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS user_calendar_feed_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL UNIQUE,
            token_hash TEXT NOT NULL UNIQUE,
            feed_token TEXT NOT NULL,
            is_enabled INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rotated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            disabled_at TIMESTAMP,
            last_accessed_at TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_cal_feed_token_hash ON user_calendar_feed_tokens(token_hash)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_cal_feed_user ON user_calendar_feed_tokens(user_id)"
    )
    conn.commit()


def _format_token_status(row: Optional[sqlite3.Row]) -> Dict[str, Any]:
    if not row:
        return {
            "has_token": False,
            "is_enabled": False,
            "feed_token": None,
            "created_at": None,
            "rotated_at": None,
            "disabled_at": None,
            "last_accessed_at": None,
        }
    d = dict(row)
    is_enabled = bool(d.get("is_enabled"))
    return {
        "has_token": True,
        "is_enabled": is_enabled,
        "feed_token": d.get("feed_token") if is_enabled else None,
        "created_at": d.get("created_at"),
        "rotated_at": d.get("rotated_at"),
        "disabled_at": d.get("disabled_at"),
        "last_accessed_at": d.get("last_accessed_at"),
    }


def get_calendar_feed_status(
    user_id: str,
    auto_create: bool = False,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Retrieves the user's calendar feed token status, optionally creating one on first use."""
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required.")

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_calendar_feed_tables(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        row = cursor.fetchone()
        if row is not None or not auto_create:
            return _format_token_status(row)

        return regenerate_calendar_feed_token(uid, conn=conn)
    finally:
        if close_after:
            conn.close()


def regenerate_calendar_feed_token(
    user_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """
    Generates a fresh secret token for `user_id`, immediately revoking any prior token,
    and ensures the feed is enabled.
    """
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required.")

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_feed_token(raw_token)
    now_iso = datetime.now(timezone.utc).isoformat()

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_calendar_feed_tables(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        existing = cursor.fetchone()
        if existing:
            cursor.execute(
                """
                UPDATE user_calendar_feed_tokens
                SET token_hash = ?,
                    feed_token = ?,
                    is_enabled = 1,
                    rotated_at = ?,
                    disabled_at = NULL
                WHERE user_id = ?
                """,
                (token_hash, raw_token, now_iso, uid),
            )
        else:
            cursor.execute(
                """
                INSERT INTO user_calendar_feed_tokens (
                    id, user_id, token_hash, feed_token, is_enabled,
                    created_at, rotated_at, disabled_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?, NULL)
                """,
                (f"caltok_{uuid.uuid4().hex[:12]}", uid, token_hash, raw_token, now_iso, now_iso),
            )
        conn.commit()
        cursor.execute(
            "SELECT * FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        return _format_token_status(cursor.fetchone())
    finally:
        if close_after:
            conn.close()


def disable_calendar_feed(
    user_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Disables the user's personal calendar feed without issuing a new token."""
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required.")

    now_iso = datetime.now(timezone.utc).isoformat()
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_calendar_feed_tables(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE user_calendar_feed_tokens
            SET is_enabled = 0, disabled_at = ?
            WHERE user_id = ?
            """,
            (now_iso, uid),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        return _format_token_status(cursor.fetchone())
    finally:
        if close_after:
            conn.close()


def enable_calendar_feed(
    user_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Re-enables a previously disabled feed or provisions a new token if none exists."""
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required.")

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_calendar_feed_tables(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        existing = cursor.fetchone()
        if not existing:
            return regenerate_calendar_feed_token(uid, conn=conn)

        cursor.execute(
            """
            UPDATE user_calendar_feed_tokens
            SET is_enabled = 1, disabled_at = NULL
            WHERE user_id = ?
            """,
            (uid,),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM user_calendar_feed_tokens WHERE user_id = ?",
            (uid,),
        )
        return _format_token_status(cursor.fetchone())
    finally:
        if close_after:
            conn.close()


def resolve_user_for_feed_token(
    raw_token: str,
    conn: Optional[sqlite3.Connection] = None,
    touch_access: bool = True,
) -> Optional[str]:
    """
    Validates an incoming calendar feed token and returns the owning `user_id`
    only if the token matches the stored hash and the feed is enabled.
    """
    token = (raw_token or "").strip()
    if not token or len(token) < MIN_TOKEN_LENGTH or len(token) > MAX_TOKEN_LENGTH:
        return None

    expected_hash = _hash_feed_token(token)
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        ensure_calendar_feed_tables(conn)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT user_id, token_hash, is_enabled FROM user_calendar_feed_tokens WHERE token_hash = ?",
            (expected_hash,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        if not hmac.compare_digest(str(row["token_hash"]), expected_hash):
            return None
        if not bool(row["is_enabled"]):
            return None

        if touch_access:
            now_iso = datetime.now(timezone.utc).isoformat()
            cursor.execute(
                "UPDATE user_calendar_feed_tokens SET last_accessed_at = ? WHERE token_hash = ?",
                (now_iso, expected_hash),
            )
            conn.commit()

        return str(row["user_id"])
    finally:
        if close_after:
            conn.close()


def _table_exists(cursor: sqlite3.Cursor, table_name: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def _get_table_columns(cursor: sqlite3.Cursor, table_name: str) -> set[str]:
    if not _table_exists(cursor, table_name):
        return set()
    from utils.sql_safety import build_pragma_table_info_sql

    cursor.execute(build_pragma_table_info_sql(table_name))
    return {row[1] for row in cursor.fetchall()}


def _parse_date_only(raw: Optional[str]) -> Optional[date]:
    text = str(raw or "").strip()
    if len(text) < 10:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _parse_time_only(raw: Optional[str]) -> Optional[time]:
    text = str(raw or "").strip()
    if not text:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    return None


def collect_user_calendar_events(
    user_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """
    Collects the user's non-sensitive drives, deadlines, calendar events, and reminders
    with deterministic stable UIDs. Private/sensitive notes are never included.
    """
    uid = str(user_id or "").strip()
    if not uid:
        return []

    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    events: List[Dict[str, Any]] = []
    seen_uids: set[str] = set()

    def _add_event(item: Dict[str, Any]) -> None:
        if item["uid"] not in seen_uids:
            seen_uids.add(item["uid"])
            events.append(item)

    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 1. Preparation calendar events (exclude private `description` notes)
        prep_cols = _get_table_columns(cursor, "preparation_calendar_events")
        if prep_cols:
            cursor.execute(
                """
                SELECT id, title, event_type, event_date, event_time, company_name, priority, completed
                FROM preparation_calendar_events
                WHERE student_id = ?
                """,
                (uid,),
            )
            for row in cursor.fetchall():
                d_val = _parse_date_only(row["event_date"])
                if not d_val:
                    continue
                t_val = _parse_time_only(row["event_time"])
                evt_type = (row["event_type"] or "preparation").strip().lower()
                title = (row["title"] or "Placement Activity").strip()
                company = (row["company_name"] or "").strip()
                if company and company.lower() not in title.lower():
                    summary = f"{title} - {company}"
                else:
                    summary = title
                priority = (row["priority"] or "Medium").strip()
                desc_parts = [f"Category: {evt_type.capitalize()}", f"Priority: {priority}"]
                if company:
                    desc_parts.append(f"Company: {company}")

                _add_event(
                    {
                        "uid": f"prep-{row['id']}@{UID_DOMAIN}",
                        "summary": summary,
                        "description": " | ".join(desc_parts),
                        "category": evt_type.upper(),
                        "date": d_val,
                        "time": t_val,
                        "status": "COMPLETED" if row["completed"] else "CONFIRMED",
                    }
                )

        # 2. Job application deadlines (exclude `notes` and `job_description`)
        app_cols = _get_table_columns(cursor, "job_applications")
        applied_companies: set[str] = set()
        if app_cols:
            archived_clause = " AND (is_archived IS NULL OR is_archived = 0)" if "is_archived" in app_cols else ""
            cursor.execute(
                "SELECT id, company_name, role_title, status, deadline_date "
                "FROM job_applications WHERE student_id = ?" + archived_clause,
                (uid,),
            )
            for row in cursor.fetchall():
                comp = (row["company_name"] or "").strip()
                if comp:
                    applied_companies.add(comp.lower())
                d_val = _parse_date_only(row["deadline_date"])
                if not d_val:
                    continue
                role = (row["role_title"] or "Role").strip()
                app_status = (row["status"] or "Applied").strip()
                _add_event(
                    {
                        "uid": f"app-deadline-{row['id']}@{UID_DOMAIN}",
                        "summary": f"Deadline: {comp} - {role}" if comp else f"Deadline: {role}",
                        "description": f"Application deadline | Company: {comp or 'N/A'} | Status: {app_status}",
                        "category": "DEADLINE",
                        "date": d_val,
                        "time": None,
                        "status": "CONFIRMED",
                    }
                )

        # 3. Active unacknowledged deadline reminders
        rem_cols = _get_table_columns(cursor, "application_deadline_reminders")
        if rem_cols:
            cursor.execute(
                """
                SELECT id, title, company_name, deadline_date, urgency_level
                FROM application_deadline_reminders
                WHERE student_id = ? AND is_acknowledged = 0
                """,
                (uid,),
            )
            for row in cursor.fetchall():
                d_val = _parse_date_only(row["deadline_date"])
                if not d_val:
                    continue
                company = (row["company_name"] or "").strip()
                title = (row["title"] or "Deadline Reminder").strip()
                urgency = (row["urgency_level"] or "upcoming").strip()
                summary = f"Reminder ({urgency}): {title}"
                if company and company.lower() not in summary.lower():
                    summary = f"{summary} - {company}"
                _add_event(
                    {
                        "uid": f"reminder-{row['id']}@{UID_DOMAIN}",
                        "summary": summary,
                        "description": f"Deadline reminder | Urgency: {urgency} | Company: {company or 'N/A'}",
                        "category": "REMINDER",
                        "date": d_val,
                        "time": None,
                        "status": "CONFIRMED",
                    }
                )

        # 4. Scheduled drives for user's followed or applied companies (exclude watchlist `notes`)
        comp_cols = _get_table_columns(cursor, "company_profiles")
        watch_cols = _get_table_columns(cursor, "user_company_watchlist")
        if "drive_date" in comp_cols:
            followed_company_ids: set[str] = set()
            followed_company_names: set[str] = set()
            if watch_cols:
                cursor.execute(
                    "SELECT company_id, company_name FROM user_company_watchlist WHERE student_id = ?",
                    (uid,),
                )
                for row in cursor.fetchall():
                    if row["company_id"]:
                        followed_company_ids.add(str(row["company_id"]))
                    if row["company_name"]:
                        followed_company_names.add(str(row["company_name"]).strip().lower())

            target_names = followed_company_names | applied_companies
            if followed_company_ids or target_names:
                cursor.execute(
                    """
                    SELECT id, company_name, drive_date, hiring_tier, is_active
                    FROM company_profiles
                    WHERE drive_date IS NOT NULL AND TRIM(drive_date) != ''
                    """
                )
                for row in cursor.fetchall():
                    if "is_active" in comp_cols and row["is_active"] == 0:
                        continue
                    cid = str(row["id"])
                    cname = (row["company_name"] or "").strip()
                    if cid not in followed_company_ids and cname.lower() not in target_names:
                        continue
                    d_val = _parse_date_only(row["drive_date"])
                    if not d_val:
                        continue
                    tier = (row["hiring_tier"] or "Campus").strip()
                    _add_event(
                        {
                            "uid": f"drive-{cid}@{UID_DOMAIN}",
                            "summary": f"Campus Drive: {cname}",
                            "description": f"Campus placement drive | Company: {cname} | Tier: {tier}",
                            "category": "DRIVE",
                            "date": d_val,
                            "time": None,
                            "status": "CONFIRMED",
                        }
                    )

        events.sort(
            key=lambda item: (
                item["date"].isoformat(),
                item["time"].isoformat() if item["time"] else "",
                item["uid"],
            )
        )
        return events
    finally:
        if close_after:
            conn.close()


def _compute_feed_etag(events: List[Dict[str, Any]]) -> str:
    canonical_payload = [
        {
            "uid": ev["uid"],
            "summary": ev["summary"],
            "description": ev["description"],
            "category": ev["category"],
            "date": ev["date"].isoformat(),
            "time": ev["time"].isoformat() if ev["time"] else None,
            "status": ev["status"],
        }
        for ev in events
    ]
    digest = hashlib.sha256(
        json.dumps(canonical_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()[:32]
    return f'"{digest}"'


def build_user_calendar_feed_ics(
    user_id: str,
    now_dt: Optional[datetime] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Tuple[str, str]:
    """
    Renders a complete RFC 5545 iCalendar subscription feed and deterministic ETag
    for `user_id`.
    """
    events = collect_user_calendar_events(user_id=user_id, conn=conn)
    etag = _compute_feed_etag(events)

    stamp_dt = now_dt or datetime.now(timezone.utc)
    if stamp_dt.tzinfo is None:
        stamp_dt = stamp_dt.replace(tzinfo=timezone.utc)
    else:
        stamp_dt = stamp_dt.astimezone(timezone.utc)
    dtstamp = stamp_dt.strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//AI Campus Placement Agent//Personal Calendar Feed//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Placement Drives & Deadlines",
        "X-WR-CALDESC:Live subscription feed of campus drives, deadlines, and reminders.",
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H",
    ]

    for ev in events:
        d_val: date = ev["date"]
        t_val: Optional[time] = ev["time"]
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{ev['uid']}",
            f"DTSTAMP:{dtstamp}",
            f"SUMMARY:{escape_ics_text(ev['summary'])}",
            f"DESCRIPTION:{escape_ics_text(ev['description'])}",
        ])
        if t_val is not None:
            start_dt = datetime.combine(d_val, t_val)
            end_dt = start_dt + timedelta(hours=1)
            lines.append(f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%S')}")
            lines.append(f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%S')}")
        else:
            next_day = d_val + timedelta(days=1)
            lines.append(f"DTSTART;VALUE=DATE:{d_val.strftime('%Y%m%d')}")
            lines.append(f"DTEND;VALUE=DATE:{next_day.strftime('%Y%m%d')}")

        lines.extend([
            f"CATEGORIES:{escape_ics_text(ev['category'])}",
            f"STATUS:{ev['status']}",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")
    ics_text = "\r\n".join(fold_ics_line(line) for line in lines) + "\r\n"
    return ics_text, etag
