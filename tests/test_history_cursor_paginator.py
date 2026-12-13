"""
Tests for stable history pagination when new analyses are added (Issue #1591).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.history_cursor_paginator import paginate_analysis_history


def test_history_pagination_remains_stable_when_new_analysis_added():
    history = [
        {"id": "a1", "student_id": "s1", "created_at": "2026-12-01T09:00:00Z", "ats_score": 70},
        {"id": "a2", "student_id": "s1", "created_at": "2026-12-01T10:00:00Z", "ats_score": 75},
        {"id": "a3", "student_id": "s1", "created_at": "2026-12-01T11:00:00Z", "ats_score": 80},
        {"id": "a4", "student_id": "s1", "created_at": "2026-12-01T12:00:00Z", "ats_score": 85},
    ]

    p1 = paginate_analysis_history(history, limit=2, student_id="s1")
    assert p1["success"] is True
    assert [i["id"] for i in p1["items"]] == ["a4", "a3"]
    assert p1["has_more"] is True

    # New analysis added while user is viewing page 1
    history.append({"id": "a5", "student_id": "s1", "created_at": "2026-12-01T13:00:00Z", "ats_score": 90})

    p2 = paginate_analysis_history(history, limit=2, cursor=p1["next_cursor"], student_id="s1")
    assert p2["success"] is True
    assert [i["id"] for i in p2["items"]] == ["a2", "a1"]
    assert p2["has_more"] is False


def test_invalid_cursor_and_limit_return_clear_errors():
    bad_cursor = paginate_analysis_history([], cursor="not-valid-base64!")
    assert bad_cursor["success"] is False

    bad_limit = paginate_analysis_history([], limit=0)
    assert bad_limit["success"] is False
