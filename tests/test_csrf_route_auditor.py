"""
Tests for consistent CSRF protection on state-changing routes (Issue #1578).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flask import Flask
from utils.csrf_route_auditor import audit_csrf_protection


def test_audit_flags_unapproved_csrf_exempt_state_changing_route():
    app = Flask(__name__)

    @app.route("/update-profile", methods=["POST"])
    def update_profile():
        return "ok"

    @app.route("/unsafe-delete", methods=["DELETE"])
    def unsafe_delete():
        return "deleted"

    unsafe_delete._csrf_exempt = True  # type: ignore[attr-defined]

    res = audit_csrf_protection(app)
    assert res["all_protected"] is False
    assert res["protected_count"] == 1
    assert any("unsafe_delete" in item for item in res["unprotected_routes"])
