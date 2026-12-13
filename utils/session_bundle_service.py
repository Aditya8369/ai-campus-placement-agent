"""
Session Bundle Export, Import, Validation & Migration Service
=============================================================
Bundles session-backed student data (trackers, journals, checklists,
progress, and settings) into a single versioned JSON export file with
SHA-256 tamper detection, schema migration from older versions (v1 -> v2),
merge vs. replace import modes, and default exclusion of resume text.
"""

import copy
import datetime
import hashlib
import json
from typing import Any, Dict, List, MutableMapping, Optional, Tuple

CURRENT_SCHEMA_VERSION = 2
RESUME_PRIVACY_NOTE = (
    "Resume text is excluded from this export by default to protect your privacy."
)

SESSION_KEYS = {
    "trackers": "session_trackers",
    "journals": "session_journals",
    "checklists": "document_checklist_state",
    "progress": "session_progress",
    "settings": "session_profile_defaults",
}


def _compute_integrity_hash(schema_version: int, data: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {"schema_version": schema_version, "data": data},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _extract_current_bundle_data(
    session_store: MutableMapping[str, Any],
    include_resume_text: bool = False,
) -> Dict[str, Any]:
    trackers = list(session_store.get(SESSION_KEYS["trackers"]) or [])
    journals = list(session_store.get(SESSION_KEYS["journals"]) or [])

    raw_checklists = session_store.get(SESSION_KEYS["checklists"])
    checklists = (
        copy.deepcopy(raw_checklists)
        if isinstance(raw_checklists, dict)
        else {"checked_ids": [], "custom_items": []}
    )

    raw_progress = session_store.get(SESSION_KEYS["progress"])
    progress = copy.deepcopy(raw_progress) if isinstance(raw_progress, dict) else {}

    raw_settings = session_store.get(SESSION_KEYS["settings"])
    settings = copy.deepcopy(raw_settings) if isinstance(raw_settings, dict) else {}

    data: Dict[str, Any] = {
        "trackers": trackers,
        "journals": journals,
        "checklists": checklists,
        "progress": progress,
        "settings": settings,
    }

    if include_resume_text:
        resume_text = session_store.get("resume_text") or ""
        if isinstance(resume_text, str) and resume_text.strip():
            data["resume_text"] = resume_text

    return data


def export_session_bundle(
    session_store: MutableMapping[str, Any],
    include_resume_text: bool = False,
) -> Dict[str, Any]:
    """Build a versioned, integrity-checked export bundle from session_store."""
    data = _extract_current_bundle_data(
        session_store, include_resume_text=include_resume_text
    )
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "resume_text_included": bool(include_resume_text and "resume_text" in data),
        "privacy_note": RESUME_PRIVACY_NOTE,
        "data": data,
        "integrity_sha256": _compute_integrity_hash(CURRENT_SCHEMA_VERSION, data),
    }


