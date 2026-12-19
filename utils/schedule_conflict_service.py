"""
Tracker & Calendar Schedule Overlap and Gap Conflict Service (#1221)
======================================================================
Detects overlapping events and tightly spaced events (< configurable buffer,
default 60 minutes) across scheduled interviews, assessments, drives, and
calendar activities using normalized UTC timestamps.

Supports acknowledging specific conflicts per student so they remain hidden.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_CONFLICT_GAP_MINUTES = 60
DEFAULT_EVENT_DURATION_MINUTES = 60
MIN_GAP_MINUTES = 0
MAX_GAP_MINUTES = 480

CONFLICT_ELIGIBLE_CALENDAR_TYPES = frozenset({"interview", "assessment", "drive", "deadline"})
CONFLICT_ELIGIBLE_TRACKER_STATUSES = frozenset({"assessment", "interview", "selected"})

_OFFSET_RE = re.compile(r"^([+-])(\d{2}):?(\d{2})$")


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def _table_columns(conn: sqlite3.Connection, table_name: str) -> Set[str]:
    from utils.sql_safety import build_pragma_table_info_sql

    cursor = conn.cursor()
    cursor.execute(build_pragma_table_info_sql(table_name))
    return {str(row[1]) for row in cursor.fetchall()}


def ensure_conflict_tables(conn: sqlite3.Connection) -> None:
    """Ensure conflict acknowledgement table and UTC window columns exist if tables are present."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS schedule_conflict_acknowledgements (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            conflict_key TEXT NOT NULL,
            event_a_key TEXT NOT NULL DEFAULT '',
            event_b_key TEXT NOT NULL DEFAULT '',
            acknowledged_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, conflict_key)
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_conflict_ack_student "
        "ON schedule_conflict_acknowledgements(student_id)"
    )

    if _table_exists(conn, "preparation_calendar_events"):
        cal_cols = _table_columns(conn, "preparation_calendar_events")
        if "start_at_utc" not in cal_cols:
            cursor.execute("ALTER TABLE preparation_calendar_events ADD COLUMN start_at_utc TEXT")
        if "end_at_utc" not in cal_cols:
            cursor.execute("ALTER TABLE preparation_calendar_events ADD COLUMN end_at_utc TEXT")
        if "duration_minutes" not in cal_cols:
            cursor.execute(
                "ALTER TABLE preparation_calendar_events ADD COLUMN duration_minutes INTEGER DEFAULT 60"
            )
        if "source_timezone" not in cal_cols:
            cursor.execute(
                "ALTER TABLE preparation_calendar_events ADD COLUMN source_timezone TEXT DEFAULT 'UTC'"
            )

    if _table_exists(conn, "job_applications"):
        app_cols = _table_columns(conn, "job_applications")
        if "scheduled_at_utc" not in app_cols:
            cursor.execute("ALTER TABLE job_applications ADD COLUMN scheduled_at_utc TEXT")
        if "duration_minutes" not in app_cols:
            cursor.execute("ALTER TABLE job_applications ADD COLUMN duration_minutes INTEGER DEFAULT 60")

    conn.commit()


def clamp_gap_minutes(raw_gap: Any, default: int = DEFAULT_CONFLICT_GAP_MINUTES) -> int:
    try:
        val = int(raw_gap)
    except (TypeError, ValueError):
        return default
    return max(MIN_GAP_MINUTES, min(MAX_GAP_MINUTES, val))


def resolve_timezone(tz_name: Optional[str]) -> tzinfo:
    """Resolve UTC, ISO fixed offsets (+05:30 / -04:00), or IANA zone names cleanly."""
    cleaned = (tz_name or "UTC").strip()
    if not cleaned or cleaned.upper() in ("UTC", "Z", "GMT"):
        return timezone.utc

    match = _OFFSET_RE.match(cleaned)
    if match:
        sign = 1 if match.group(1) == "+" else -1
        hours = int(match.group(2))
        minutes = int(match.group(3))
        if hours <= 14 and minutes < 60:
            return timezone(timedelta(minutes=sign * (hours * 60 + minutes)))

    try:
        return ZoneInfo(cleaned)
    except ZoneInfoNotFoundError:
        return timezone.utc


