"""
DSA & Algorithm Topic Checklist Service
=======================================
Manages the structured DSA topic checklist loaded from `data/dsa_topics.json`,
role-based priority highlighting, progress calculation, and JSON save/restore
validation without overwriting existing progress on invalid uploads.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_TOPICS_PATH = Path(__file__).resolve().parent.parent / "data" / "dsa_topics.json"

VALID_STATUSES = ("not_started", "in_progress", "confident")


def load_dsa_topics(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Loads roles and DSA topics directly from the JSON data file.
    Always reads fresh from disk so editing the data file adds topics immediately.
    """
    path = Path(data_path) if data_path else DEFAULT_TOPICS_PATH
    if not path.exists():
        logger.warning(f"DSA topics data file not found at {path}")
        return {"roles": [], "topics": []}

    from utils.dataset_cache_manager import load_cached_json

    data = load_cached_json(path)

    roles = data.get("roles") if isinstance(data.get("roles"), list) else []
    topics = data.get("topics") if isinstance(data.get("topics"), list) else []
    return {"roles": roles, "topics": topics}


def build_checklist_view(
    statuses: Optional[Dict[str, str]] = None,
    selected_role: str = "sde",
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Builds the full checklist view with normalized statuses, role priority flags,
    and overall progress bar metrics.
    """
    dataset = load_dsa_topics(data_path=data_path)
    roles = dataset["roles"]
    raw_topics = dataset["topics"]
    status_map = statuses if isinstance(statuses, dict) else {}
    role_id = (selected_role or "sde").strip().lower()

    items: List[Dict[str, Any]] = []
    confident_count = 0
    in_progress_count = 0
    not_started_count = 0
    priority_total = 0
    priority_confident = 0

    for t in raw_topics:
        if not isinstance(t, dict) or not t.get("id"):
            continue
        tid = str(t["id"])
        raw_status = str(status_map.get(tid, "not_started")).strip().lower()
        status = raw_status if raw_status in VALID_STATUSES else "not_started"

        if status == "confident":
            confident_count += 1
        elif status == "in_progress":
            in_progress_count += 1
        else:
            not_started_count += 1

        priority_roles = [str(r).lower() for r in (t.get("priority_roles") or [])]
        is_priority = role_id in priority_roles
        if is_priority:
            priority_total += 1
            if status == "confident":
                priority_confident += 1

        items.append({
            "id": tid,
            "name": str(t.get("name") or tid),
            "description": str(t.get("description") or ""),
            "priority_roles": priority_roles,
            "is_priority": is_priority,
            "estimated_problems": int(t.get("estimated_problems") or 0),
            "subtopics": list(t.get("subtopics") or []),
            "status": status,
        })

    total = len(items)
    if total > 0:
        progress_pct = int(round(((confident_count + 0.5 * in_progress_count) / total) * 100))
        confident_pct = int(round((confident_count / total) * 100))
    else:
        progress_pct = 0
        confident_pct = 0

    return {
        "roles": roles,
        "selected_role": role_id,
        "topics": items,
        "summary": {
            "total_topics": total,
            "confident_count": confident_count,
            "in_progress_count": in_progress_count,
            "not_started_count": not_started_count,
            "progress_percentage": progress_pct,
            "confident_percentage": confident_pct,
            "priority_total": priority_total,
            "priority_confident": priority_confident,
        },
    }


def export_progress_json(
    statuses: Optional[Dict[str, str]] = None,
    selected_role: str = "sde",
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Creates a portable JSON backup of the student's topic statuses."""
    view = build_checklist_view(statuses=statuses, selected_role=selected_role, data_path=data_path)
    clean_statuses = {item["id"]: item["status"] for item in view["topics"]}
    return {
        "schema_version": "1.0",
        "type": "dsa_topic_checklist_progress",
        "selected_role": view["selected_role"],
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "statuses": clean_statuses,
    }


def validate_and_restore_progress(
    raw_payload: Any,
    current_statuses: Optional[Dict[str, str]] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Validates a saved JSON progress payload and restores statuses.
    If invalid, returns `success=False` with a clear error message and leaves
    `current_statuses` untouched so existing progress is never erased.
    """
    safe_current = dict(current_statuses) if isinstance(current_statuses, dict) else {}

    if isinstance(raw_payload, (bytes, bytearray)):
        try:
            raw_payload = raw_payload.decode("utf-8")
        except UnicodeDecodeError:
            return {
                "success": False,
                "error": "Invalid file encoding. Please upload a UTF-8 JSON progress file.",
                "statuses": safe_current,
            }

    if isinstance(raw_payload, str):
        if not raw_payload.strip():
            return {
                "success": False,
                "error": "The uploaded progress file is empty.",
                "statuses": safe_current,
            }
        try:
            payload = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            return {
                "success": False,
                "error": f"Invalid JSON file: {exc.msg}. Your existing progress was not changed.",
                "statuses": safe_current,
            }
    elif isinstance(raw_payload, dict):
        payload = raw_payload
    else:
        return {
            "success": False,
            "error": "Invalid progress format: expected a JSON object.",
            "statuses": safe_current,
        }

    if not isinstance(payload, dict):
        return {
            "success": False,
            "error": "Invalid progress format: root value must be a JSON object.",
            "statuses": safe_current,
        }

    file_type = payload.get("type")
    if file_type is not None and file_type != "dsa_topic_checklist_progress":
        return {
            "success": False,
            "error": "Unrecognized file type. Please upload a file exported from the DSA Topic Checklist.",
            "statuses": safe_current,
        }

    statuses = payload.get("statuses")
    if not isinstance(statuses, dict):
        return {
            "success": False,
            "error": "Invalid progress file: missing 'statuses' object. Your existing progress was not changed.",
            "statuses": safe_current,
        }

    dataset = load_dsa_topics(data_path=data_path)
    known_ids = {str(t["id"]) for t in dataset["topics"] if isinstance(t, dict) and t.get("id")}

    restored: Dict[str, str] = {}
    for tid, val in statuses.items():
        if not isinstance(val, str) or val.strip().lower() not in VALID_STATUSES:
            return {
                "success": False,
                "error": (
                    f"Invalid status '{val}' for topic '{tid}'. "
                    f"Allowed statuses: {', '.join(VALID_STATUSES)}."
                ),
                "statuses": safe_current,
            }
        if str(tid) in known_ids:
            restored[str(tid)] = val.strip().lower()

    selected_role = str(payload.get("selected_role") or "sde").strip().lower()
    return {
        "success": True,
        "statuses": restored,
        "selected_role": selected_role,
        "restored_count": len(restored),
    }