def _migrate_v1_to_v2(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """Migrate a schema_version=1 payload to schema_version=2."""
    trackers = raw_data.get("trackers")
    if trackers is None:
        trackers = raw_data.get("applications_tracker") or []
    if not isinstance(trackers, list):
        raise ValueError("v1 'trackers' must be a list.")

    raw_journals = raw_data.get("journals")
    if raw_journals is None:
        raw_journals = raw_data.get("journal_entries") or []
    if not isinstance(raw_journals, list):
        raise ValueError("v1 'journals' must be a list.")
    migrated_journals: List[Dict[str, Any]] = []
    for idx, entry in enumerate(raw_journals):
        if isinstance(entry, str):
            migrated_journals.append({"id": f"migrated_j_{idx + 1}", "text": entry})
        elif isinstance(entry, dict):
            migrated_journals.append(copy.deepcopy(entry))
        else:
            raise ValueError("v1 journal entry must be a string or object.")

    raw_checklists = raw_data.get("checklists")
    if isinstance(raw_checklists, list):
        checklists = {"checked_ids": [str(x) for x in raw_checklists], "custom_items": []}
    elif isinstance(raw_checklists, dict):
        checklists = {
            "checked_ids": list(raw_checklists.get("checked_ids") or []),
            "custom_items": list(raw_checklists.get("custom_items") or []),
        }
    elif raw_checklists is None:
        ticks = raw_data.get("checklist_ticks") or []
        checklists = {"checked_ids": [str(x) for x in ticks], "custom_items": []}
    else:
        raise ValueError("v1 'checklists' has invalid format.")

    progress = raw_data.get("progress")
    if progress is None:
        progress = {}
    if not isinstance(progress, dict):
        raise ValueError("v1 'progress' must be an object.")

    settings = raw_data.get("settings")
    if settings is None:
        settings = {}
    if not isinstance(settings, dict):
        raise ValueError("v1 'settings' must be an object.")

    migrated: Dict[str, Any] = {
        "trackers": copy.deepcopy(trackers),
        "journals": migrated_journals,
        "checklists": checklists,
        "progress": copy.deepcopy(progress),
        "settings": copy.deepcopy(settings),
    }
    if isinstance(raw_data.get("resume_text"), str):
        migrated["resume_text"] = raw_data["resume_text"]
    return migrated


def _validate_v2_data(data: Any) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Bundle 'data' must be a JSON object.")

    trackers = data.get("trackers")
    if not isinstance(trackers, list):
        raise ValueError("'data.trackers' must be a list.")

    journals = data.get("journals")
    if not isinstance(journals, list):
        raise ValueError("'data.journals' must be a list.")

    checklists = data.get("checklists")
    if not isinstance(checklists, dict):
        raise ValueError("'data.checklists' must be an object.")
    checked_ids = checklists.get("checked_ids", [])
    custom_items = checklists.get("custom_items", [])
    if not isinstance(checked_ids, list) or not isinstance(custom_items, list):
        raise ValueError("'data.checklists.checked_ids' and 'custom_items' must be lists.")

    progress = data.get("progress")
    if not isinstance(progress, dict):
        raise ValueError("'data.progress' must be an object.")

    settings = data.get("settings")
    if not isinstance(settings, dict):
        raise ValueError("'data.settings' must be an object.")

    validated = {
        "trackers": copy.deepcopy(trackers),
        "journals": copy.deepcopy(journals),
        "checklists": {
            "checked_ids": [str(x) for x in checked_ids],
            "custom_items": copy.deepcopy(custom_items),
        },
        "progress": copy.deepcopy(progress),
        "settings": copy.deepcopy(settings),
    }
    if "resume_text" in data:
        if not isinstance(data["resume_text"], str):
            raise ValueError("'data.resume_text' must be a string.")
        validated["resume_text"] = data["resume_text"]
    return validated


def _merge_list_by_id(existing: List[Any], incoming: List[Any]) -> List[Any]:
    merged = copy.deepcopy(existing)
    seen_ids = {
        item.get("id")
        for item in merged
        if isinstance(item, dict) and item.get("id") is not None
    }
    for item in incoming:
        if isinstance(item, dict) and item.get("id") is not None:
            if item["id"] not in seen_ids:
                merged.append(copy.deepcopy(item))
                seen_ids.add(item["id"])
        elif item not in merged:
            merged.append(copy.deepcopy(item))
    return merged


def import_session_bundle(
    raw_json: str,
    session_store: MutableMapping[str, Any],
    mode: str = "merge",
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Validate, verify integrity, migrate (if older schema_version), and restore
    a session bundle using 'merge' or 'replace' mode.
    On any error, returns (False, error_message, None) without modifying session_store.
    """
    clean_mode = (mode or "merge").strip().lower()
    if clean_mode not in ("merge", "replace"):
        return False, "Import mode must be 'merge' or 'replace'.", None

    if not raw_json or not isinstance(raw_json, str):
        return False, "Import payload is empty.", None

    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        return False, f"Invalid JSON: {exc.msg}", None

    if not isinstance(parsed, dict):
        return False, "Bundle root must be a JSON object.", None

    schema_version = parsed.get("schema_version")
    if not isinstance(schema_version, int) or isinstance(schema_version, bool):
        return False, "Missing or invalid 'schema_version'.", None
    if schema_version < 1 or schema_version > CURRENT_SCHEMA_VERSION:
        return (
            False,
            f"Unsupported schema_version '{schema_version}' (supported: 1..{CURRENT_SCHEMA_VERSION}).",
            None,
        )

    raw_data = parsed.get("data")
    if not isinstance(raw_data, dict):
        return False, "Bundle 'data' must be an object.", None

    provided_hash = parsed.get("integrity_sha256")
    if provided_hash is not None:
        if not isinstance(provided_hash, str) or len(provided_hash) != 64:
            return False, "Malformed 'integrity_sha256' checksum.", None
        expected_hash = _compute_integrity_hash(schema_version, raw_data)
        if provided_hash != expected_hash:
            return (
                False,
                "Bundle integrity check failed: file appears tampered or corrupted.",
                None,
            )

    try:
        if schema_version == 1:
            normalized_data = _migrate_v1_to_v2(raw_data)
        else:
            normalized_data = _validate_v2_data(raw_data)
    except ValueError as exc:
        return False, str(exc), None

    # Apply atomically only after full validation succeeds
    if clean_mode == "replace":
        session_store[SESSION_KEYS["trackers"]] = normalized_data["trackers"]
        session_store[SESSION_KEYS["journals"]] = normalized_data["journals"]
        session_store[SESSION_KEYS["checklists"]] = normalized_data["checklists"]
        session_store[SESSION_KEYS["progress"]] = normalized_data["progress"]
        session_store[SESSION_KEYS["settings"]] = normalized_data["settings"]
        if "resume_text" in normalized_data:
            session_store["resume_text"] = normalized_data["resume_text"]
    else:
        cur = _extract_current_bundle_data(session_store, include_resume_text=False)
        session_store[SESSION_KEYS["trackers"]] = _merge_list_by_id(
            cur["trackers"], normalized_data["trackers"]
        )
        session_store[SESSION_KEYS["journals"]] = _merge_list_by_id(
            cur["journals"], normalized_data["journals"]
        )

        merged_checked = list(
            dict.fromkeys(
                [str(x) for x in cur["checklists"].get("checked_ids", [])]
                + [str(x) for x in normalized_data["checklists"].get("checked_ids", [])]
            )
        )
        merged_custom = _merge_list_by_id(
            cur["checklists"].get("custom_items", []),
            normalized_data["checklists"].get("custom_items", []),
        )
        session_store[SESSION_KEYS["checklists"]] = {
            "checked_ids": merged_checked,
            "custom_items": merged_custom,
        }

        merged_progress = copy.deepcopy(cur["progress"])
        merged_progress.update(normalized_data["progress"])
        session_store[SESSION_KEYS["progress"]] = merged_progress

        merged_settings = copy.deepcopy(cur["settings"])
        for k, v in normalized_data["settings"].items():
            if v not in (None, "", [], {}):
                merged_settings[k] = copy.deepcopy(v)
            elif k not in merged_settings:
                merged_settings[k] = copy.deepcopy(v)
        session_store[SESSION_KEYS["settings"]] = merged_settings

        if "resume_text" in normalized_data and not session_store.get("resume_text"):
            session_store["resume_text"] = normalized_data["resume_text"]

    if hasattr(session_store, "modified"):
        session_store.modified = True

    return True, f"Session bundle restored ({clean_mode} mode).", {
        "migrated_from": schema_version if schema_version < CURRENT_SCHEMA_VERSION else None,
        "schema_version": CURRENT_SCHEMA_VERSION,
        "mode": clean_mode,
    }