def parse_timestamp_to_utc(
    raw_value: Optional[str],
    default_tz: Optional[str] = "UTC",
) -> Optional[datetime]:
    """
    Parse an ISO datetime string (with Z, offset, or naive with `default_tz`) into
    a timezone-aware UTC datetime. Date-only strings without a time component return None.
    """
    cleaned = (raw_value or "").strip()
    if not cleaned:
        return None

    # Ignore pure YYYY-MM-DD dates with no clock time so date-only deadlines don't collide on midnight
    if len(cleaned) <= 10 and "T" not in cleaned and " " not in cleaned:
        return None

    iso_candidate = cleaned.replace(" ", "T")
    if iso_candidate.endswith("Z"):
        iso_candidate = iso_candidate[:-1] + "+00:00"

    try:
        dt = datetime.fromisoformat(iso_candidate)
    except ValueError:
        return None

    if dt.tzinfo is None:
        tz = resolve_timezone(default_tz)
        dt = dt.replace(tzinfo=tz)

    return dt.astimezone(timezone.utc)


def compute_utc_window(
    *,
    event_date: Optional[str],
    event_time: Optional[str],
    duration_minutes: int = DEFAULT_EVENT_DURATION_MINUTES,
    source_timezone: Optional[str] = "UTC",
) -> Tuple[Optional[str], Optional[str]]:
    """
    Compute `(start_at_utc_iso, end_at_utc_iso)` strings for storage when a date and
    clock time (with optional timezone or embedded offset) are provided.
    """
    d_clean = (event_date or "").strip()
    t_clean = (event_time or "").strip()
    if not d_clean:
        return (None, None)

    # Allow full ISO timestamp directly inside event_date
    if "T" in d_clean or (len(d_clean) > 10 and ":" in d_clean):
        start_dt = parse_timestamp_to_utc(d_clean, default_tz=source_timezone)
    elif t_clean:
        # Handle HH:MM or HH:MM:SS optionally with trailing offset/Z
        combined = f"{d_clean[:10]}T{t_clean}"
        start_dt = parse_timestamp_to_utc(combined, default_tz=source_timezone)
    else:
        return (None, None)

    if start_dt is None:
        return (None, None)

    dur = max(15, min(720, int(duration_minutes or DEFAULT_EVENT_DURATION_MINUTES)))
    end_dt = start_dt + timedelta(minutes=dur)
    return (
        start_dt.isoformat().replace("+00:00", "Z"),
        end_dt.isoformat().replace("+00:00", "Z"),
    )


