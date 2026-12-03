"""
In-App 'What's New' Changelog Service (#1150)
==============================================
Loads, validates, and sorts dated product updates from `data/changelog.json`,
and tracks each user's (or anonymous session's) last seen entry ID so new
releases surface a compact footer badge until opened.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, MutableMapping, Optional, Tuple

from db.connection import get_connection, transaction

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHANGELOG_PATH = _PROJECT_ROOT / "data" / "changelog.json"
DEFAULT_SCHEMA_PATH = _PROJECT_ROOT / "data" / "schemas" / "changelog.schema.json"

ALLOWED_CATEGORIES = (
    "New Feature",
    "Improvement",
    "Security & Privacy",
    "Fix",
)
_ID_RE = re.compile(r"^[a-z0-9-]+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SESSION_LAST_SEEN_KEY = "whats_new_last_seen_id"


def ensure_changelog_table(cursor: Any) -> None:
    """Ensures per-user changelog read state table exists."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS changelog_user_state (
            user_id TEXT PRIMARY KEY,
            last_seen_entry_id TEXT NOT NULL,
            seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


def _is_safe_entry_link(link: Any) -> bool:
    if link is None:
        return True
    if not isinstance(link, str) or not link.strip():
        return False
    stripped = link.strip()
    if stripped.startswith("/") and not stripped.startswith("//"):
        return True
    if stripped.startswith("https://") or stripped.startswith("http://"):
        return True
    return False


def validate_changelog_data(
    payload: Any,
    *,
    require_newest_first: bool = True,
) -> Tuple[bool, List[str]]:
    """
    Validates parsed changelog JSON payload format, required fields, ISO dates,
    unique IDs, safe links, and newest-first ordering.
    """
    errors: List[str] = []

    if isinstance(payload, dict):
        allowed_root_keys = {"$schema", "version", "description", "entries"}
        unknown_root = set(payload.keys()) - allowed_root_keys
        if unknown_root:
            errors.append(f"Unexpected root keys: {sorted(unknown_root)}")
        version = payload.get("version")
        if not isinstance(version, str) or not version.strip():
            errors.append("Root field 'version' must be a non-empty string.")
        entries = payload.get("entries")
    elif isinstance(payload, list):
        entries = payload
    else:
        return False, ["Changelog JSON must be an object containing 'entries'."]

    if not isinstance(entries, list) or len(entries) == 0:
        return False, errors + ["Field 'entries' must be a non-empty array."]

    seen_ids = set()
    parsed_dates: List[date] = []
    allowed_entry_keys = {"id", "date", "title", "category", "summary", "link"}

    for idx, entry in enumerate(entries):
        prefix = f"entries[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        unknown_keys = set(entry.keys()) - allowed_entry_keys
        if unknown_keys:
            errors.append(f"{prefix} contains unexpected keys: {sorted(unknown_keys)}")

        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not _ID_RE.match(entry_id) or not (3 <= len(entry_id) <= 80):
            errors.append(f"{prefix}.id must be 3-80 lowercase alphanumeric/hyphen chars.")
        elif entry_id in seen_ids:
            errors.append(f"Duplicate entry id '{entry_id}' at {prefix}.")
        else:
            seen_ids.add(entry_id)

        raw_date = entry.get("date")
        if not isinstance(raw_date, str) or not _DATE_RE.match(raw_date):
            errors.append(f"{prefix}.date must match YYYY-MM-DD.")
        else:
            try:
                parsed_dates.append(date.fromisoformat(raw_date))
            except ValueError:
                errors.append(f"{prefix}.date '{raw_date}' is not a valid calendar date.")

        title = entry.get("title")
        if not isinstance(title, str) or not (3 <= len(title.strip()) <= 160):
            errors.append(f"{prefix}.title must be 3-160 characters.")

        category = entry.get("category")
        if category not in ALLOWED_CATEGORIES:
            errors.append(f"{prefix}.category must be one of {ALLOWED_CATEGORIES}.")

        summary = entry.get("summary")
        if not isinstance(summary, str) or not (10 <= len(summary.strip()) <= 500):
            errors.append(f"{prefix}.summary must be 10-500 characters.")

        if "link" in entry and not _is_safe_entry_link(entry.get("link")):
            errors.append(f"{prefix}.link must be a relative '/...' path or http(s) URL.")

    if require_newest_first and len(parsed_dates) == len(entries):
        for idx in range(1, len(parsed_dates)):
            if parsed_dates[idx] > parsed_dates[idx - 1]:
                errors.append(
                    f"entries[{idx}] date ({parsed_dates[idx].isoformat()}) is newer than "
                    f"entries[{idx - 1}] ({parsed_dates[idx - 1].isoformat()}); keep entries newest first."
                )

    return len(errors) == 0, errors


def validate_changelog_file(
    changelog_path: Optional[Path] = None,
    schema_path: Optional[Path] = None,
) -> Tuple[bool, List[str]]:
    """Validates `data/changelog.json` on disk (and against JSON schema if jsonschema is available)."""
    target_path = Path(changelog_path or DEFAULT_CHANGELOG_PATH)
    target_schema = Path(schema_path or DEFAULT_SCHEMA_PATH)

    if not target_path.exists():
        return False, [f"Changelog file not found: {target_path}"]

    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, [f"Failed to parse {target_path}: {exc}"]

    ok, errors = validate_changelog_data(payload, require_newest_first=True)

    if target_schema.exists():
        try:
            import jsonschema  # type: ignore

            schema_obj = json.loads(target_schema.read_text(encoding="utf-8"))
            jsonschema.validate(instance=payload, schema=schema_obj)
        except ImportError:
            pass
        except Exception as exc:
            errors.append(f"JSON Schema validation error: {exc}")
            ok = False

    return ok and len(errors) == 0, errors


