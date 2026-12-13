"""
Daily User AI Operation Quota and Rate Limiting Service (#923).
==============================================================
Provides configurable daily quotas for expensive AI operations:
- analysis (resume evaluation, batch compare)
- interview_eval (mock interview answer evaluation, STAR method grading)
- summary (summaries, recruiter outreach generation, role prep)

Key Guarantees:
1. Daily Per-User Accounting:
   - Tracks operational usage per user per calendar day.
   - Counters reset at midnight in the configured timezone (config.TIMEZONE / DISPLAY_TIMEZONE).
2. Configurable Limits:
   - Default quotas configured via environment / config:
     DAILY_LIMIT_ANALYSIS (default: 10)
     DAILY_LIMIT_INTERVIEW_EVAL (default: 30)
     DAILY_LIMIT_SUMMARY (default: 20)
     DAILY_LIMIT_DEFAULT (default: 50)
3. Admin Overrides & Audit Trail:
   - Admins can raise, lower, or reset the daily limit for a specific user.
   - Every admin override and reset creates an immutable audit log entry.
4. UI Visibility:
   - Provides remaining usage, total limit, reset timestamp, and countdown for UI rendering.
   - Returns friendly, user-facing error messages with time remaining when quota is exhausted.
5. Deterministic Testing:
   - Accepts an optional `now_dt` or fixed clock datetime parameter across all calculations.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import uuid
from datetime import datetime, time as dt_time, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union
from zoneinfo import ZoneInfo

import config
from utils.database import get_db_connection

logger = logging.getLogger(__name__)

# Operation categories for expensive AI tasks (#923)
OP_ANALYSIS = "analysis"
OP_INTERVIEW_EVAL = "interview_eval"
OP_SUMMARY = "summary"

DEFAULT_DAILY_LIMITS: Dict[str, int] = {
    OP_ANALYSIS: 10,
    OP_INTERVIEW_EVAL: 30,
    OP_SUMMARY: 20,
}


def get_configured_timezone() -> ZoneInfo:
    """Returns the ZoneInfo for the configured application timezone."""
    tz_str = getattr(config, "TIMEZONE", getattr(config, "DISPLAY_TIMEZONE", "Asia/Kolkata"))
    try:
        return ZoneInfo(tz_str)
    except Exception as e:
        logger.warning(f"Invalid timezone '{tz_str}', falling back to UTC: {e}")
        return ZoneInfo("UTC")


def is_daily_limit_enabled() -> bool:
    """Return True when daily quota enforcement is enabled via env or config."""
    raw = os.getenv("DAILY_LIMIT_ENABLED")
    if raw is not None:
        return raw.strip().lower() in ("true", "1", "yes", "on")
    return bool(getattr(config, "DAILY_LIMIT_ENABLED", True))


def format_reset_countdown(reset_seconds: int) -> str:
    """Format seconds until midnight reset into a concise human string (e.g. '4h 15m')."""
    secs = max(0, int(reset_seconds))
    hours = secs // 3600
    mins = (secs % 3600) // 60
    if hours > 0:
        return f"{hours}h {mins}m"
    if mins > 0:
        return f"{mins}m"
    return "< 1m"


def resolve_daily_quota_subject(
    session_obj: Optional[Any] = None,
    *,
    include_anonymous_session: bool = False,
    create_if_missing: bool = True,
) -> str:
    """
    Resolve the daily quota subject identifier:
    - When signed in, returns the user account ID (`user_id` / `student_id`).
    - When logged out and `include_anonymous_session=True`, returns a persistent
      per-session identifier stored in the Flask session cookie.
    """
    if session_obj is None:
        return ""
    raw_uid = session_obj.get("user_id") or session_obj.get("student_id")
    uid = str(raw_uid).strip() if raw_uid is not None else ""
    if uid and uid != "default_student":
        return uid

    if not include_anonymous_session:
        return ""

    sess_key = (
        session_obj.get("daily_quota_session_id")
        or session_obj.get("ai_quota_session_id")
    )
    if sess_key:
        return str(sess_key).strip()

    if not create_if_missing:
        return ""

    generated = f"session:{uuid.uuid4().hex[:16]}"
    try:
        session_obj["daily_quota_session_id"] = generated
    except Exception:
        pass
    return generated


def get_current_date_and_reset_time(now_dt: Optional[datetime] = None) -> Tuple[str, datetime, int]:
    """
    Computes:
    - current_date_str: 'YYYY-MM-DD' in configured timezone.
    - reset_datetime: Next midnight in configured timezone.
    - seconds_until_reset: Number of seconds until midnight.
    """
    tz = get_configured_timezone()
    if now_dt is None:
        local_now = datetime.now(tz)
    else:
        if now_dt.tzinfo is None:
            local_now = now_dt.replace(tzinfo=tz)
        else:
            local_now = now_dt.astimezone(tz)

    date_str = local_now.strftime("%Y-%m-%d")
    next_midnight = datetime.combine(
        local_now.date() + timedelta(days=1),
        dt_time(0, 0, 0),
        tzinfo=tz
    )
    seconds_until_reset = max(0, int((next_midnight - local_now).total_seconds()))
    return date_str, next_midnight, seconds_until_reset


class DailyQuotaService:
    """Thread-safe service managing persistent daily user AI quotas and audit trails."""

    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        self._ensure_schema()

    @classmethod
    def get_instance(cls) -> "DailyQuotaService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def _ensure_schema(self, conn: Optional[sqlite3.Connection] = None) -> None:
        """Initializes database tables for daily quotas, user overrides, and audit logs."""
        close_after = False
        if conn is None:
            conn = get_db_connection()
            close_after = True

        try:
            cursor = conn.cursor()
            # 1. Daily usage tracking per user and operation
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_user_ai_usage (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    usage_date TEXT NOT NULL,
                    used_count INTEGER NOT NULL DEFAULT 0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, operation, usage_date)
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_quota_user_date ON daily_user_ai_usage(user_id, usage_date)")

            # 2. Per-user limit overrides configured by admin
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS user_ai_quota_overrides (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    custom_limit INTEGER NOT NULL,
                    created_by TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, operation)
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_quota_override_user ON user_ai_quota_overrides(user_id)")

            # 3. Immutable audit logs for quota actions (override, reset)
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_quota_audit_logs (
                    id TEXT PRIMARY KEY,
                    admin_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target_user_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    details TEXT,
                    previous_value TEXT,
                    new_value TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_quota_audit_target ON ai_quota_audit_logs(target_user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_quota_audit_created ON ai_quota_audit_logs(created_at DESC)")
            conn.commit()
        except Exception as e:
            logger.error(f"Error ensuring daily quota schema: {e}")
        finally:
            if close_after:
                conn.close()

    def get_configured_limit(self, operation: str, user_id: Optional[str] = None) -> int:
        """
        Determines the effective daily limit for an operation and user.
        Hierarchy:
        1. Specific per-user custom override from database
        2. Environment variable: DAILY_LIMIT_<OPERATION>
        3. Config attribute: DAILY_LIMIT_<OPERATION>
        4. Default constant
        """
        op_norm = operation.strip().lower()

        # Check DB override if user_id is provided
        if user_id:
            try:
                conn = get_db_connection()
                try:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT custom_limit FROM user_ai_quota_overrides WHERE user_id = ? AND operation = ?",
                        (str(user_id).strip(), op_norm)
                    )
                    row = cursor.fetchone()
                    if row is not None and row[0] is not None:
                        return int(row[0])
                finally:
                    conn.close()
            except Exception as e:
                logger.warning(f"Could not load custom quota override for user {user_id}: {e}")

        # Check environment or config
        env_key = f"DAILY_LIMIT_{op_norm.upper()}"
        env_val = os.getenv(env_key)
        if env_val is not None and env_val.strip().isdigit():
            return int(env_val.strip())

        cfg_val = getattr(config, env_key, None)
        if cfg_val is not None:
            try:
                return int(cfg_val)
            except (ValueError, TypeError):
                pass

        return DEFAULT_DAILY_LIMITS.get(op_norm, getattr(config, "DAILY_LIMIT_DEFAULT", 50))

    def _build_status_dict(
        self,
        *,
        operation: str,
        limit: int,
        used: int,
        allowed: bool,
        reset_dt: datetime,
        reset_seconds: int,
        date_str: str,
        enabled: bool = True,
    ) -> Dict[str, Any]:
        remaining = max(0, limit - used) if enabled else limit
        return {
            "operation": operation,
            "limit": limit,
            "used": used,
            "remaining": remaining,
            "allowed": allowed,
            "enabled": enabled,
            "reset_time": reset_dt.isoformat(),
            "reset_seconds": reset_seconds,
            "reset_in_text": format_reset_countdown(reset_seconds),
            "usage_date": date_str,
            "timezone": getattr(config, "TIMEZONE", getattr(config, "DISPLAY_TIMEZONE", "Asia/Kolkata")),
        }

    def get_quota_status(
        self,
        user_id: str,
        operation: str,
        now_dt: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Fetches current daily quota status for a user/session and operation.
        """
        clean_user_id = str(user_id or "").strip()
        op_norm = operation.strip().lower()
        date_str, reset_dt, reset_seconds = get_current_date_and_reset_time(now_dt)

        limit = self.get_configured_limit(op_norm, user_id=clean_user_id)
        if not is_daily_limit_enabled():
            return self._build_status_dict(
                operation=op_norm,
                limit=limit,
                used=0,
                allowed=True,
                reset_dt=reset_dt,
                reset_seconds=reset_seconds,
                date_str=date_str,
                enabled=False,
            )

        used = 0
        if clean_user_id:
            try:
                conn = get_db_connection()
                try:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT used_count FROM daily_user_ai_usage WHERE user_id = ? AND operation = ? AND usage_date = ?",
                        (clean_user_id, op_norm, date_str)
                    )
                    row = cursor.fetchone()
                    if row:
                        used = int(row[0])
                finally:
                    conn.close()
            except Exception as e:
                logger.error(f"Error fetching daily quota usage: {e}")

        return self._build_status_dict(
            operation=op_norm,
            limit=limit,
            used=used,
            allowed=(used < limit),
            reset_dt=reset_dt,
            reset_seconds=reset_seconds,
            date_str=date_str,
            enabled=True,
        )

    def consume_quota(
        self,
        user_id: str,
        operation: str,
        cost: int = 1,
        now_dt: Optional[datetime] = None
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Attempts to consume `cost` units of quota for account or session on operation.
        """
        clean_user_id = str(user_id or "").strip()
        op_norm = operation.strip().lower()
        date_str, reset_dt, reset_seconds = get_current_date_and_reset_time(now_dt)

        if not is_daily_limit_enabled():
            limit = self.get_configured_limit(op_norm, user_id=clean_user_id)
            return True, self._build_status_dict(
                operation=op_norm,
                limit=limit,
                used=0,
                allowed=True,
                reset_dt=reset_dt,
                reset_seconds=reset_seconds,
                date_str=date_str,
                enabled=False,
            )

        if not clean_user_id:
            limit = self.get_configured_limit(op_norm, user_id=None)
            return True, self._build_status_dict(
                operation=op_norm,
                limit=limit,
                used=0,
                allowed=True,
                reset_dt=reset_dt,
                reset_seconds=reset_seconds,
                date_str=date_str,
                enabled=True,
            )

        limit = self.get_configured_limit(op_norm, user_id=clean_user_id)

        with self._lock:
            conn = get_db_connection()
            try:
                cursor = conn.cursor()
                cursor.execute("BEGIN IMMEDIATE")
                cursor.execute(
                    "SELECT used_count FROM daily_user_ai_usage WHERE user_id = ? AND operation = ? AND usage_date = ?",
                    (clean_user_id, op_norm, date_str)
                )
                row = cursor.fetchone()
                current_used = int(row[0]) if row else 0

                if current_used + cost > limit:
                    conn.rollback()
                    return False, self._build_status_dict(
                        operation=op_norm,
                        limit=limit,
                        used=current_used,
                        allowed=False,
                        reset_dt=reset_dt,
                        reset_seconds=reset_seconds,
                        date_str=date_str,
                        enabled=True,
                    )

                new_used = current_used + cost
                record_id = str(uuid.uuid4())
                cursor.execute(
                    """
                    INSERT INTO daily_user_ai_usage (id, user_id, operation, usage_date, used_count, updated_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(user_id, operation, usage_date) DO UPDATE SET
                        used_count = ?,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (record_id, clean_user_id, op_norm, date_str, new_used, new_used)
                )
                conn.commit()

                return True, self._build_status_dict(
                    operation=op_norm,
                    limit=limit,
                    used=new_used,
                    allowed=True,
                    reset_dt=reset_dt,
                    reset_seconds=reset_seconds,
                    date_str=date_str,
                    enabled=True,
                )
            except Exception as e:
                logger.error(f"Error consuming daily AI quota for {clean_user_id}: {e}")
                return True, self.get_quota_status(clean_user_id, op_norm, now_dt=now_dt)
            finally:
                try:
                    conn.close()
                except Exception:
                    pass

    def set_user_limit_override(
        self,
        admin_id: str,
        target_user_id: str,
        operation: str,
        custom_limit: int,
        reason: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Sets a custom limit override for a user and creates an audit log entry.
        """
        clean_user_id = str(target_user_id).strip()
        clean_admin_id = str(admin_id or "system_admin").strip()
        op_norm = operation.strip().lower()
        limit_val = max(0, int(custom_limit))

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Fetch previous limit
            cursor.execute(
                "SELECT custom_limit FROM user_ai_quota_overrides WHERE user_id = ? AND operation = ?",
                (clean_user_id, op_norm)
            )
            prev_row = cursor.fetchone()
            prev_val = str(prev_row[0]) if prev_row else "default"

            override_id = str(uuid.uuid4())
            cursor.execute(
                """
                INSERT INTO user_ai_quota_overrides (id, user_id, operation, custom_limit, created_by, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(user_id, operation) DO UPDATE SET
                    custom_limit = ?,
                    created_by = ?,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (override_id, clean_user_id, op_norm, limit_val, clean_admin_id, limit_val, clean_admin_id)
            )

            # Record audit log
            audit_id = str(uuid.uuid4())
            details_json = json.dumps({"reason": reason or "Admin quota override", "custom_limit": limit_val})
            cursor.execute(
                """
                INSERT INTO ai_quota_audit_logs (id, admin_id, action, target_user_id, operation, details, previous_value, new_value)
                VALUES (?, ?, 'OVERRIDE_LIMIT', ?, ?, ?, ?, ?)
                """,
                (audit_id, clean_admin_id, clean_user_id, op_norm, details_json, prev_val, str(limit_val))
            )
            conn.commit()

            logger.info(f"Admin {clean_admin_id} updated {op_norm} quota for user {clean_user_id} to {limit_val}")
            return {
                "success": True,
                "user_id": clean_user_id,
                "operation": op_norm,
                "limit": limit_val,
                "audit_id": audit_id
            }
        finally:
            conn.close()

    def reset_user_daily_usage(
        self,
        admin_id: str,
        target_user_id: str,
        operation: Optional[str] = None,
        reason: Optional[str] = None,
        now_dt: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Resets used quota counter for a user to 0 for today and records an audit log.
        """
        clean_user_id = str(target_user_id).strip()
        clean_admin_id = str(admin_id or "system_admin").strip()
        date_str, _, _ = get_current_date_and_reset_time(now_dt)

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            if operation:
                op_norm = operation.strip().lower()
                cursor.execute(
                    "SELECT used_count FROM daily_user_ai_usage WHERE user_id = ? AND operation = ? AND usage_date = ?",
                    (clean_user_id, op_norm, date_str)
                )
                prev_row = cursor.fetchone()
                prev_used = prev_row[0] if prev_row else 0

                cursor.execute(
                    "DELETE FROM daily_user_ai_usage WHERE user_id = ? AND operation = ? AND usage_date = ?",
                    (clean_user_id, op_norm, date_str)
                )
                audit_id = str(uuid.uuid4())
                details_json = json.dumps({"reason": reason or "Admin manual reset", "reset_date": date_str})
                cursor.execute(
                    """
                    INSERT INTO ai_quota_audit_logs (id, admin_id, action, target_user_id, operation, details, previous_value, new_value)
                    VALUES (?, ?, 'RESET_USAGE', ?, ?, ?, ?, '0')
                    """,
                    (audit_id, clean_admin_id, clean_user_id, op_norm, details_json, str(prev_used))
                )
            else:
                cursor.execute(
                    "SELECT operation, used_count FROM daily_user_ai_usage WHERE user_id = ? AND usage_date = ?",
                    (clean_user_id, date_str)
                )
                prev_records = dict(cursor.fetchall())
                cursor.execute(
                    "DELETE FROM daily_user_ai_usage WHERE user_id = ? AND usage_date = ?",
                    (clean_user_id, date_str)
                )
                audit_id = str(uuid.uuid4())
                details_json = json.dumps({"reason": reason or "Admin manual reset all", "reset_date": date_str, "cleared": prev_records})
                cursor.execute(
                    """
                    INSERT INTO ai_quota_audit_logs (id, admin_id, action, target_user_id, operation, details, previous_value, new_value)
                    VALUES (?, ?, 'RESET_ALL_USAGE', ?, 'all', ?, ?, '0')
                    """,
                    (audit_id, clean_admin_id, clean_user_id, details_json, json.dumps(prev_records))
                )

            conn.commit()
            logger.info(f"Admin {clean_admin_id} reset daily usage for user {clean_user_id} on {date_str}")
            return {
                "success": True,
                "user_id": clean_user_id,
                "operation": operation or "all",
                "usage_date": date_str,
                "audit_id": audit_id
            }
        finally:
            conn.close()

    def get_audit_logs(
        self,
        target_user_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Retrieves chronological audit log entries for quota management."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            if target_user_id:
                cursor.execute(
                    """
                    SELECT id, admin_id, action, target_user_id, operation, details, previous_value, new_value, created_at
                    FROM ai_quota_audit_logs
                    WHERE target_user_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (str(target_user_id).strip(), limit)
                )
            else:
                cursor.execute(
                    """
                    SELECT id, admin_id, action, target_user_id, operation, details, previous_value, new_value, created_at
                    FROM ai_quota_audit_logs
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,)
                )
            rows = cursor.fetchall()
            logs = []
            for r in rows:
                logs.append({
                    "id": r[0],
                    "admin_id": r[1],
                    "action": r[2],
                    "target_user_id": r[3],
                    "operation": r[4],
                    "details": json.loads(r[5]) if r[5] and r[5].startswith("{") else r[5],
                    "previous_value": r[6],
                    "new_value": r[7],
                    "created_at": r[8]
                })
            return logs
        finally:
            conn.close()


# Singleton accessor
daily_quota_service = DailyQuotaService.get_instance()
