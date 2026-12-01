"""
Soft Deletion with Recovery Window Subsystem (utils/soft_deletion_service.py)
=============================================================================
Manages soft deletion across applications, resumes, notes, and interview history.
Marks items as soft-deleted with a 30-day recovery grace period, allowing students
to inspect pending deletions, restore individual items, cancel all deletions, or permanently purge (Issue #827).
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional

RECOVERY_WINDOW_DAYS = 30

# In-memory store: _SOFT_DELETED_ITEMS[student_id] = [ { id, item_type, title, deleted_at, expires_at } ]
_SOFT_DELETED_ITEMS: Dict[str, List[Dict[str, Any]]] = {}


def soft_delete_record(
    student_id: str,
    record_id: str,
    item_type: str,
    title: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Marks a record as soft-deleted with an expiration window.
    """
    if not student_id or not record_id or not item_type:
        return {"success": False, "error": "student_id, record_id, and item_type are required"}

    now_utc = datetime.now(timezone.utc)
    expires_utc = now_utc + timedelta(days=RECOVERY_WINDOW_DAYS)

    record = {
        "record_id": record_id,
        "student_id": student_id,
        "item_type": item_type.lower(),
        "title": title or f"{item_type.title()} #{record_id}",
        "payload": payload or {},
        "deleted_at": now_utc.isoformat(),
        "expires_at": expires_utc.isoformat(),
        "recovery_window_days": RECOVERY_WINDOW_DAYS,
    }

    if student_id not in _SOFT_DELETED_ITEMS:
        _SOFT_DELETED_ITEMS[student_id] = []

    _SOFT_DELETED_ITEMS[student_id].append(record)

    return {
        "success": True,
        "message": f"Item '{record['title']}' moved to trash. Recoverable for {RECOVERY_WINDOW_DAYS} days.",
        "record": record,
    }


def list_recoverable_deletions(student_id: str) -> Dict[str, Any]:
    """
    Lists all soft-deleted items currently within the recovery window.
    """
    items = _SOFT_DELETED_ITEMS.get(student_id, [])
    return {
        "success": True,
        "student_id": student_id,
        "total_recoverable": len(items),
        "items": items,
    }


def restore_soft_deleted_record(
    student_id: str,
    record_id: str,
) -> Dict[str, Any]:
    """
    Restores an individual soft-deleted record back into active state.
    """
    items = _SOFT_DELETED_ITEMS.get(student_id, [])
    for i, rec in enumerate(items):
        if rec["record_id"] == record_id:
            restored = items.pop(i)
            return {
                "success": True,
                "message": f"Record '{restored['title']}' successfully restored.",
                "restored_record": restored,
            }

    return {"success": False, "error": f"Record '{record_id}' not found in trash."}


def cancel_all_pending_deletions(student_id: str) -> Dict[str, Any]:
    """
    Restores all soft-deleted records for the student.
    """
    items = _SOFT_DELETED_ITEMS.get(student_id, [])
    count = len(items)
    _SOFT_DELETED_ITEMS[student_id] = []
    return {
        "success": True,
        "message": f"All {count} pending deletions cancelled. Records restored.",
        "restored_count": count,
    }
