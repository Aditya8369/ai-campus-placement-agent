"""
Short-lived Application Stage Undo Store.
=========================================
Provides one-time, time-limited undo tokens so students can revert an
accidental application-stage change without modifying any other application details.
"""

import secrets
import time
from typing import Any, Dict, Optional, Tuple

STAGE_UNDO_TTL_SECONDS = 30
_STAGE_UNDO_STORE: Dict[str, Dict[str, Any]] = {}


def _evict_expired_tokens(now: Optional[float] = None) -> None:
    current_time = now if now is not None else time.time()
    expired = [tok for tok, entry in _STAGE_UNDO_STORE.items() if entry["expires_at"] <= current_time]
    for tok in expired:
        _STAGE_UNDO_STORE.pop(tok, None)


def create_stage_undo_token(
    app_id: str,
    student_id: str,
    previous_status: str,
    new_status: str,
    ttl_seconds: int = STAGE_UNDO_TTL_SECONDS,
) -> Dict[str, Any]:
    """Creates a short-lived, one-time undo token for a stage transition."""
    now = time.time()
    _evict_expired_tokens(now)
    token = secrets.token_urlsafe(24)
    _STAGE_UNDO_STORE[token] = {
        "app_id": str(app_id),
        "student_id": str(student_id),
        "previous_status": previous_status,
        "new_status": new_status,
        "created_at": now,
        "expires_at": now + max(1, int(ttl_seconds)),
    }
    return {
        "undo_token": token,
        "previous_status": previous_status,
        "expires_in_seconds": max(1, int(ttl_seconds)),
    }


def consume_stage_undo_token(
    undo_token: str,
    app_id: str,
    student_id: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Validates and consumes a one-time undo token.
    Enforces expiration and student/application ownership.
    """
    now = time.time()
    _evict_expired_tokens(now)

    token = (undo_token or "").strip()
    if not token:
        return None, "Undo token is required."

    entry = _STAGE_UNDO_STORE.get(token)
    if not entry:
        return None, "Undo window has expired or token is invalid."

    if entry["app_id"] != str(app_id) or entry["student_id"] != str(student_id):
        return None, "Undo token does not match this application or student."

    _STAGE_UNDO_STORE.pop(token, None)
    return entry, None
