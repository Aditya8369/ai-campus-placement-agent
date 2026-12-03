"""
Two-Factor Authentication Policy & Rate-Limiting Helpers (#993)
===============================================================
Provides admin-configurable 2FA enforcement for admin accounts and brute-force
throttling for TOTP setup, verification, and disable operations.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from typing import Tuple

_ADMIN_2FA_KEY = "require_admin_2fa"


def _get_connection() -> sqlite3.Connection:
    """Resolve SQLite connection lazily via utils.database."""
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_security_settings_table(conn: sqlite3.Connection) -> None:
    """Ensure security_settings table exists before reading or writing policy settings."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS security_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_by TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()


def is_admin_2fa_required() -> bool:
    """
    Determine whether admins are required to configure 2FA.
    Precedence:
      1. Explicit Flask app config `REQUIRE_ADMIN_2FA` when set to a bool.
      2. Persisted `security_settings` database setting (`require_admin_2fa`).
      3. `REQUIRE_ADMIN_2FA` environment / config.py default (False).
    """
    try:
        from flask import current_app, has_app_context

        if has_app_context() and "REQUIRE_ADMIN_2FA" in current_app.config:
            val = current_app.config.get("REQUIRE_ADMIN_2FA")
            if isinstance(val, bool):
                return val
    except Exception:
        pass

    try:
        conn = _get_connection()
        try:
            ensure_security_settings_table(conn)
            row = conn.execute(
                "SELECT setting_value FROM security_settings WHERE setting_key = ?",
                (_ADMIN_2FA_KEY,),
            ).fetchone()
            if row is not None:
                return str(row[0]).strip().lower() in ("true", "1", "yes", "on")
        finally:
            conn.close()
    except Exception:
        pass

    try:
        import config

        if hasattr(config, "REQUIRE_ADMIN_2FA"):
            return bool(config.REQUIRE_ADMIN_2FA)
    except Exception:
        pass

    return os.getenv("REQUIRE_ADMIN_2FA", "false").strip().lower() in (
        "true",
        "1",
        "yes",
        "on",
    )


def set_admin_2fa_required(required: bool, updated_by: str = "admin") -> bool:
    """Persist the admin-required 2FA policy flag and return the saved boolean state."""
    normalized = bool(required)
    val_str = "true" if normalized else "false"
    now_iso = datetime.now(timezone.utc).isoformat()

    conn = _get_connection()
    try:
        ensure_security_settings_table(conn)
        conn.execute(
            """
            INSERT INTO security_settings (setting_key, setting_value, updated_by, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET
                setting_value = excluded.setting_value,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            (_ADMIN_2FA_KEY, val_str, str(updated_by or "admin"), now_iso),
        )
        conn.commit()
    finally:
        conn.close()

    return normalized


def check_two_factor_rate_limit(
    scope: str,
    identifier: str,
    max_attempts: int = 5,
    window_seconds: int = 300,
) -> Tuple[bool, float]:
    """
    Enforce sliding-window rate limiting on sensitive 2FA verification endpoints.
    Returns (is_allowed, reset_seconds).
    """
    force_in_tests = False
    try:
        from flask import current_app, has_app_context

        if has_app_context():
            force_in_tests = bool(current_app.config.get("ENFORCE_2FA_RATE_LIMIT"))
    except Exception:
        pass

    if not force_in_tests:
        env_enabled = os.getenv("RATE_LIMIT_ENABLED")
        if env_enabled is not None and env_enabled.strip().lower() in (
            "false",
            "0",
            "no",
            "off",
        ):
            return True, 0.0
        try:
            import config

            if hasattr(config, "RATE_LIMIT_ENABLED") and not config.RATE_LIMIT_ENABLED:
                return True, 0.0
        except Exception:
            pass

    from utils.rate_limiter import limiter

    allowed, _, reset_seconds = limiter.is_allowed(
        key=f"2fa:{scope}:{identifier}",
        max_requests=max_attempts,
        window_seconds=window_seconds,
    )
    return allowed, float(reset_seconds)
