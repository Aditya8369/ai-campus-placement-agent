"""
AI Quota & Global Daily Cap Service
===================================
Protects external AI API credits when the application is shared publicly by:
1. Limiting AI-backed analyses per session and per configurable time window.
2. Enforcing a global daily cap across all users that pauses AI calls and
   surfaces a clear maintenance message with reset time.
3. Never blocking rule-based features that do not make AI calls.

All limits are configurable via environment variables:
- AI_QUOTA_ENABLED (default: "true")
- AI_SESSION_QUOTA_LIMIT (default: "5")
- AI_SESSION_QUOTA_WINDOW_SECONDS (default: "3600")
- AI_GLOBAL_DAILY_CAP (default: "250")
"""

import os
import time
import uuid
import threading
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def _read_bool_env(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is not None:
        return raw.strip().lower() in ("true", "1", "yes", "on")
    try:
        import config
        return bool(getattr(config, name, default))
    except Exception:
        return default


def _read_int_env(name: str, default: int, minimum: int = 0) -> int:
    raw = os.getenv(name)
    if raw is not None:
        try:
            return max(minimum, int(raw.strip()))
        except ValueError:
            pass
    try:
        import config
        val = getattr(config, name, default)
        return max(minimum, int(val))
    except Exception:
        return default


def format_reset_duration(seconds: float) -> str:
    """Formats remaining seconds into a human-readable duration."""
    secs = max(1, int(round(seconds)))
    if secs < 60:
        return f"{secs} second" if secs == 1 else f"{secs} seconds"
    mins = max(1, round(secs / 60))
    if mins < 60:
        return f"{mins} minute" if mins == 1 else f"{mins} minutes"
    hours = round(mins / 60, 1)
    if hours == 1.0:
        return "1 hour"
    return f"{hours:g} hours"


class AIQuotaManager:
    """Thread-safe in-memory session quota and global daily cap manager for AI calls."""

    def __init__(self):
        self._lock = threading.Lock()
        self._session_timestamps: Dict[str, List[float]] = {}
        self._global_daily_counts: Dict[str, int] = {}

    @staticmethod
    def _utc_day_key(now_ts: float) -> str:
        return datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%d")

    @staticmethod
    def _next_utc_midnight_ts(now_ts: float) -> float:
        dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
        next_day = (dt + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return next_day.timestamp()

    def get_limits(self) -> Dict[str, Any]:
        return {
            "enabled": _read_bool_env("AI_QUOTA_ENABLED", True),
            "session_limit": _read_int_env("AI_SESSION_QUOTA_LIMIT", 5, minimum=0),
            "session_window_seconds": _read_int_env("AI_SESSION_QUOTA_WINDOW_SECONDS", 3600, minimum=1),
            "global_daily_cap": _read_int_env("AI_GLOBAL_DAILY_CAP", 250, minimum=0),
        }

    def _build_status_unlocked(
        self,
        session_id: str,
        now_ts: float,
        limits: Dict[str, Any],
    ) -> Dict[str, Any]:
        session_limit = limits["session_limit"]
        window_seconds = limits["session_window_seconds"]
        global_cap = limits["global_daily_cap"]

        cutoff = now_ts - window_seconds
        timestamps = [ts for ts in self._session_timestamps.get(session_id, []) if ts > cutoff]
        self._session_timestamps[session_id] = timestamps

        session_used = len(timestamps)
        session_remaining = max(0, session_limit - session_used)
        if timestamps:
            session_reset_ts = timestamps[0] + window_seconds
            session_reset_seconds = max(1, int(round(session_reset_ts - now_ts)))
            session_reset_at = datetime.fromtimestamp(session_reset_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            session_reset_seconds = 0
            session_reset_at = None

        day_key = self._utc_day_key(now_ts)
        global_used = self._global_daily_counts.get(day_key, 0)
        global_remaining = max(0, global_cap - global_used)
        midnight_ts = self._next_utc_midnight_ts(now_ts)
        global_reset_seconds = max(1, int(round(midnight_ts - now_ts)))
        global_reset_at = datetime.fromtimestamp(midnight_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        global_cap_reached = limits["enabled"] and global_used >= global_cap
        session_limit_reached = limits["enabled"] and session_used >= session_limit

        maintenance_message = None
        if global_cap_reached:
            maintenance_message = (
                f"AI-powered analysis is temporarily paused for maintenance because the daily service "
                f"capacity ({global_cap} analyses/day) has been reached. Rule-based features remain available, "
                f"and AI analysis will resume in {format_reset_duration(global_reset_seconds)} (at {global_reset_at})."
            )

        session_limit_message = None
        if session_limit_reached:
            wait_str = format_reset_duration(session_reset_seconds) if session_reset_seconds else "shortly"
            reset_label = f" (resets at {session_reset_at})" if session_reset_at else ""
            session_limit_message = (
                f"You have used all {session_limit} AI-backed analyses allowed for this session window "
                f"(0 remaining). Please try again in {wait_str}{reset_label}. Rule-based features remain available."
            )

        return {
            "enabled": limits["enabled"],
            "session_id": session_id,
            "session_limit": session_limit,
            "session_used": session_used,
            "session_remaining": session_remaining,
            "session_window_seconds": window_seconds,
            "session_reset_seconds": session_reset_seconds,
            "session_reset_at": session_reset_at,
            "session_limit_reached": session_limit_reached,
            "session_limit_message": session_limit_message,
            "global_daily_cap": global_cap,
            "global_used": global_used,
            "global_remaining": global_remaining,
            "global_reset_seconds": global_reset_seconds,
            "global_reset_at": global_reset_at,
            "global_cap_reached": global_cap_reached,
            "maintenance_message": maintenance_message,
        }

    def get_status(self, session_id: str = "anonymous", now_ts: Optional[float] = None) -> Dict[str, Any]:
        """Returns current session quota and global daily cap status without consuming quota."""
        now = now_ts if now_ts is not None else time.time()
        limits = self.get_limits()
        with self._lock:
            return self._build_status_unlocked(session_id or "anonymous", now, limits)

    def check_and_consume(
        self,
        session_id: str = "anonymous",
        is_ai_call: bool = True,
        now_ts: Optional[float] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Checks quota and consumes 1 AI analysis credit if allowed.
        Rule-based features (`is_ai_call=False`) are NEVER blocked and do not consume quota.
        """
        now = now_ts if now_ts is not None else time.time()
        sid = session_id or "anonymous"
        limits = self.get_limits()

        with self._lock:
            status = self._build_status_unlocked(sid, now, limits)

            if not is_ai_call or not limits["enabled"]:
                status["allowed"] = True
                status["reason"] = "rule_based_exempt" if not is_ai_call else "quota_disabled"
                return True, status

            if status["global_cap_reached"]:
                status["allowed"] = False
                status["reason"] = "global_daily_cap"
                status["http_status"] = 503
                status["message"] = status["maintenance_message"]
                return False, status

            if status["session_limit_reached"]:
                status["allowed"] = False
                status["reason"] = "session_quota_exceeded"
                status["http_status"] = 429
                status["message"] = status["session_limit_message"]
                return False, status

            # Record consumption
            self._session_timestamps.setdefault(sid, []).append(now)
            day_key = self._utc_day_key(now)
            self._global_daily_counts[day_key] = self._global_daily_counts.get(day_key, 0) + 1

            updated = self._build_status_unlocked(sid, now, limits)
            updated["allowed"] = True
            updated["reason"] = "ok"
            return True, updated

    def reset(self) -> None:
        """Clears all tracked session and global daily counts (for tests)."""
        with self._lock:
            self._session_timestamps.clear()
            self._global_daily_counts.clear()


ai_quota_manager = AIQuotaManager()


def get_flask_quota_session_id() -> str:
    """Returns a stable session identifier from Flask's session."""
    try:
        from flask import session as flask_session
        sid = flask_session.get("ai_quota_session_id") or flask_session.get("user_id")
        if not sid:
            sid = f"sess-{uuid.uuid4().hex[:16]}"
            flask_session["ai_quota_session_id"] = sid
        return str(sid)
    except Exception:
        return "anonymous"
