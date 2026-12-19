"""Placement Season Rollover & Archival Service (#1139).

Provides safe end-of-season administration:
- Dry-run preview with exact record counts and pre-change JSON/CSV export.
- Non-destructive archival of expired drives, applications, calendar events,
  announcements, and deadline reminders older than a chosen cutoff date.
- Alumni marking (`account_status='alumni'`, `is_read_only=1`, `student_profiles.is_alumni=1`)
  for graduated batches up to a chosen graduation year.
- Full immutable audit trail (`season_rollover_audit_logs`) and time-bounded
  reversible undo via `season_rollovers`.
"""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone
import io
import json
import logging
import sqlite3
import uuid
from typing import Any, Dict, List, Optional, Tuple

from db.connection import get_connection, get_table_columns, table_exists
from utils.sql_safety import placeholder_list, require_allowlisted

logger = logging.getLogger(__name__)

DEFAULT_UNDO_WINDOW_DAYS = 14


class SeasonRolloverError(Exception):
    """Raised when season rollover parameters or state transitions are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RolloverUndoExpiredError(SeasonRolloverError):
    """Raised when attempting to undo a rollover past its reversible window."""

    def __init__(self, message: str):
        super().__init__(message, status_code=409)


def _utc_now(now_dt: Optional[datetime] = None) -> datetime:
    if now_dt is None:
        return datetime.now(timezone.utc)
    if now_dt.tzinfo is None:
        return now_dt.replace(tzinfo=timezone.utc)
    return now_dt.astimezone(timezone.utc)


def _parse_iso_date(raw_date: str) -> str:
    cleaned = (raw_date or "").strip()
    if not cleaned:
        raise SeasonRolloverError("Cutoff date is required in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(cleaned[:10]).isoformat()
    except ValueError as exc:
        raise SeasonRolloverError(
            f"Invalid cutoff date '{raw_date}'. Expected YYYY-MM-DD format."
        ) from exc


def _parse_batch_year(raw_year: Any) -> Optional[int]:
    if raw_year is None or str(raw_year).strip() == "":
        return None
    try:
        yr = int(str(raw_year).strip())
    except (ValueError, TypeError) as exc:
        raise SeasonRolloverError("Graduated batch year must be an integer (e.g. 2026).") from exc
    if yr < 1990 or yr > 2100:
        raise SeasonRolloverError("Graduated batch year must be between 1990 and 2100.")
    return yr


def _ensure_cols(cursor: sqlite3.Cursor, tbl: str, cols: List[Tuple[str, str]]) -> None:
    if not table_exists(cursor, tbl):
        return
    from utils.sql_safety import build_alter_add_column_sql

    existing = set(get_table_columns(cursor, tbl))
    for col_name, col_def in cols:
        if col_name not in existing:
            cursor.execute(build_alter_add_column_sql(tbl, col_name, col_def))


def ensure_season_rollover_schema(cursor: sqlite3.Cursor) -> None:
    """Idempotently creates rollover audit/snapshot tables and archive/alumni columns on ``cursor``."""
    archive_cols = [
        ("archived_at", "TEXT"),
        ("archived_season", "TEXT"),
        ("rollover_id", "TEXT"),
    ]
    for tbl in (
        "job_applications",
        "placement_applications",
        "drive_logistics_plans",
        "preparation_calendar_events",
        "announcements",
        "application_deadline_reminders",
    ):
        _ensure_cols(cursor, tbl, archive_cols)

    _ensure_cols(
        cursor,
        "users",
        [
            ("account_status", "TEXT NOT NULL DEFAULT 'active'"),
            ("is_read_only", "INTEGER NOT NULL DEFAULT 0"),
            ("graduated_batch_year", "INTEGER"),
            ("rollover_id", "TEXT"),
        ],
    )
    _ensure_cols(
        cursor,
        "student_profiles",
        [
            ("is_alumni", "INTEGER NOT NULL DEFAULT 0"),
            ("alumni_since", "TEXT"),
            ("rollover_id", "TEXT"),
        ],
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS season_rollovers (
            id TEXT PRIMARY KEY,
            season_label TEXT NOT NULL,
            cutoff_date TEXT NOT NULL,
            graduated_batch_year INTEGER,
            executed_by TEXT NOT NULL,
            executed_at TEXT NOT NULL,
            undo_expires_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'applied',
            counts_json TEXT NOT NULL,
            rollback_snapshot_json TEXT NOT NULL,
            export_payload_json TEXT NOT NULL,
            undone_by TEXT,
            undone_at TEXT
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_season_rollovers_status "
        "ON season_rollovers (status, executed_at DESC)"
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS season_rollover_audit_logs (
            id TEXT PRIMARY KEY,
            rollover_id TEXT,
            admin_id TEXT NOT NULL,
            action TEXT NOT NULL,
            season_label TEXT,
            cutoff_date TEXT,
            graduated_batch_year INTEGER,
            details TEXT,
            ip_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_rollover_audit_created "
        "ON season_rollover_audit_logs (created_at DESC)"
    )


def init_season_rollover_schema(
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[str] = None,
) -> None:
    """Idempotently creates rollover audit/snapshot tables and archive/alumni columns."""
    close_after = False
    if conn is None:
        conn = get_connection(db_path)
        close_after = True

    try:
        ensure_season_rollover_schema(conn.cursor())
        conn.commit()
    finally:
        if close_after:
            conn.close()


def _record_audit(
    cursor: sqlite3.Cursor,
    admin_id: str,
    action: str,
    rollover_id: Optional[str] = None,
    season_label: Optional[str] = None,
    cutoff_date: Optional[str] = None,
    graduated_batch_year: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> str:
    log_id = str(uuid.uuid4())
    cursor.execute(
        """
        INSERT INTO season_rollover_audit_logs (
            id, rollover_id, admin_id, action, season_label,
            cutoff_date, graduated_batch_year, details, ip_address
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            log_id,
            rollover_id,
            str(admin_id or "admin"),
            action,
            season_label,
            cutoff_date,
            graduated_batch_year,
            json.dumps(details or {}, sort_keys=True),
            ip_address,
        ),
    )
    return log_id


