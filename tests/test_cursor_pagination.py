"""
Tests for stable cursor-based API pagination (Issue #1268).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.cursor_pagination import paginate_with_cursor


def test_cursor_pagination_does_not_duplicate_when_new_record_inserted():
    records = [
        {"id": "1", "created_at": "2026-12-01T10:00:00Z"},
        {"id": "2", "created_at": "2026-12-01T11:00:00Z"},
        {"id": "3", "created_at": "2026-12-01T12:00:00Z"},
        {"id": "4", "created_at": "2026-12-01T13:00:00Z"},
    ]

    page1 = paginate_with_cursor(records, limit=2)
    assert [r["id"] for r in page1["items"]] == ["4", "3"]
    assert page1["has_more"] is True

    # Simulate a new record arriving while user is moving to page 2
    records.append({"id": "5", "created_at": "2026-12-01T14:00:00Z"})

    page2 = paginate_with_cursor(records, limit=2, cursor=page1["next_cursor"])
    assert [r["id"] for r in page2["items"]] == ["2", "1"]
    assert page2["has_more"] is False