def load_changelog_entries(changelog_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """
    Loads changelog entries sorted strictly newest-first by `(date, id)`.
    Returns an empty list on missing/corrupt files so pages never fail to render.
    """
    target_path = Path(changelog_path or DEFAULT_CHANGELOG_PATH)
    if not target_path.exists():
        return []

    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning(f"Could not read changelog file {target_path}: {exc}")
        return []

    raw_entries = payload.get("entries", []) if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])
    cleaned: List[Dict[str, Any]] = []
    for item in raw_entries:
        if not isinstance(item, dict):
            continue
        entry_id = str(item.get("id") or "").strip()
        raw_date = str(item.get("date") or "").strip()
        title = str(item.get("title") or "").strip()
        summary = str(item.get("summary") or "").strip()
        category = str(item.get("category") or "Improvement").strip()
        if not entry_id or not raw_date or not title or not summary:
            continue
        try:
            date.fromisoformat(raw_date)
        except ValueError:
            continue
        link = item.get("link")
        safe_link = link.strip() if _is_safe_entry_link(link) and isinstance(link, str) else None
        cleaned.append({
            "id": entry_id,
            "date": raw_date,
            "title": title,
            "category": category if category in ALLOWED_CATEGORIES else "Improvement",
            "summary": summary,
            "link": safe_link,
        })

    cleaned.sort(key=lambda e: (e["date"], e["id"]), reverse=True)
    return cleaned


def get_last_seen_entry_id(
    user_id: Optional[str] = None,
    session: Optional[MutableMapping[str, Any]] = None,
    db_path: Optional[str] = None,
) -> Optional[str]:
    """Reads the last seen changelog entry ID for an authenticated user or browser session."""
    clean_uid = str(user_id).strip() if user_id else ""
    if clean_uid and clean_uid != "demo_visitor":
        try:
            with get_connection(db_path) as conn:
                cursor = conn.cursor()
                ensure_changelog_table(cursor)
                conn.commit()
                cursor.execute(
                    "SELECT last_seen_entry_id FROM changelog_user_state WHERE user_id = ?",
                    (clean_uid,),
                )
                row = cursor.fetchone()
                if row is not None and row[0]:
                    return str(row[0])
        except Exception as exc:
            logger.debug(f"Could not read changelog state for user '{clean_uid}': {exc}")

    if session is not None:
        val = session.get(SESSION_LAST_SEEN_KEY)
        if isinstance(val, str) and val.strip():
            return val.strip()

    return None


def mark_changelog_seen(
    entry_id: Optional[str] = None,
    *,
    user_id: Optional[str] = None,
    session: Optional[MutableMapping[str, Any]] = None,
    changelog_path: Optional[Path] = None,
    db_path: Optional[str] = None,
) -> Optional[str]:
    """
    Marks `entry_id` (defaulting to the newest entry) as seen for the user/session.
    Returns the saved entry ID or None when no changelog entries exist.
    """
    entries = load_changelog_entries(changelog_path=changelog_path)
    if not entries:
        return None

    valid_ids = {e["id"] for e in entries}
    target_id = str(entry_id).strip() if entry_id and str(entry_id).strip() in valid_ids else entries[0]["id"]

    clean_uid = str(user_id).strip() if user_id else ""
    if clean_uid and clean_uid != "demo_visitor":
        now_iso = datetime.now(timezone.utc).isoformat()
        try:
            with transaction(db_path) as cursor:
                ensure_changelog_table(cursor)
                cursor.execute(
                    """
                    INSERT INTO changelog_user_state (user_id, last_seen_entry_id, seen_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        last_seen_entry_id = excluded.last_seen_entry_id,
                        seen_at = excluded.seen_at
                    """,
                    (clean_uid, target_id, now_iso),
                )
        except Exception as exc:
            logger.debug(f"Could not persist changelog state for user '{clean_uid}': {exc}")

    if session is not None:
        session[SESSION_LAST_SEEN_KEY] = target_id

    return target_id


def get_whats_new_state(
    user_id: Optional[str] = None,
    session: Optional[MutableMapping[str, Any]] = None,
    changelog_path: Optional[Path] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns newest-first changelog entries alongside per-user unseen status and count.
    """
    entries = load_changelog_entries(changelog_path=changelog_path)
    latest_entry_id = entries[0]["id"] if entries else None
    last_seen_id = get_last_seen_entry_id(user_id=user_id, session=session, db_path=db_path)

    if not entries:
        return {
            "entries": [],
            "latest_entry_id": None,
            "last_seen_entry_id": last_seen_id,
            "unseen_count": 0,
            "has_unseen": False,
        }

    if last_seen_id:
        seen_idx = next((idx for idx, item in enumerate(entries) if item["id"] == last_seen_id), None)
        unseen_count = seen_idx if seen_idx is not None else len(entries)
    else:
        unseen_count = len(entries)

    annotated_entries = [
        {**entry, "is_unseen": idx < unseen_count}
        for idx, entry in enumerate(entries)
    ]

    return {
        "entries": annotated_entries,
        "latest_entry_id": latest_entry_id,
        "last_seen_entry_id": last_seen_id,
        "unseen_count": unseen_count,
        "has_unseen": unseen_count > 0,
    }
