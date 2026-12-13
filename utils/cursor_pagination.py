"""
Stable Cursor-Based API Pagination (utils/cursor_pagination.py)
===============================================================
Provides deterministic keyset/cursor pagination ordered by `(created_at, id)`
so inserting or deleting records between page requests never causes duplicate
or skipped items (#1268).
"""

import base64
import json
from typing import Any, Dict, List, Optional, Tuple


def encode_cursor(sort_value: Any, record_id: str) -> str:
    payload = json.dumps({"v": sort_value, "id": str(record_id)}, separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")


def decode_cursor(cursor: str) -> Tuple[Any, str]:
    raw = base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
    data = json.loads(raw)
    return data["v"], str(data["id"])


def paginate_with_cursor(
    records: List[Dict[str, Any]],
    limit: int = 10,
    cursor: Optional[str] = None,
    sort_field: str = "created_at",
    id_field: str = "id",
) -> Dict[str, Any]:
    """
    Paginates `records` in descending `(sort_field, id_field)` order using an
    opaque keyset cursor.
    """
    ordered = sorted(
        records,
        key=lambda r: (r.get(sort_field, ""), str(r.get(id_field, ""))),
        reverse=True,
    )

    if cursor:
        last_val, last_id = decode_cursor(cursor)
        ordered = [
            r for r in ordered
            if (r.get(sort_field, ""), str(r.get(id_field, ""))) < (last_val, last_id)
        ]

    page_items = ordered[:limit]
    has_more = len(ordered) > limit
    next_cursor = None
    if has_more and page_items:
        tail = page_items[-1]
        next_cursor = encode_cursor(tail.get(sort_field, ""), str(tail.get(id_field, "")))

    return {
        "items": page_items,
        "next_cursor": next_cursor,
        "has_more": has_more,
        "limit": limit,
    }
