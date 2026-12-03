"""
Study Time Tracker & Timer Service (#917).
==========================================
Tracks actual study time invested per preparation topic (aptitude, coding, interview, resume).
Provides:
1. Start/Stop session timer and manual time entry.
2. Forgotten timer detection: automatically caps sessions longer than max duration (default 4 hours / 240 mins)
   and flags them with `is_capped=True` and `capped_reason`.
3. Weekly study metrics:
   - Weekly bar chart breakdown (hours per topic per day for the last 7 days).
   - Total hours per topic.
   - Aggregate hours linked to existing student goals.
"""

from __future__ import annotations

from datetime import datetime, date, timedelta, timezone
import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from utils.database import get_db_connection

logger = logging.getLogger(__name__)

# Valid study topic categories
VALID_TOPICS = {"aptitude", "coding", "interview", "resume"}

# Default maximum session duration before capping (4 hours in seconds = 14400s / 240 minutes)
DEFAULT_MAX_SESSION_HOURS = 4.0
DEFAULT_MAX_SESSION_SECONDS = int(DEFAULT_MAX_SESSION_HOURS * 3600)


def ensure_study_time_tables(conn: Optional[sqlite3.Connection] = None) -> None:
    """Creates the study_sessions table and indices if they do not exist."""
    def _create(c: sqlite3.Connection) -> None:
        cursor = c.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                duration_seconds INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'IN_PROGRESS',
                is_manual INTEGER NOT NULL DEFAULT 0,
                is_capped INTEGER NOT NULL DEFAULT 0,
                capped_reason TEXT,
                goal_id INTEGER,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_student_status ON study_sessions(student_id, status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_student_start ON study_sessions(student_id, start_time DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_topic ON study_sessions(topic)")
        c.commit()

    if conn is not None:
        _create(conn)
    else:
        with get_db_connection() as connection:
            _create(connection)


class StudyTimeTrackerService:
    """Manages start/stop timer, manual logging, capping, and weekly analytics."""

    def __init__(self, max_session_hours: float = DEFAULT_MAX_SESSION_HOURS):
        self.max_session_hours = max_session_hours
        self.max_session_seconds = int(max_session_hours * 3600)
        ensure_study_time_tables()

    def start_session(
        self,
        student_id: str,
        topic: str,
        goal_id: Optional[int] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Starts an active timer session for a student on a specific topic.
        If another session is already in progress, auto-stops it (with capping check).
        """
        clean_student = str(student_id).strip()
        clean_topic = str(topic).strip().lower()

        if clean_topic not in VALID_TOPICS:
            raise ValueError(f"Invalid topic '{clean_topic}'. Must be one of: {sorted(list(VALID_TOPICS))}")

        # Auto-stop any existing active session first
        self.stop_active_session(clean_student)

        now_iso = datetime.now(timezone.utc).isoformat()

        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO study_sessions (
                    student_id, topic, start_time, status, is_manual, is_capped, goal_id, notes, created_at
                ) VALUES (?, ?, ?, 'IN_PROGRESS', 0, 0, ?, ?, ?)
            """, (clean_student, clean_topic, now_iso, goal_id, notes, now_iso))
            session_id = cursor.lastrowid
            conn.commit()

        return {
            "session_id": session_id,
            "student_id": clean_student,
            "topic": clean_topic,
            "start_time": now_iso,
            "status": "IN_PROGRESS",
            "goal_id": goal_id
        }

    def stop_session(
        self,
        session_id: int,
        student_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Stops an ongoing session. Capping check: if duration > max_session_seconds,
        caps duration at max_session_seconds and flags `is_capped=1`.
        """
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()

        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()

            query = "SELECT * FROM study_sessions WHERE id = ?"
            params: List[Any] = [session_id]
            if student_id:
                query += " AND student_id = ?"
                params.append(str(student_id).strip())

            cursor.execute(query, params)
            rec = cursor.fetchone()
            if not rec:
                raise KeyError(f"Study session {session_id} not found.")

            if rec["status"] == "COMPLETED":
                return dict(rec)

            start_dt = datetime.fromisoformat(rec["start_time"])
            raw_seconds = int((now_dt - start_dt).total_seconds())
            if raw_seconds < 0:
                raw_seconds = 0

            is_capped = 0
            capped_reason = None
            duration_seconds = raw_seconds

            if raw_seconds > self.max_session_seconds:
                is_capped = 1
                duration_seconds = self.max_session_seconds
                capped_reason = (
                    f"Timer was left running for {round(raw_seconds / 3600, 1)} hours. "
                    f"Session was automatically capped at {self.max_session_hours:g} hours."
                )

            cursor.execute("""
                UPDATE study_sessions
                SET end_time = ?,
                    duration_seconds = ?,
                    status = 'COMPLETED',
                    is_capped = ?,
                    capped_reason = ?
                WHERE id = ?
            """, (now_iso, duration_seconds, is_capped, capped_reason, session_id))
            conn.commit()

            cursor.execute("SELECT * FROM study_sessions WHERE id = ?", (session_id,))
            updated = dict(cursor.fetchone())

        return updated

    def stop_active_session(self, student_id: str) -> Optional[Dict[str, Any]]:
        """Finds and stops any currently active session for the student."""
        clean_student = str(student_id).strip()
        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id FROM study_sessions
                WHERE student_id = ? AND status = 'IN_PROGRESS'
                ORDER BY start_time DESC LIMIT 1
            """, (clean_student,))
            row = cursor.fetchone()
            if not row:
                return None
            session_id = row["id"]

        return self.stop_session(session_id, clean_student)

    def get_active_session(self, student_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves currently active timer session for student, if any."""
        clean_student = str(student_id).strip()
        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM study_sessions
                WHERE student_id = ? AND status = 'IN_PROGRESS'
                ORDER BY start_time DESC LIMIT 1
            """, (clean_student,))
            row = cursor.fetchone()
            if not row:
                return None

            data = dict(row)
            start_dt = datetime.fromisoformat(data["start_time"])
            elapsed_seconds = int((datetime.now(timezone.utc) - start_dt).total_seconds())
            data["elapsed_seconds"] = max(0, elapsed_seconds)
            data["is_over_cap"] = elapsed_seconds > self.max_session_seconds
            data["max_session_hours"] = self.max_session_hours
            return data

    def log_manual_session(
        self,
        student_id: str,
        topic: str,
        duration_minutes: float,
        session_date: Optional[str] = None,
        goal_id: Optional[int] = None,
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Manually logs a study session in minutes.
        Enforces duration > 0 and caps duration if exceeding max_session_hours.
        """
        clean_student = str(student_id).strip()
        clean_topic = str(topic).strip().lower()

        if clean_topic not in VALID_TOPICS:
            raise ValueError(f"Invalid topic '{clean_topic}'. Must be one of: {sorted(list(VALID_TOPICS))}")

        if duration_minutes <= 0:
            raise ValueError("Duration must be greater than 0 minutes.")

        max_minutes = self.max_session_hours * 60
        is_capped = 0
        capped_reason = None
        applied_minutes = duration_minutes

        if duration_minutes > max_minutes:
            is_capped = 1
            applied_minutes = max_minutes
            capped_reason = f"Manual entry exceeded {self.max_session_hours:g}h cap. Adjusted to {max_minutes:g} minutes."

        duration_seconds = int(applied_minutes * 60)

        # Base timestamp from date or today
        if session_date:
            try:
                base_d = date.fromisoformat(session_date)
            except Exception:
                base_d = date.today()
        else:
            base_d = date.today()

        start_dt = datetime(base_d.year, base_d.month, base_d.day, 12, 0, 0, tzinfo=timezone.utc)
        end_dt = start_dt + timedelta(seconds=duration_seconds)

        now_iso = datetime.now(timezone.utc).isoformat()

        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO study_sessions (
                    student_id, topic, start_time, end_time, duration_seconds,
                    status, is_manual, is_capped, capped_reason, goal_id, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, 'COMPLETED', 1, ?, ?, ?, ?, ?)
            """, (
                clean_student, clean_topic, start_dt.isoformat(), end_dt.isoformat(),
                duration_seconds, is_capped, capped_reason, goal_id, notes, now_iso
            ))
            session_id = cursor.lastrowid
            conn.commit()

            cursor.execute("SELECT * FROM study_sessions WHERE id = ?", (session_id,))
            created = dict(cursor.fetchone())

        return created

    def get_weekly_study_data(
        self,
        student_id: str,
        end_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """
        Returns weekly aggregation for the past 7 days:
        - Daily breakdown by topic (for bar chart).
        - Total hours per topic.
        - Total overall hours.
        - Capped sessions count / alert.
        """
        clean_student = str(student_id).strip()
        end_d = end_date or date.today()
        start_d = end_d - timedelta(days=6)

        start_iso = datetime(start_d.year, start_d.month, start_d.day, 0, 0, 0, tzinfo=timezone.utc).isoformat()
        end_iso = datetime(end_d.year, end_d.month, end_d.day, 23, 59, 59, tzinfo=timezone.utc).isoformat()

        with get_db_connection() as conn:
            ensure_study_time_tables(conn)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, topic, start_time, duration_seconds, is_capped, capped_reason, goal_id
                FROM study_sessions
                WHERE student_id = ? AND status = 'COMPLETED'
                  AND start_time >= ? AND start_time <= ?
                ORDER BY start_time ASC
            """, (clean_student, start_iso, end_iso))
            rows = cursor.fetchall()

        # Build daily labels and day map
        days_list: List[str] = []
        days_map: Dict[str, Dict[str, float]] = {}
        cur_d = start_d
        while cur_d <= end_d:
            iso_key = cur_d.isoformat()
            days_list.append(iso_key)
            days_map[iso_key] = {topic: 0.0 for topic in VALID_TOPICS}
            cur_d += timedelta(days=1)

        topic_totals: Dict[str, float] = {topic: 0.0 for topic in VALID_TOPICS}
        capped_sessions: List[Dict[str, Any]] = []

        for r in rows:
            topic = r["topic"].lower()
            if topic not in VALID_TOPICS:
                continue

            day_key = r["start_time"][:10]
            hours = round(r["duration_seconds"] / 3600.0, 2)

            if day_key in days_map:
                days_map[day_key][topic] = round(days_map[day_key][topic] + hours, 2)

            topic_totals[topic] = round(topic_totals[topic] + hours, 2)

            if r["is_capped"]:
                capped_sessions.append({
                    "id": r["id"],
                    "topic": topic,
                    "date": day_key,
                    "reason": r["capped_reason"]
                })

        total_hours = round(sum(topic_totals.values()), 2)

        # Format chart series: per topic data array aligned with days_list
        chart_series: Dict[str, List[float]] = {topic: [] for topic in VALID_TOPICS}
        chart_labels: List[str] = []

        for d_str in days_list:
            dt_obj = date.fromisoformat(d_str)
            chart_labels.append(dt_obj.strftime("%a %b %d"))  # e.g. "Mon Oct 20"
            for topic in VALID_TOPICS:
                chart_series[topic].append(days_map[d_str][topic])

        return {
            "student_id": clean_student,
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "chart_labels": chart_labels,
            "chart_dates": days_list,
            "chart_series": chart_series,
            "topic_totals": topic_totals,
            "total_hours": total_hours,
            "capped_count": len(capped_sessions),
            "capped_sessions": capped_sessions,
            "max_session_hours": self.max_session_hours,
        }
