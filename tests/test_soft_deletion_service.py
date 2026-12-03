"""
Tests for Soft Deletion with Recovery Window Subsystem and API endpoints (Issue #827).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.soft_deletion_service import (
    soft_delete_record,
    list_recoverable_deletions,
    restore_soft_deleted_record,
    cancel_all_pending_deletions,
)


def test_soft_delete_and_restore_cycle():
    """Verify soft deletion, listing, and single restore."""
    student = "student_trash_1"
    soft_delete_record(
        student_id=student,
        record_id="app_del_1",
        item_type="application",
        title="Amazon SDE",
    )
    soft_delete_record(
        student_id=student,
        record_id="res_del_2",
        item_type="resume",
        title="Resume v2",
    )

    trash_list = list_recoverable_deletions(student)
    assert trash_list["success"] is True
    assert trash_list["total_recoverable"] == 2

    # Restore one
    res = restore_soft_deleted_record(student, "app_del_1")
    assert res["success"] is True
    assert res["restored_record"]["record_id"] == "app_del_1"

    # Check remaining
    trash_list2 = list_recoverable_deletions(student)
    assert trash_list2["total_recoverable"] == 1


def test_cancel_all_deletions():
    """Verify cancelling all pending deletions."""
    student = "student_trash_2"
    soft_delete_record(student, "rec_a", "note")
    soft_delete_record(student, "rec_b", "note")

    res = cancel_all_pending_deletions(student)
    assert res["success"] is True
    assert res["restored_count"] == 2

    trash = list_recoverable_deletions(student)
    assert trash["total_recoverable"] == 0


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_trash_flow():
    """Test soft deletion endpoints over API."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/trash/delete",
        json={"record_id": "app_api_1", "item_type": "application", "title": "Google SRE"},
    )
    assert resp.status_code == 200

    resp2 = client.get("/api/trash")
    assert resp2.status_code == 200
    assert resp2.get_json()["total_recoverable"] >= 1

    resp3 = client.post("/api/trash/restore", json={"record_id": "app_api_1"})
    assert resp3.status_code == 200
    assert resp3.get_json()["success"] is True
