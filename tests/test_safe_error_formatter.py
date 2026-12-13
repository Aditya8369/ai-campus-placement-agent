"""
Tests for avoiding exposure of internal exception details in user-facing errors (Issue #1581).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.safe_error_formatter import format_safe_error_response


def test_internal_exception_details_are_never_exposed_to_user():
    exc = RuntimeError("sqlite3.OperationalError: no such table: /var/app/instance/prod.db")
    res = format_safe_error_response(exc, category="database", status_code=500, reference_id="ref_123")

    assert res["success"] is False
    assert res["reference_id"] == "ref_123"
    assert "sqlite3" not in res["error"]
    assert "/var/app" not in res["error"]
    assert "temporary database error" in res["error"].lower()
