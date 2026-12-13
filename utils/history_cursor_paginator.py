"""
Stable History Keyset Paginator (utils/history_cursor_paginator.py)
===================================================================
Paginates analysis history records using a deterministic `(created_at, id)`
keyset cursor so newly added analyses never shift existing pages or cause
duplicate/skipped history items (#1591).
"""

import base64
import json
from typing import Any, Dict, List, Optional, Tuple


def encode_history_cursor(created_at: str, analysis_id: str) -> str:
    raw = json.dumps({"ts": created_at, "id": str(analysis_id)}, separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def decode_history_cursor(cursor: str) -> Tuple[str, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
        data = json.loads(raw)
        return str(data["ts"]), str(data["id"])
    except Exception as exc:
        raise ValueError("Invalid history pagination cursor.") from exc


def paginate_analysis_history(
    records: List[Dict[str, Any]],
    limit: int = 10,
    cursor: Optional[str] = None,
    student_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Returns a stable page of analysis history records ordered newest-first
    by `(created_at, id)`.
    """
    if limit < 1 or limit > 100:
        return {"success": False, "error": "limit must be between 1 and 100."}

    filtered = list(records or [])
    if student_id is not None:
        filtered = [r for r in filtered if r.get("student_id") == student_id]

    ordered = sorted(
        filtered,
        key=lambda r: (str(r.get("created_at", "")), str(r.get("id", ""))),
        reverse=True,
    )

    if cursor:
        try:
            last_ts, last_id = decode_history_cursor(cursor)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}
        ordered = [
            r for r in ordered
            if (str(r.get("created_at", "")), str(r.get("id", ""))) < (last_ts, last_id)
        ]

    page_items = ordered[:limit]
    has_more = len(ordered) > limit
    next_cursor = None
    if has_more and page_items:
        tail = page_items[-1]
        next_cursor = encode_history_cursor(str(tail.get("created_at", "")), str(tail.get("id", "")))

    return {
        "success": True,
        "items": page_items,
        "count": len(page_items),
        "has_more": has_more,
        "next_cursor": next_cursor,
    }
