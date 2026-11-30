"""
Unsaved Work Recovery Subsystem (utils/unsaved_work_recovery.py)
===============================================================
Tracks, detects, stores, and restores unfinished or unsaved form entries
(such as job applications, resume edits, interview reflections, and job descriptions)
to ensure users don't lose accidental inputs across navigation or page reloads (Issue #810).
"""

from datetime import datetime, timezone
import hashlib
from typing import Dict, Any, List, Optional

# In-memory session draft store fallback with structure:
# drafts[student_id][form_type] = { data, updated_at, hash, title }
_DRAFTS_STORE: Dict[str, Dict[str, Dict[str, Any]]] = {}


def save_unsaved_draft(
    student_id: str,
    form_type: str,
    form_data: Dict[str, Any],
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Saves or updates an unfinished form draft for a student.
    """
    if not student_id or not form_type or not form_data:
        return {"success": False, "error": "student_id, form_type, and form_data are required"}

    if student_id not in _DRAFTS_STORE:
        _DRAFTS_STORE[student_id] = {}

    content_str = str(sorted(form_data.items()))
    content_hash = hashlib.sha256(content_str.encode("utf-8")).hexdigest()[:12]
    now_iso = datetime.now(timezone.utc).isoformat()

    inferred_title = title or form_data.get("company_name") or form_data.get("role") or f"{form_type.replace('_', ' ').title()} Draft"

    draft_record = {
        "form_type": form_type,
        "title": inferred_title,
        "data": form_data,
        "content_hash": content_hash,
        "updated_at": now_iso,
        "field_count": len(form_data),
    }

    _DRAFTS_STORE[student_id][form_type] = draft_record

    return {
        "success": True,
        "message": "Draft saved successfully",
        "draft": draft_record,
    }


def get_unsaved_draft(
    student_id: str,
    form_type: str,
) -> Dict[str, Any]:
    """
    Retrieves the saved draft for a specific form type.
    """
    student_drafts = _DRAFTS_STORE.get(student_id, {})
    draft = student_drafts.get(form_type)

    if not draft:
        return {
            "success": True,
            "has_draft": False,
            "draft": None,
        }

    return {
        "success": True,
        "has_draft": True,
        "draft": draft,
    }


def list_unsaved_drafts(
    student_id: str,
) -> Dict[str, Any]:
    """
    Lists all pending unsaved drafts across all forms for a student.
    """
    student_drafts = _DRAFTS_STORE.get(student_id, {})
    draft_list = list(student_drafts.values())

    return {
        "success": True,
        "total_drafts": len(draft_list),
        "drafts": draft_list,
    }


def discard_unsaved_draft(
    student_id: str,
    form_type: str,
) -> Dict[str, Any]:
    """
    Discards / deletes an unsaved draft once restored, submitted, or dismissed.
    """
    if student_id in _DRAFTS_STORE and form_type in _DRAFTS_STORE[student_id]:
        del _DRAFTS_STORE[student_id][form_type]
        return {
            "success": True,
            "message": f"Draft for {form_type} discarded successfully.",
        }

    return {
        "success": True,
        "message": "No active draft found to discard.",
    }
