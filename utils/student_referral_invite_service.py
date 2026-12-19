"""
Student Personal Invite Link & Privacy-Safe Referral Count Service (#2223)
========================================================================
Generates a stable invite link per student, increments the signup count at most
once per new non-self account registration, exposes only aggregate signup counts
on the profile (zero PII of invited users), and cleans up on account deletion.
"""

from __future__ import annotations

import secrets
import sqlite3
import uuid
from typing import Any, Dict, Optional

from db.connection import get_connection as get_db_connection


def _ensure_referral_tables(cursor: sqlite3.Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_referral_codes (
            student_id TEXT PRIMARY KEY,
            invite_code TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_referral_signups (
            id TEXT PRIMARY KEY,
            referrer_student_id TEXT NOT NULL,
            invitee_student_id TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_srs_referrer "
        "ON student_referral_signups(referrer_student_id, created_at DESC)"
    )


def _table_exists(cursor: sqlite3.Cursor, table_name: str) -> bool:
    cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    )
    return cursor.fetchone() is not None


def get_or_create_student_invite_code(student_id: str) -> str:
    """Return a persistent, stable invite code for ``student_id``."""
    sid = str(student_id or "").strip()
    if not sid:
        raise ValueError("student_id is required to generate an invite link.")

    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_referral_tables(cursor)
        cursor.execute(
            "SELECT invite_code FROM student_referral_codes WHERE student_id = ?",
            (sid,),
        )
        row = cursor.fetchone()
        if row:
            return str(row["invite_code"])

        candidate = f"ref_{secrets.token_hex(6)}"
        cursor.execute(
            """
            INSERT INTO student_referral_codes (student_id, invite_code)
            VALUES (?, ?)
            ON CONFLICT(student_id) DO NOTHING
            """,
            (sid, candidate),
        )
        conn.commit()
        cursor.execute(
            "SELECT invite_code FROM student_referral_codes WHERE student_id = ?",
            (sid,),
        )
        final_row = cursor.fetchone()
    return str(final_row["invite_code"])


def build_student_invite_url(base_url: str, invite_code: str) -> str:
    """Format the full shareable registration link containing ``?ref=<invite_code>``."""
    code = str(invite_code or "").strip()
    clean_base = str(base_url or "").strip().rstrip("/")
    if clean_base:
        return f"{clean_base}/register?ref={code}"
    return f"/register?ref={code}"


def resolve_referrer_by_invite_code(invite_code: str) -> Optional[str]:
    """Resolve owning ``student_id`` for a classmate invite code, or None."""
    clean_code = str(invite_code or "").strip()
    if not clean_code:
        return None
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_referral_tables(cursor)
        cursor.execute(
            "SELECT student_id FROM student_referral_codes WHERE invite_code = ?",
            (clean_code,),
        )
        row = cursor.fetchone()
    return str(row["student_id"]) if row else None


def get_student_invite_summary(
    student_id: str,
    *,
    base_url: str = "",
) -> Dict[str, Any]:
    """
    Return the student's stable invite link and aggregate signup count only.
    Never queries or returns personal details of invited classmates.
    """
    sid = str(student_id or "").strip()
    code = get_or_create_student_invite_code(sid)
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_referral_tables(cursor)
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM student_referral_signups WHERE referrer_student_id = ?",
            (sid,),
        )
        row = cursor.fetchone()
    count = int(row["cnt"] if row else 0)
    return {
        "invite_code": code,
        "invite_url": build_student_invite_url(base_url, code),
        "signup_count": count,
    }


def record_referral_signup(
    invite_code: str,
    new_student_id: str,
    *,
    new_email: str = "",
    active_session_student_id: str = "",
) -> Dict[str, Any]:
    """
    Record a single signup through ``invite_code`` for ``new_student_id``.
    Rejects self-referrals and counts each new account at most once.
    """
    clean_code = str(invite_code or "").strip()
    new_sid = str(new_student_id or "").strip()
    if not clean_code or not new_sid:
        return {"recorded": False, "reason": "missing_input"}

    referrer_id = resolve_referrer_by_invite_code(clean_code)
    if not referrer_id:
        return {"recorded": False, "reason": "invalid_code"}

    if referrer_id == new_sid:
        return {"recorded": False, "reason": "self_referral"}

    if active_session_student_id and str(active_session_student_id).strip() == referrer_id:
        return {"recorded": False, "reason": "self_referral"}

    norm_new_email = str(new_email or "").strip().lower()
    if norm_new_email:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            if _table_exists(cursor, "users"):
                cursor.execute("SELECT email FROM users WHERE id = ?", (referrer_id,))
                ref_user = cursor.fetchone()
                if ref_user and str(ref_user["email"] or "").strip().lower() == norm_new_email:
                    return {"recorded": False, "reason": "self_referral"}

    signup_id = f"srs_{uuid.uuid4().hex[:12]}"
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_referral_tables(cursor)
        cursor.execute(
            """
            INSERT INTO student_referral_signups (id, referrer_student_id, invitee_student_id)
            VALUES (?, ?, ?)
            ON CONFLICT(invitee_student_id) DO NOTHING
            """,
            (signup_id, referrer_id, new_sid),
        )
        conn.commit()
        inserted = cursor.rowcount > 0

    return {
        "recorded": inserted,
        "referrer_student_id": referrer_id if inserted else None,
        "reason": "recorded" if inserted else "already_counted",
    }


def purge_student_referral_data(student_id: str) -> int:
    """Remove personal invite code and referral signup counts for ``student_id``."""
    sid = str(student_id or "").strip()
    if not sid:
        return 0
    removed = 0
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_referral_tables(cursor)
        cursor.execute("DELETE FROM student_referral_codes WHERE student_id = ?", (sid,))
        removed += cursor.rowcount
        cursor.execute(
            "DELETE FROM student_referral_signups WHERE referrer_student_id = ? OR invitee_student_id = ?",
            (sid, sid),
        )
        removed += cursor.rowcount
        conn.commit()
    return removed