def _collect_rollover_candidates(
    cursor: sqlite3.Cursor,
    cutoff: str,
    batch_year: Optional[int],
) -> Dict[str, List[Dict[str, Any]]]:
    candidates: Dict[str, List[Dict[str, Any]]] = {
        "job_applications": [],
        "placement_applications": [],
        "drive_logistics_plans": [],
        "preparation_calendar_events": [],
        "announcements": [],
        "application_deadline_reminders": [],
        "alumni_profiles": [],
        "alumni_users": [],
    }

    if table_exists(cursor, "job_applications"):
        cursor.execute(
            """
            SELECT * FROM job_applications
            WHERE archived_at IS NULL
              AND COALESCE(NULLIF(deadline_date, ''), NULLIF(application_date, ''), substr(created_at, 1, 10)) < ?
            ORDER BY created_at ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["job_applications"] = [dict(r) for r in cursor.fetchall()]

    if table_exists(cursor, "placement_applications"):
        cursor.execute(
            """
            SELECT * FROM placement_applications
            WHERE archived_at IS NULL
              AND COALESCE(NULLIF(deadline, ''), substr(created_at, 1, 10)) < ?
            ORDER BY created_at ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["placement_applications"] = [dict(r) for r in cursor.fetchall()]

    if table_exists(cursor, "drive_logistics_plans"):
        cursor.execute(
            """
            SELECT * FROM drive_logistics_plans
            WHERE archived_at IS NULL AND drive_date < ?
            ORDER BY drive_date ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["drive_logistics_plans"] = [dict(r) for r in cursor.fetchall()]

    if table_exists(cursor, "preparation_calendar_events"):
        cursor.execute(
            """
            SELECT * FROM preparation_calendar_events
            WHERE archived_at IS NULL AND event_date < ?
            ORDER BY event_date ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["preparation_calendar_events"] = [dict(r) for r in cursor.fetchall()]

    if table_exists(cursor, "announcements"):
        cursor.execute(
            """
            SELECT * FROM announcements
            WHERE archived_at IS NULL AND substr(end_time, 1, 10) < ?
            ORDER BY end_time ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["announcements"] = [dict(r) for r in cursor.fetchall()]

    if table_exists(cursor, "application_deadline_reminders"):
        cursor.execute(
            """
            SELECT * FROM application_deadline_reminders
            WHERE archived_at IS NULL AND deadline_date < ?
            ORDER BY deadline_date ASC, id ASC
            """,
            (cutoff,),
        )
        candidates["application_deadline_reminders"] = [dict(r) for r in cursor.fetchall()]

    if batch_year is not None:
        matched_user_ids: List[str] = []
        if table_exists(cursor, "student_profiles"):
            cursor.execute(
                """
                SELECT student_id, full_name, email, department, grad_year, college, is_alumni, alumni_since, rollover_id
                FROM student_profiles
                WHERE COALESCE(is_alumni, 0) = 0
                  AND grad_year IS NOT NULL
                  AND grad_year <= ?
                ORDER BY grad_year ASC, student_id ASC
                """,
                (batch_year,),
            )
            profiles = [dict(r) for r in cursor.fetchall()]
            candidates["alumni_profiles"] = profiles
            matched_user_ids = [str(p["student_id"]) for p in profiles if p.get("student_id")]

        if table_exists(cursor, "users"):
            user_cols = set(get_table_columns(cursor, "users"))
            role_expr = "COALESCE(LOWER(role), 'student')" if "role" in user_cols else "'student'"
            selected_users: Dict[str, Dict[str, Any]] = {}

            from utils.sql_safety import placeholder_list

            if matched_user_ids:
                placeholders = placeholder_list(len(matched_user_ids))
                cursor.execute(
                    "SELECT id, name, email, account_status, is_read_only, graduated_batch_year, rollover_id, "
                    + role_expr
                    + " AS user_role FROM users WHERE id IN ("
                    + placeholders
                    + ") AND COALESCE(is_read_only, 0) = 0 AND "
                    + role_expr
                    + " != 'admin'",
                    matched_user_ids,
                )
                for row in cursor.fetchall():
                    d = dict(row)
                    selected_users[str(d["id"])] = d

            # Also match any users already carrying graduated_batch_year <= batch_year
            cursor.execute(
                "SELECT id, name, email, account_status, is_read_only, graduated_batch_year, rollover_id, "
                + role_expr
                + " AS user_role FROM users WHERE graduated_batch_year IS NOT NULL "
                "AND graduated_batch_year <= ? AND COALESCE(is_read_only, 0) = 0 AND "
                + role_expr
                + " != 'admin'",
                (batch_year,),
            )
            for row in cursor.fetchall():
                d = dict(row)
                selected_users.setdefault(str(d["id"]), d)

            candidates["alumni_users"] = list(selected_users.values())

    return candidates


def _summarize_counts(candidates: Dict[str, List[Dict[str, Any]]]) -> Dict[str, int]:
    apps = len(candidates["job_applications"]) + len(candidates["placement_applications"])
    drives = len(candidates["drive_logistics_plans"])
    cal_events = len(candidates["preparation_calendar_events"])
    announcements = len(candidates["announcements"])
    reminders = len(candidates["application_deadline_reminders"])
    alumni_profiles = len(candidates["alumni_profiles"])
    alumni_users = len(candidates["alumni_users"])
    total_archived = apps + drives + cal_events + announcements + reminders
    return {
        "applications": apps,
        "job_applications": len(candidates["job_applications"]),
        "placement_applications": len(candidates["placement_applications"]),
        "drives": drives,
        "calendar_events": cal_events,
        "announcements": announcements,
        "reminders": reminders,
        "alumni_profiles": alumni_profiles,
        "alumni_users": alumni_users,
        "total_archived_records": total_archived,
    }


def preview_season_rollover(
    cutoff_date: str,
    graduated_batch_year: Optional[Any] = None,
    season_label: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Computes an exact dry-run preview of a season rollover without mutating any data."""
    cutoff = _parse_iso_date(cutoff_date)
    batch_year = _parse_batch_year(graduated_batch_year)
    label = (season_label or f"Season ending {cutoff}").strip()

    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()
        candidates = _collect_rollover_candidates(cursor, cutoff, batch_year)
        counts = _summarize_counts(candidates)

    return {
        "dry_run": True,
        "season_label": label,
        "cutoff_date": cutoff,
        "graduated_batch_year": batch_year,
        "counts": counts,
        "records": candidates,
    }


def _escape_csv_cell(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    if s and s.lstrip() and s.lstrip()[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s


def export_rollover_data(
    cutoff_date: Optional[str] = None,
    graduated_batch_year: Optional[Any] = None,
    season_label: Optional[str] = None,
    rollover_id: Optional[str] = None,
    fmt: str = "json",
    admin_id: str = "admin",
    ip_address: Optional[str] = None,
    record_audit: bool = True,
    db_path: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Exports previewed or archived rollover records as JSON or CSV."""
    clean_fmt = (fmt or "json").strip().lower()
    if clean_fmt not in ("json", "csv"):
        raise SeasonRolloverError("Export format must be 'json' or 'csv'.")

    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()

        if rollover_id:
            cursor.execute("SELECT * FROM season_rollovers WHERE id = ?", (rollover_id.strip(),))
            row = cursor.fetchone()
            if not row:
                raise SeasonRolloverError(f"Rollover '{rollover_id}' not found.", status_code=404)
            payload = json.loads(row["export_payload_json"])
            resolved_label = row["season_label"]
            resolved_cutoff = row["cutoff_date"]
            resolved_batch = row["graduated_batch_year"]
            audit_action = "export_archive"
        else:
            cutoff = _parse_iso_date(cutoff_date or "")
            batch_year = _parse_batch_year(graduated_batch_year)
            resolved_label = (season_label or f"Season ending {cutoff}").strip()
            resolved_cutoff = cutoff
            resolved_batch = batch_year
            candidates = _collect_rollover_candidates(cursor, cutoff, batch_year)
            payload = {
                "season_label": resolved_label,
                "cutoff_date": cutoff,
                "graduated_batch_year": batch_year,
                "counts": _summarize_counts(candidates),
                "records": candidates,
            }
            audit_action = "export_preview"

        if record_audit:
            _record_audit(
                cursor,
                admin_id=admin_id,
                action=audit_action,
                rollover_id=rollover_id,
                season_label=resolved_label,
                cutoff_date=resolved_cutoff,
                graduated_batch_year=resolved_batch,
                details={"format": clean_fmt, "counts": payload.get("counts", {})},
                ip_address=ip_address,
            )
            conn.commit()

    safe_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in resolved_label)
    if clean_fmt == "json":
        return (
            json.dumps(payload, indent=2, default=str) + "\n",
            "application/json; charset=utf-8",
            f"season-rollover-{safe_slug}.json",
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["category", "record_id", "title_or_company", "date_or_batch", "status_or_detail"])
    records = payload.get("records", {})
    for cat, items in records.items():
        for item in items:
            rec_id = item.get("id") or item.get("student_id") or ""
            title = (
                item.get("company_name")
                or item.get("company")
                or item.get("text")
                or item.get("title")
                or item.get("full_name")
                or item.get("name")
                or ""
            )
            dt_val = (
                item.get("deadline_date")
                or item.get("deadline")
                or item.get("drive_date")
                or item.get("event_date")
                or item.get("end_time")
                or item.get("grad_year")
                or item.get("graduated_batch_year")
                or ""
            )
            detail = (
                item.get("status")
                or item.get("urgency_level")
                or item.get("email")
                or item.get("severity")
                or ""
            )
            writer.writerow(
                [
                    _escape_csv_cell(cat),
                    _escape_csv_cell(rec_id),
                    _escape_csv_cell(title),
                    _escape_csv_cell(dt_val),
                    _escape_csv_cell(detail),
                ]
            )
    return buf.getvalue(), "text/csv; charset=utf-8", f"season-rollover-{safe_slug}.csv"


def apply_season_rollover(
    admin_id: str,
    cutoff_date: str,
    graduated_batch_year: Optional[Any] = None,
    season_label: Optional[str] = None,
    undo_window_days: int = DEFAULT_UNDO_WINDOW_DAYS,
    ip_address: Optional[str] = None,
    now_dt: Optional[datetime] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Archives eligible records, marks graduated batches as read-only alumni, and saves undo snapshot."""
    cutoff = _parse_iso_date(cutoff_date)
    batch_year = _parse_batch_year(graduated_batch_year)
    label = (season_label or f"Season ending {cutoff}").strip()
    try:
        window_days = max(1, int(undo_window_days))
    except (ValueError, TypeError) as exc:
        raise SeasonRolloverError("undo_window_days must be a positive integer.") from exc

    now_utc = _utc_now(now_dt)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    undo_expires_iso = (now_utc + timedelta(days=window_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rollover_id = f"rollover-{uuid.uuid4().hex[:12]}"

    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()

        candidates = _collect_rollover_candidates(cursor, cutoff, batch_year)
        counts = _summarize_counts(candidates)

        rollback_snapshot = {
            "job_application_ids": [str(r["id"]) for r in candidates["job_applications"]],
            "placement_application_ids": [str(r["id"]) for r in candidates["placement_applications"]],
            "drive_logistics_plan_ids": [str(r["id"]) for r in candidates["drive_logistics_plans"]],
            "calendar_event_ids": [str(r["id"]) for r in candidates["preparation_calendar_events"]],
            "announcements": [
                {"id": str(r["id"]), "is_active": int(r.get("is_active", 1))}
                for r in candidates["announcements"]
            ],
            "reminder_ids": [str(r["id"]) for r in candidates["application_deadline_reminders"]],
            "alumni_profiles": [
                {
                    "student_id": str(r["student_id"]),
                    "is_alumni": int(r.get("is_alumni") or 0),
                    "alumni_since": r.get("alumni_since"),
                    "rollover_id": r.get("rollover_id"),
                }
                for r in candidates["alumni_profiles"]
            ],
            "alumni_users": [
                {
                    "id": str(r["id"]),
                    "account_status": r.get("account_status") or "active",
                    "is_read_only": int(r.get("is_read_only") or 0),
                    "graduated_batch_year": r.get("graduated_batch_year"),
                    "rollover_id": r.get("rollover_id"),
                }
                for r in candidates["alumni_users"]
            ],
        }

        export_payload = {
            "rollover_id": rollover_id,
            "season_label": label,
            "cutoff_date": cutoff,
            "graduated_batch_year": batch_year,
            "exported_at": now_iso,
            "counts": counts,
            "records": candidates,
        }

        from utils.sql_safety import placeholder_list, require_allowlisted

        rollover_archive_tables = {
            "job_applications",
            "placement_applications",
            "drive_logistics_plans",
            "preparation_calendar_events",
            "application_deadline_reminders",
        }

        def _archive_ids(tbl: str, ids: List[str]) -> None:
            if not ids or not table_exists(cursor, tbl):
                return
            valid_tbl = require_allowlisted(tbl, rollover_archive_tables, kind="table")
            ph = placeholder_list(len(ids))
            cursor.execute(
                "UPDATE " + valid_tbl + " SET archived_at = ?, archived_season = ?, rollover_id = ? "
                "WHERE id IN (" + ph + ") AND archived_at IS NULL",
                [now_iso, label, rollover_id, *ids],
            )

        _archive_ids("job_applications", rollback_snapshot["job_application_ids"])
        _archive_ids("placement_applications", rollback_snapshot["placement_application_ids"])
        _archive_ids("drive_logistics_plans", rollback_snapshot["drive_logistics_plan_ids"])
        _archive_ids("preparation_calendar_events", rollback_snapshot["calendar_event_ids"])
        _archive_ids("application_deadline_reminders", rollback_snapshot["reminder_ids"])

        ann_ids = [a["id"] for a in rollback_snapshot["announcements"]]
        if ann_ids and table_exists(cursor, "announcements"):
            ph = placeholder_list(len(ann_ids))
            cursor.execute(
                "UPDATE announcements SET archived_at = ?, archived_season = ?, rollover_id = ?, "
                "is_active = 0 WHERE id IN (" + ph + ") AND archived_at IS NULL",
                [now_iso, label, rollover_id, *ann_ids],
            )

        prof_ids = [p["student_id"] for p in rollback_snapshot["alumni_profiles"]]
        if prof_ids and table_exists(cursor, "student_profiles"):
            ph = placeholder_list(len(prof_ids))
            cursor.execute(
                "UPDATE student_profiles SET is_alumni = 1, alumni_since = ?, rollover_id = ? "
                "WHERE student_id IN (" + ph + ")",
                [now_iso, rollover_id, *prof_ids],
            )

        usr_ids = [u["id"] for u in rollback_snapshot["alumni_users"]]
        if usr_ids and table_exists(cursor, "users"):
            ph = placeholder_list(len(usr_ids))
            cursor.execute(
                "UPDATE users SET account_status = 'alumni', is_read_only = 1, "
                "graduated_batch_year = COALESCE(graduated_batch_year, ?), rollover_id = ? "
                "WHERE id IN (" + ph + ")",
                [batch_year, rollover_id, *usr_ids],
            )

        cursor.execute(
            """
            INSERT INTO season_rollovers (
                id, season_label, cutoff_date, graduated_batch_year,
                executed_by, executed_at, undo_expires_at, status,
                counts_json, rollback_snapshot_json, export_payload_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'applied', ?, ?, ?)
            """,
            (
                rollover_id,
                label,
                cutoff,
                batch_year,
                str(admin_id or "admin"),
                now_iso,
                undo_expires_iso,
                json.dumps(counts, sort_keys=True),
                json.dumps(rollback_snapshot, sort_keys=True),
                json.dumps(export_payload, default=str),
            ),
        )

        _record_audit(
            cursor,
            admin_id=admin_id,
            action="apply",
            rollover_id=rollover_id,
            season_label=label,
            cutoff_date=cutoff,
            graduated_batch_year=batch_year,
            details={"counts": counts, "undo_expires_at": undo_expires_iso},
            ip_address=ip_address,
        )
        conn.commit()

    return {
        "rollover_id": rollover_id,
        "status": "applied",
        "season_label": label,
        "cutoff_date": cutoff,
        "graduated_batch_year": batch_year,
        "executed_at": now_iso,
        "undo_expires_at": undo_expires_iso,
        "counts": counts,
    }


def undo_season_rollover(
    rollover_id: str,
    admin_id: str,
    ip_address: Optional[str] = None,
    now_dt: Optional[datetime] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Reverts a season rollover if still within its reversible undo window."""
    rid = (rollover_id or "").strip()
    if not rid:
        raise SeasonRolloverError("rollover_id is required.")

    now_utc = _utc_now(now_dt)
    now_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM season_rollovers WHERE id = ?", (rid,))
        row = cursor.fetchone()
        if not row:
            raise SeasonRolloverError(f"Rollover '{rid}' not found.", status_code=404)

        if row["status"] != "applied":
            raise SeasonRolloverError(
                f"Rollover '{rid}' cannot be undone (current status: {row['status']}).",
                status_code=409,
            )

        expires_raw = str(row["undo_expires_at"]).replace("Z", "+00:00")
        expires_dt = datetime.fromisoformat(expires_raw).astimezone(timezone.utc)
        if now_utc > expires_dt:
            raise RolloverUndoExpiredError(
                f"Undo window for rollover '{rid}' expired at {row['undo_expires_at']}."
            )

        snapshot = json.loads(row["rollback_snapshot_json"])

        _unarchive_allowlist = (
            "job_applications",
            "placement_applications",
            "drive_logistics_plans",
            "preparation_calendar_events",
            "application_deadline_reminders",
        )

        def _unarchive_ids(tbl: str, ids: List[str]) -> None:
            safe_tbl = require_allowlisted(tbl, _unarchive_allowlist, kind="table")
            if not ids or not table_exists(cursor, safe_tbl):
                return
            ph = placeholder_list(len(ids))
            sql = (
                "UPDATE "
                + safe_tbl
                + " SET archived_at = NULL, archived_season = NULL, rollover_id = NULL "
                + "WHERE id IN ("
                + ph
                + ") AND rollover_id = ?"
            )
            cursor.execute(sql, [*ids, rid])

        _unarchive_ids("job_applications", snapshot.get("job_application_ids", []))
        _unarchive_ids("placement_applications", snapshot.get("placement_application_ids", []))
        _unarchive_ids("drive_logistics_plans", snapshot.get("drive_logistics_plan_ids", []))
        _unarchive_ids("preparation_calendar_events", snapshot.get("calendar_event_ids", []))
        _unarchive_ids("application_deadline_reminders", snapshot.get("reminder_ids", []))

        if table_exists(cursor, "announcements"):
            for ann in snapshot.get("announcements", []):
                cursor.execute(
                    "UPDATE announcements SET archived_at = NULL, archived_season = NULL, "
                    "rollover_id = NULL, is_active = ? WHERE id = ? AND rollover_id = ?",
                    (int(ann.get("is_active", 1)), ann["id"], rid),
                )

        if table_exists(cursor, "student_profiles"):
            for prof in snapshot.get("alumni_profiles", []):
                cursor.execute(
                    "UPDATE student_profiles SET is_alumni = ?, alumni_since = ?, rollover_id = ? "
                    "WHERE student_id = ? AND rollover_id = ?",
                    (
                        int(prof.get("is_alumni", 0)),
                        prof.get("alumni_since"),
                        prof.get("rollover_id"),
                        prof["student_id"],
                        rid,
                    ),
                )

        if table_exists(cursor, "users"):
            for usr in snapshot.get("alumni_users", []):
                cursor.execute(
                    "UPDATE users SET account_status = ?, is_read_only = ?, "
                    "graduated_batch_year = ?, rollover_id = ? WHERE id = ? AND rollover_id = ?",
                    (
                        usr.get("account_status") or "active",
                        int(usr.get("is_read_only", 0)),
                        usr.get("graduated_batch_year"),
                        usr.get("rollover_id"),
                        usr["id"],
                        rid,
                    ),
                )

        cursor.execute(
            "UPDATE season_rollovers SET status = 'undone', undone_by = ?, undone_at = ? WHERE id = ?",
            (str(admin_id or "admin"), now_iso, rid),
        )
        _record_audit(
            cursor,
            admin_id=admin_id,
            action="undo",
            rollover_id=rid,
            season_label=row["season_label"],
            cutoff_date=row["cutoff_date"],
            graduated_batch_year=row["graduated_batch_year"],
            details={"counts": json.loads(row["counts_json"])},
            ip_address=ip_address,
        )
        conn.commit()

    return {
        "rollover_id": rid,
        "status": "undone",
        "undone_at": now_iso,
        "restored_counts": json.loads(row["counts_json"]),
    }


def list_season_rollovers(
    limit: int = 25,
    now_dt: Optional[datetime] = None,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lists executed rollovers with undo-window eligibility metadata."""
    now_utc = _utc_now(now_dt)
    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, season_label, cutoff_date, graduated_batch_year, executed_by,
                   executed_at, undo_expires_at, status, counts_json, undone_by, undone_at
            FROM season_rollovers
            ORDER BY executed_at DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        )
        items: List[Dict[str, Any]] = []
        for row in cursor.fetchall():
            d = dict(row)
            d["counts"] = json.loads(d.pop("counts_json", "{}"))
            expires_dt = datetime.fromisoformat(
                str(d["undo_expires_at"]).replace("Z", "+00:00")
            ).astimezone(timezone.utc)
            d["can_undo"] = d["status"] == "applied" and now_utc <= expires_dt
            items.append(d)
        return items


def list_rollover_audit_logs(
    limit: int = 50,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Returns chronological admin audit logs for season rollovers."""
    with get_connection(db_path) as conn:
        init_season_rollover_schema(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, rollover_id, admin_id, action, season_label, cutoff_date,
                   graduated_batch_year, details, ip_address, created_at
            FROM season_rollover_audit_logs
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        )
        results: List[Dict[str, Any]] = []
        for row in cursor.fetchall():
            d = dict(row)
            try:
                d["details"] = json.loads(d["details"]) if d.get("details") else {}
            except (TypeError, ValueError):
                pass
            results.append(d)
        return results


def is_user_read_only(user_id: Optional[str], db_path: Optional[str] = None) -> bool:
    """Returns True if an authenticated user has been marked read-only alumni."""
    uid = (user_id or "").strip()
    if not uid or uid in ("default_student", "demo_visitor"):
        return False
    try:
        with get_connection(db_path) as conn:
            cursor = conn.cursor()
            if not table_exists(cursor, "users"):
                return False
            cols = set(get_table_columns(cursor, "users"))
            if "is_read_only" not in cols and "account_status" not in cols:
                return False
            cursor.execute(
                "SELECT account_status, is_read_only FROM users WHERE id = ?",
                (uid,),
            )
            row = cursor.fetchone()
            if not row:
                return False
            return bool(row["is_read_only"]) or str(row["account_status"] or "").lower() == "alumni"
    except Exception:
        return False