def _format_conflict_key(item_a_key: str, item_b_key: str, start_a: datetime, start_b: datetime) -> str:
    pair = sorted([(item_a_key, start_a.isoformat()), (item_b_key, start_b.isoformat())])
    raw = f"{pair[0][0]}@{pair[0][1]}||{pair[1][0]}@{pair[1][1]}"
    return f"cnf_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def detect_schedule_conflicts(
    events: List[Dict[str, Any]],
    *,
    min_gap_minutes: int = DEFAULT_CONFLICT_GAP_MINUTES,
    acknowledged_keys: Optional[Set[str]] = None,
    include_acknowledged: bool = False,
) -> List[Dict[str, Any]]:
    """
    Pure detector comparing normalized UTC event windows `(start_utc, end_utc)`.
    Flags direct overlaps (`B.start < A.end`) and insufficient gaps (`gap < min_gap_minutes`).
    """
    gap_threshold = clamp_gap_minutes(min_gap_minutes)
    ack_set = set(acknowledged_keys or set())

    parsed: List[Dict[str, Any]] = []
    for ev in events:
        s_dt = ev.get("start_utc")
        e_dt = ev.get("end_utc")
        if isinstance(s_dt, str):
            s_dt = parse_timestamp_to_utc(s_dt)
        if isinstance(e_dt, str):
            e_dt = parse_timestamp_to_utc(e_dt)
        if not isinstance(s_dt, datetime):
            continue
        if s_dt.tzinfo is None:
            s_dt = s_dt.replace(tzinfo=timezone.utc)
        else:
            s_dt = s_dt.astimezone(timezone.utc)

        if not isinstance(e_dt, datetime):
            dur = max(15, int(ev.get("duration_minutes") or DEFAULT_EVENT_DURATION_MINUTES))
            e_dt = s_dt + timedelta(minutes=dur)
        elif e_dt.tzinfo is None:
            e_dt = e_dt.replace(tzinfo=timezone.utc)
        else:
            e_dt = e_dt.astimezone(timezone.utc)

        if e_dt < s_dt:
            e_dt = s_dt

        parsed.append({**ev, "start_utc": s_dt, "end_utc": e_dt})

    parsed.sort(key=lambda item: (item["start_utc"], item["end_utc"], str(item.get("item_key", ""))))

    conflicts: List[Dict[str, Any]] = []
    for i in range(len(parsed)):
        a = parsed[i]
        for j in range(i + 1, len(parsed)):
            b = parsed[j]
            # Events are sorted by start_utc; if b starts at least gap_threshold after a.end,
            # no subsequent event k > j can be within gap_threshold of a.end either.
            gap_seconds = (b["start_utc"] - a["end_utc"]).total_seconds()
            if gap_seconds >= gap_threshold * 60:
                break

            conflict_key = _format_conflict_key(
                str(a.get("item_key") or ""),
                str(b.get("item_key") or ""),
                a["start_utc"],
                b["start_utc"],
            )
            is_ack = conflict_key in ack_set
            if is_ack and not include_acknowledged:
                continue

            if b["start_utc"] < a["end_utc"]:
                overlap_end = min(a["end_utc"], b["end_utc"])
                overlap_mins = max(1, int((overlap_end - b["start_utc"]).total_seconds() // 60))
                conflict_type = "overlap"
                gap_mins = 0
                reason = f"Overlaps by {overlap_mins} min"
            else:
                overlap_mins = 0
                gap_mins = max(0, int(gap_seconds // 60))
                conflict_type = "too_close"
                reason = f"Only {gap_mins} min gap (below {gap_threshold} min buffer)"

            conflicts.append(
                {
                    "conflict_key": conflict_key,
                    "conflict_type": conflict_type,
                    "overlap_minutes": overlap_mins,
                    "gap_minutes": gap_mins,
                    "min_gap_minutes": gap_threshold,
                    "acknowledged": is_ack,
                    "reason": reason,
                    "summary": f"{a['title']} & {b['title']}: {reason}",
                    "event_a": {
                        "item_key": a["item_key"],
                        "source": a["source"],
                        "title": a["title"],
                        "category": a["category"],
                        "url": a["url"],
                        "start_utc_iso": a["start_utc"].isoformat().replace("+00:00", "Z"),
                        "end_utc_iso": a["end_utc"].isoformat().replace("+00:00", "Z"),
                    },
                    "event_b": {
                        "item_key": b["item_key"],
                        "source": b["source"],
                        "title": b["title"],
                        "category": b["category"],
                        "url": b["url"],
                        "start_utc_iso": b["start_utc"].isoformat().replace("+00:00", "Z"),
                        "end_utc_iso": b["end_utc"].isoformat().replace("+00:00", "Z"),
                    },
                }
            )

    return conflicts


def _load_student_events(student_id: str, conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Collect scheduled calendar events and tracker interviews/assessments/drives in UTC."""
    events: List[Dict[str, Any]] = []
    cursor = conn.cursor()

    if _table_exists(conn, "preparation_calendar_events"):
        cols = _table_columns(conn, "preparation_calendar_events")
        has_utc_cols = {"start_at_utc", "end_at_utc", "duration_minutes", "source_timezone"}.issubset(cols)
        select_sql = (
            "SELECT id, title, event_type, event_date, event_time, company_name, completed"
            + (", start_at_utc, end_at_utc, duration_minutes, source_timezone" if has_utc_cols else "")
            + " FROM preparation_calendar_events WHERE student_id = ? AND completed = 0"
        )
        for row in cursor.execute(select_sql, (student_id,)).fetchall():
            evt_id = str(row[0])
            title = str(row[1] or "Scheduled Activity").strip()
            evt_type = str(row[2] or "preparation").strip().lower()
            evt_date = str(row[3] or "").strip()
            evt_time = str(row[4] or "").strip() if row[4] else ""
            company = str(row[5] or "").strip() if row[5] else ""
            if evt_type not in CONFLICT_ELIGIBLE_CALENDAR_TYPES:
                continue

            start_utc: Optional[datetime] = None
            end_utc: Optional[datetime] = None
            dur = DEFAULT_EVENT_DURATION_MINUTES
            src_tz = "UTC"
            if has_utc_cols:
                raw_start_utc = row[7]
                raw_end_utc = row[8]
                dur = int(row[9] or DEFAULT_EVENT_DURATION_MINUTES)
                src_tz = str(row[10] or "UTC")
                start_utc = parse_timestamp_to_utc(raw_start_utc, default_tz="UTC")
                end_utc = parse_timestamp_to_utc(raw_end_utc, default_tz="UTC")

            if start_utc is None:
                start_iso, end_iso = compute_utc_window(
                    event_date=evt_date,
                    event_time=evt_time,
                    duration_minutes=dur,
                    source_timezone=src_tz,
                )
                start_utc = parse_timestamp_to_utc(start_iso)
                end_utc = parse_timestamp_to_utc(end_iso)

            if start_utc is None:
                continue

            label = f"{title} ({company})" if company and company.lower() not in title.lower() else title
            month_param = start_utc.strftime("%Y-%m")
            events.append(
                {
                    "item_key": f"calendar:{evt_id}",
                    "source": "calendar",
                    "title": label,
                    "category": evt_type,
                    "url": f"/calendar?month={month_param}#cal-evt-{evt_id}",
                    "start_utc": start_utc,
                    "end_utc": end_utc or (start_utc + timedelta(minutes=dur)),
                    "duration_minutes": dur,
                }
            )

    if _table_exists(conn, "job_applications"):
        cols = _table_columns(conn, "job_applications")
        has_sched_cols = {"scheduled_at_utc", "duration_minutes"}.issubset(cols)
        select_sql = (
            "SELECT id, company_name, role_title, status, deadline_date"
            + (", scheduled_at_utc, duration_minutes" if has_sched_cols else "")
            + " FROM job_applications WHERE student_id = ?"
        )
        for row in cursor.execute(select_sql, (student_id,)).fetchall():
            app_id = str(row[0])
            company = str(row[1] or "Company").strip()
            role = str(row[2] or "Role").strip()
            status = str(row[3] or "Applied").strip()
            deadline_date = str(row[4] or "").strip() if row[4] else ""

            if status.lower() not in CONFLICT_ELIGIBLE_TRACKER_STATUSES and not (
                has_sched_cols and row[5]
            ):
                continue

            dur = DEFAULT_EVENT_DURATION_MINUTES
            start_utc = None
            if has_sched_cols:
                dur = int(row[6] or DEFAULT_EVENT_DURATION_MINUTES)
                if row[5]:
                    start_utc = parse_timestamp_to_utc(str(row[5]), default_tz="UTC")

            if start_utc is None and deadline_date:
                # Only time-qualified deadlines/interviews trigger minute-level overlap checks
                start_utc = parse_timestamp_to_utc(deadline_date, default_tz="UTC")

            if start_utc is None:
                continue

            events.append(
                {
                    "item_key": f"tracker:{app_id}",
                    "source": "tracker",
                    "title": f"{company} - {role} ({status})",
                    "category": status.lower(),
                    "url": f"/applications?search={quote_plus(company)}#row-{app_id}",
                    "start_utc": start_utc,
                    "end_utc": start_utc + timedelta(minutes=dur),
                    "duration_minutes": dur,
                }
            )

    return events


def get_acknowledged_conflict_keys(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Set[str]:
    """Return the set of `conflict_key` values already acknowledged by `student_id`."""
    sid = str(student_id or "default_student").strip() or "default_student"
    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_conflict_tables(conn)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT conflict_key FROM schedule_conflict_acknowledgements WHERE student_id = ?",
            (sid,),
        )
        return {str(r[0]) for r in cursor.fetchall() if r[0]}
    finally:
        if close_after:
            conn.close()


def acknowledge_schedule_conflict(
    student_id: str,
    conflict_key: str,
    *,
    event_a_key: str = "",
    event_b_key: str = "",
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Persist acknowledgement of a conflict pair so it stays hidden for `student_id`."""
    sid = str(student_id or "default_student").strip() or "default_student"
    ckey = str(conflict_key or "").strip()
    if not ckey:
        raise ValueError("conflict_key is required.")

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_conflict_tables(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO schedule_conflict_acknowledgements (
                id, student_id, conflict_key, event_a_key, event_b_key
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(student_id, conflict_key) DO UPDATE SET
                acknowledged_at = CURRENT_TIMESTAMP
            """,
            (f"ack_{uuid.uuid4().hex[:12]}", sid, ckey, str(event_a_key or ""), str(event_b_key or "")),
        )
        conn.commit()
        return {"success": True, "student_id": sid, "conflict_key": ckey, "acknowledged": True}
    finally:
        if close_after:
            conn.close()


def get_student_schedule_conflicts(
    student_id: str,
    *,
    min_gap_minutes: int = DEFAULT_CONFLICT_GAP_MINUTES,
    include_acknowledged: bool = False,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Compute active overlaps and short-gap warnings across calendar & tracker for `student_id`."""
    sid = str(student_id or "default_student").strip() or "default_student"
    gap_threshold = clamp_gap_minutes(min_gap_minutes)

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_conflict_tables(conn)
        ack_keys = get_acknowledged_conflict_keys(sid, conn=conn)
        events = _load_student_events(sid, conn=conn)
        conflicts = detect_schedule_conflicts(
            events,
            min_gap_minutes=gap_threshold,
            acknowledged_keys=ack_keys,
            include_acknowledged=include_acknowledged,
        )
        return {
            "student_id": sid,
            "min_gap_minutes": gap_threshold,
            "conflict_count": len(conflicts),
            "conflicts": conflicts,
        }
    finally:
        if close_after:
            conn.close()
