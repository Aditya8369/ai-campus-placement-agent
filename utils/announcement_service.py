"""
Service for urgent announcement banners with scheduling, admin audit logging,
and per-user dismissal tracking (#924).
"""

import html
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

from utils.database import get_db_connection

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 500
MAX_LABEL_LENGTH = 100
MAX_URL_LENGTH = 500
ALLOWED_SEVERITIES = {"info", "warning"}


def init_announcements_schema(
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Ensures database tables and indexes for announcements exist."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS announcements (
                id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'info',
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                link_url TEXT,
                link_label TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_by TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcements_window ON "
            "announcements (is_active, start_time, end_time)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcements_created ON "
            "announcements (created_at DESC)"
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS announcement_dismissals (
                id TEXT PRIMARY KEY,
                announcement_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                dismissed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(announcement_id, user_id),
                FOREIGN KEY (announcement_id) REFERENCES announcements(id)
                    ON DELETE CASCADE
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcement_dismissals_user ON "
            "announcement_dismissals (user_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS "
            "idx_announcement_dismissals_announcement ON "
            "announcement_dismissals (announcement_id)"
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS announcement_audit_logs (
                id TEXT PRIMARY KEY,
                announcement_id TEXT NOT NULL,
                admin_id TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcement_audit_ann ON "
            "announcement_audit_logs (announcement_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcement_audit_admin ON "
            "announcement_audit_logs (admin_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_announcement_audit_created ON "
            "announcement_audit_logs (created_at DESC)"
        )
        cursor.execute("PRAGMA table_info(announcements)")
        ann_cols = {row[1] for row in cursor.fetchall()}
        for col_name, col_def in (
            ("archived_at", "TEXT"),
            ("archived_season", "TEXT"),
            ("rollover_id", "TEXT"),
        ):
            if col_name not in ann_cols:
                cursor.execute(f"ALTER TABLE announcements ADD COLUMN {col_name} {col_def}")
        conn.commit()
    except Exception as exc:
        logger.error(f"Error initializing announcements schema: {exc}")
    finally:
        if close_after:
            conn.close()


def parse_datetime(val: Union[str, datetime]) -> datetime:
    """Parses datetime strings into a timezone-aware UTC datetime."""
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)

    if not val or not str(val).strip():
        raise ValueError("Datetime string cannot be empty.")

    clean = str(val).strip()
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    if " " in clean and "T" not in clean:
        clean = clean.replace(" ", "T")

    try:
        dt = datetime.fromisoformat(clean)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(clean, fmt)
                return dt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        raise ValueError(f"Invalid datetime format: {val}")


def format_datetime_utc(dt: datetime) -> str:
    """Formats a UTC datetime into an ISO-8601 string for DB comparison."""
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_and_sanitize_announcement_data(
    text: str,
    severity: str = "info",
    start_time: Union[str, datetime] = None,
    end_time: Union[str, datetime] = None,
    link_url: Optional[str] = None,
    link_label: Optional[str] = None,
    is_active: bool = True,
) -> Dict[str, Any]:
    """
    Validates, limits length, and escapes announcement inputs for security.
    Returns cleaned dictionary ready for database operations.
    """
    if not text or not str(text).strip():
        raise ValueError("Announcement text is required and cannot be empty.")

    raw_text = str(text).strip()
    if len(raw_text) > MAX_TEXT_LENGTH:
        raise ValueError(
            f"Announcement text exceeds maximum length of "
            f"{MAX_TEXT_LENGTH} characters."
        )

    sanitized_text = html.escape(raw_text)

    clean_severity = (str(severity).strip().lower() if severity else "info")
    if clean_severity not in ALLOWED_SEVERITIES:
        valid_sev = ", ".join(ALLOWED_SEVERITIES)
        raise ValueError(
            f"Invalid severity '{severity}'. "
            f"Allowed severities are: {valid_sev}."
        )

    if not start_time:
        raise ValueError("start_time is required.")
    if not end_time:
        raise ValueError("end_time is required.")

    start_dt = parse_datetime(start_time)
    end_dt = parse_datetime(end_time)

    if start_dt >= end_dt:
        raise ValueError("start_time must be strictly before end_time.")

    sanitized_url = None
    if link_url and str(link_url).strip():
        raw_url = str(link_url).strip()
        if len(raw_url) > MAX_URL_LENGTH:
            raise ValueError(
                f"Link URL exceeds maximum length of {MAX_URL_LENGTH} "
                f"characters."
            )
        is_safe_proto = (
            raw_url.startswith("http://")
            or raw_url.startswith("https://")
            or raw_url.startswith("/")
        )
        if not is_safe_proto:
            raise ValueError(
                "Invalid link URL. Must start with http://, https://, or /."
            )
        sanitized_url = html.escape(raw_url)

    sanitized_label = None
    if link_label and str(link_label).strip():
        raw_label = str(link_label).strip()
        if len(raw_label) > MAX_LABEL_LENGTH:
            raise ValueError(
                f"Link label exceeds maximum length of {MAX_LABEL_LENGTH} "
                f"characters."
            )
        sanitized_label = html.escape(raw_label)

    return {
        "text": sanitized_text,
        "severity": clean_severity,
        "start_time": format_datetime_utc(start_dt),
        "end_time": format_datetime_utc(end_dt),
        "link_url": sanitized_url,
        "link_label": sanitized_label,
        "is_active": 1 if is_active else 0,
    }


def record_announcement_audit_log(
    announcement_id: str,
    admin_id: str,
    action: str,
    details: Optional[Union[Dict[str, Any], str]] = None,
    ip_address: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Appends an immutable audit log entry for announcement management."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    log_id = str(uuid.uuid4())
    if isinstance(details, (dict, list)):
        details_str = json.dumps(details)
    else:
        details_str = details or ""

    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO announcement_audit_logs (
                id, announcement_id, admin_id, action, details,
                ip_address, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                log_id,
                announcement_id,
                admin_id or "admin",
                action,
                details_str,
                ip_address,
            ),
        )
        conn.commit()

        try:
            from utils.admin_user_service import record_admin_user_audit_log
            record_admin_user_audit_log(
                admin_id=admin_id or "admin",
                action=f"announcement_{action}",
                target_user_id=announcement_id,
                details=details,
                ip_address=ip_address,
                conn=conn,
            )
        except Exception:
            pass
    except Exception as exc:
        logger.error(f"Failed to record announcement audit log: {exc}")
    finally:
        if close_after:
            conn.close()


def create_announcement(
    admin_id: str,
    text: str,
    severity: str = "info",
    start_time: Union[str, datetime] = None,
    end_time: Union[str, datetime] = None,
    link_url: Optional[str] = None,
    link_label: Optional[str] = None,
    is_active: bool = True,
    ip_address: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Creates a new scheduled announcement and records audit trail."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    cleaned = validate_and_sanitize_announcement_data(
        text=text,
        severity=severity,
        start_time=start_time,
        end_time=end_time,
        link_url=link_url,
        link_label=link_label,
        is_active=is_active,
    )

    announcement_id = f"ann_{uuid.uuid4().hex[:12]}"

    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO announcements (
                id, text, severity, start_time, end_time, link_url,
                link_label, is_active, created_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP,
                      CURRENT_TIMESTAMP)
            """,
            (
                announcement_id,
                cleaned["text"],
                cleaned["severity"],
                cleaned["start_time"],
                cleaned["end_time"],
                cleaned["link_url"],
                cleaned["link_label"],
                cleaned["is_active"],
                admin_id or "admin",
            ),
        )
        conn.commit()

        record_announcement_audit_log(
            announcement_id=announcement_id,
            admin_id=admin_id,
            action="create",
            details={
                "text": cleaned["text"],
                "severity": cleaned["severity"],
                "start_time": cleaned["start_time"],
                "end_time": cleaned["end_time"],
                "link_url": cleaned["link_url"],
                "link_label": cleaned["link_label"],
                "is_active": cleaned["is_active"],
            },
            ip_address=ip_address,
            conn=conn,
        )

        return get_announcement(announcement_id, conn=conn)
    finally:
        if close_after:
            conn.close()


def update_announcement(
    admin_id: str,
    announcement_id: str,
    text: Optional[str] = None,
    severity: Optional[str] = None,
    start_time: Optional[Union[str, datetime]] = None,
    end_time: Optional[Union[str, datetime]] = None,
    link_url: Optional[str] = None,
    link_label: Optional[str] = None,
    is_active: Optional[bool] = None,
    ip_address: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Updates an existing announcement and logs the change."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    try:
        existing = get_announcement(announcement_id, conn=conn)
        if not existing:
            return None

        new_text = text if text is not None else existing["text"]
        new_severity = severity if severity is not None else existing[
            "severity"
        ]
        new_start = start_time if start_time is not None else existing[
            "start_time"
        ]
        new_end = end_time if end_time is not None else existing["end_time"]
        new_url = link_url if link_url is not None else existing["link_url"]
        new_label = link_label if link_label is not None else existing[
            "link_label"
        ]
        if is_active is not None:
            new_active = is_active
        else:
            new_active = bool(existing["is_active"])

        cleaned = validate_and_sanitize_announcement_data(
            text=new_text,
            severity=new_severity,
            start_time=new_start,
            end_time=new_end,
            link_url=new_url,
            link_label=new_label,
            is_active=new_active,
        )

        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE announcements
            SET text = ?, severity = ?, start_time = ?, end_time = ?,
                link_url = ?, link_label = ?, is_active = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                cleaned["text"],
                cleaned["severity"],
                cleaned["start_time"],
                cleaned["end_time"],
                cleaned["link_url"],
                cleaned["link_label"],
                cleaned["is_active"],
                announcement_id,
            ),
        )
        conn.commit()

        record_announcement_audit_log(
            announcement_id=announcement_id,
            admin_id=admin_id,
            action="update",
            details={
                "previous": existing,
                "updated": cleaned,
            },
            ip_address=ip_address,
            conn=conn,
        )

        return get_announcement(announcement_id, conn=conn)
    finally:
        if close_after:
            conn.close()


def delete_announcement(
    admin_id: str,
    announcement_id: str,
    ip_address: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Deletes an announcement and associated dismissals; records audit."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    try:
        existing = get_announcement(announcement_id, conn=conn)
        if not existing:
            return False

        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM announcement_dismissals WHERE announcement_id = ?",
            (announcement_id,),
        )
        cursor.execute(
            "DELETE FROM announcements WHERE id = ?",
            (announcement_id,),
        )
        conn.commit()

        record_announcement_audit_log(
            announcement_id=announcement_id,
            admin_id=admin_id,
            action="delete",
            details={"deleted_announcement": existing},
            ip_address=ip_address,
            conn=conn,
        )
        return True
    finally:
        if close_after:
            conn.close()


def get_announcement(
    announcement_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Optional[Dict[str, Any]]:
    """Retrieves a single announcement by ID."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM announcements WHERE id = ?",
            (announcement_id,),
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        if close_after:
            conn.close()


def list_all_announcements(
    include_inactive: bool = True,
    conn: Optional[sqlite3.Connection] = None,
    include_archived: bool = False,
) -> List[Dict[str, Any]]:
    """Lists announcements for admin management."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        archive_cond = "" if include_archived else "archived_at IS NULL"
        if include_inactive:
            where = f"WHERE {archive_cond}" if archive_cond else ""
            cursor.execute(
                f"SELECT * FROM announcements {where} ORDER BY created_at DESC"
            )
        else:
            extra = f" AND {archive_cond}" if archive_cond else ""
            cursor.execute(
                f"SELECT * FROM announcements WHERE is_active = 1{extra} "
                "ORDER BY created_at DESC"
            )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        if close_after:
            conn.close()


def get_active_announcements(
    user_id: Optional[str] = None,
    session_dismissed_ids: Optional[List[str]] = None,
    now_dt: Optional[Union[str, datetime]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """
    Retrieves active announcements within time window not dismissed by user.
    """
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    if now_dt:
        current_dt = parse_datetime(now_dt)
    else:
        current_dt = datetime.now(timezone.utc)
    current_str = format_datetime_utc(current_dt)

    excluded_ids = set(session_dismissed_ids or [])

    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        if user_id:
            cursor.execute(
                "SELECT announcement_id FROM announcement_dismissals "
                "WHERE user_id = ?",
                (str(user_id),),
            )
            for row in cursor.fetchall():
                excluded_ids.add(row["announcement_id"])

        cursor.execute(
            """
            SELECT * FROM announcements
            WHERE is_active = 1
              AND archived_at IS NULL
              AND start_time <= ?
              AND end_time >= ?
            ORDER BY CASE WHEN severity = 'warning' THEN 1 ELSE 2 END ASC,
                     start_time ASC,
                     created_at DESC
            """,
            (current_str, current_str),
        )
        rows = cursor.fetchall()

        results = []
        for r in rows:
            ann_dict = dict(r)
            if ann_dict["id"] not in excluded_ids:
                results.append(ann_dict)

        return results
    finally:
        if close_after:
            conn.close()


def dismiss_announcement(
    announcement_id: str,
    user_id: Optional[str] = None,
    session: Optional[Any] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Records announcement dismissal for user and/or Flask session."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    if session is not None and isinstance(session, dict):
        dismissed = session.get("dismissed_announcements", [])
        if announcement_id not in dismissed:
            dismissed.append(announcement_id)
            session["dismissed_announcements"] = dismissed

    if user_id:
        try:
            dismissal_id = str(uuid.uuid4())
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR IGNORE INTO announcement_dismissals (
                    id, announcement_id, user_id, dismissed_at
                ) VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (dismissal_id, announcement_id, str(user_id)),
            )
            conn.commit()
        except Exception as exc:
            logger.error(
                f"Failed to record announcement dismissal in DB: {exc}"
            )
        finally:
            if close_after:
                conn.close()
    else:
        if close_after:
            conn.close()

    return True


def get_announcement_audit_logs(
    limit: int = 50,
    announcement_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Retrieves announcement audit logs ordered by creation time."""
    close_after = False
    if conn is None:
        conn = get_db_connection()
        close_after = True

    init_announcements_schema(conn)

    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        limit_val = max(1, min(limit, 500))
        if announcement_id:
            cursor.execute(
                """
                SELECT * FROM announcement_audit_logs
                WHERE announcement_id = ?
                ORDER BY created_at DESC, rowid DESC LIMIT ?
                """,
                (announcement_id, limit_val),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM announcement_audit_logs
                ORDER BY created_at DESC, rowid DESC LIMIT ?
                """,
                (limit_val,),
            )
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        if close_after:
            conn.close()


def get_active_announcements_for_request() -> List[Dict[str, Any]]:
    """Retrieves active announcements for current HTTP request context."""
    from flask import session as flask_session

    user_obj = flask_session.get("user") or {}
    u_id = flask_session.get("user_id") or user_obj.get("id")
    session_dismissals = flask_session.get("dismissed_announcements", [])

    return get_active_announcements(
        user_id=str(u_id) if u_id else None,
        session_dismissed_ids=session_dismissals,
    )
