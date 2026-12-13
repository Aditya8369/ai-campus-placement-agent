"""
Tests for analysis history empty & error state helper (Issue #1595).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.history_empty_state import (
    build_offline_history_fallback,
    load_history_with_state,
)


def test_load_error_returns_clear_recoverable_empty_state():
    def failing_fetch():
        raise ConnectionError("SQLite database locked")

    res = load_history_with_state(failing_fetch)
    assert res["success"] is False
    assert res["state"] == "load_error"
    assert res["items"] == []
    assert "Unable to load" in res["empty_state"]["title"]
    assert res["empty_state"]["primary_action"]["action"] == "retry"
    # Must not leak raw exception details
    assert "SQLite" not in res["empty_state"]["description"]


def test_genuinely_empty_history_prompts_first_analysis():
    res = load_history_with_state(lambda: [], has_active_filters=False)
    assert res["success"] is True
    assert res["state"] == "empty_no_records"
    assert res["empty_state"]["primary_action"]["url"] == "/analyze"


def test_filtered_empty_history_prompts_clearing_filters():
    res = load_history_with_state(lambda: [], has_active_filters=True)
    assert res["success"] is True
    assert res["state"] == "empty_filtered"
    assert res["empty_state"]["primary_action"]["action"] == "clear_filters"


def test_ready_history_returns_items_with_no_empty_state():
    res = load_history_with_state(lambda: [{"id": "a1", "ats_score": 82}])
    assert res["success"] is True
    assert res["state"] == "ready"
    assert len(res["items"]) == 1
    assert res["empty_state"] is None


def test_offline_fallback_message():
    fb = build_offline_history_fallback(cached_count=2)
    assert fb["can_retry"] is True
    assert "2 cached report" in fb["description"]
