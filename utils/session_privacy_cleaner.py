"""Automatic inactivity session cleaner and manual data-wipe utilities (#1386)."""

from __future__ import annotations

import os
from pathlib import Path
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional


DEFAULT_TIMEOUT_SECONDS = 1800
DEFAULT_WARNING_SECONDS = 120

SENSITIVE_SESSION_KEYS = (
    "extracted_resume_text",
    "resume_text",
    "analysis_results",
    "last_analysis_id",
    "notes",
    "prep_notes",
    "session_resume_compare",
    "uploaded_file_uuid",
    "uploaded_file_paths",
    "active_target_role",
)


def get_inactivity_config(
    environ: Optional[Mapping[str, str]] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> Dict[str, int]:
    """Resolve configurable inactivity timeout and warning lead time in seconds."""
    env = os.environ if environ is None else environ

    def _read_int(key: str, default: int) -> int:
        raw = env.get(key)
        if raw is None or str(raw).strip() == "":
            return default
        try:
            return max(1, int(raw))
        except (TypeError, ValueError):
            return default

    cfg = {
        "timeout_seconds": _read_int("SESSION_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS),
        "warning_seconds": _read_int("SESSION_WARNING_SECONDS", DEFAULT_WARNING_SECONDS),
    }
    if overrides:
        if overrides.get("timeout_seconds") is not None:
            cfg["timeout_seconds"] = max(1, int(overrides["timeout_seconds"]))
        if overrides.get("warning_seconds") is not None:
            cfg["warning_seconds"] = max(0, int(overrides["warning_seconds"]))
    return cfg


def clear_session_data(
    session_data: Dict[str, Any],
    *,
    memory_store: Optional[Dict[str, Any]] = None,
    file_paths: Optional[Iterable[Any]] = None,
    file_uuids: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """
    Clear uploaded resume text, analysis results, notes, and temporary files
    from both memory and disk.
    """
    removed_keys: List[str] = []
    files_deleted = 0

    # Collect any tracked file paths/UUIDs from session before wiping
    tracked_paths = list(file_paths or [])
    if isinstance(session_data.get("uploaded_file_paths"), list):
        tracked_paths.extend(session_data.get("uploaded_file_paths", []))

    tracked_uuids = list(file_uuids or [])
    if session_data.get("uploaded_file_uuid"):
        tracked_uuids.append(str(session_data["uploaded_file_uuid"]))

    for key in SENSITIVE_SESSION_KEYS:
        if key in session_data:
            session_data.pop(key, None)
            removed_keys.append(key)

    session_data.pop("last_activity", None)

    if memory_store is not None:
        memory_store.clear()

    for raw_path in tracked_paths:
        if not raw_path:
            continue
        try:
            p = Path(str(raw_path))
            if p.is_file():
                p.unlink()
                files_deleted += 1
        except Exception:
            pass

    for uid in tracked_uuids:
        if not uid:
            continue
        try:
            from utils.cleanup import cleanup_temporary_upload
            files_deleted += cleanup_temporary_upload(file_uuid=str(uid))
        except Exception:
            pass

    return {
        "cleared": True,
        "removed_keys": removed_keys,
        "files_deleted": files_deleted,
    }


def extend_session(
    session_data: Dict[str, Any],
    *,
    now: Optional[float] = None,
) -> float:
    """Refresh ``last_activity`` timestamp so dismissing the warning extends the session."""
    ts = time.time() if now is None else float(now)
    session_data["last_activity"] = ts
    return ts


def check_and_enforce_inactivity(
    session_data: Dict[str, Any],
    *,
    memory_store: Optional[Dict[str, Any]] = None,
    now: Optional[float] = None,
    timeout_seconds: Optional[int] = None,
    warning_seconds: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Check session inactivity against ``timeout_seconds``.

    If elapsed inactivity >= ``timeout_seconds``, clears all resume content,
    results, notes, and temporary files from memory and disk.
    """
    cfg = get_inactivity_config(
        overrides={
            "timeout_seconds": timeout_seconds,
            "warning_seconds": warning_seconds,
        }
    )
    timeout = cfg["timeout_seconds"]
    warning = cfg["warning_seconds"]
    current_ts = time.time() if now is None else float(now)

    last_activity = session_data.get("last_activity")
    if last_activity is None:
        session_data["last_activity"] = current_ts
        return {
            "cleared": False,
            "show_warning": False,
            "remaining_seconds": timeout,
            "timeout_seconds": timeout,
            "warning_seconds": warning,
        }

    elapsed = max(0.0, current_ts - float(last_activity))
    if elapsed >= timeout:
        clear_result = clear_session_data(session_data, memory_store=memory_store)
        return {
            "cleared": True,
            "reason": "inactivity_timeout",
            "show_warning": False,
            "remaining_seconds": 0,
            "timeout_seconds": timeout,
            "warning_seconds": warning,
            **clear_result,
        }

    remaining = max(0, int(round(timeout - elapsed)))
    return {
        "cleared": False,
        "show_warning": remaining <= warning,
        "remaining_seconds": remaining,
        "timeout_seconds": timeout,
        "warning_seconds": warning,
    }
