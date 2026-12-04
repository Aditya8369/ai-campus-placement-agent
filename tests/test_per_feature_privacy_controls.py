"""
Tests for Per-Feature Data Usage Controls Subsystem and API endpoints (Issue #826).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.per_feature_privacy_controls import (
    get_student_feature_controls,
    update_student_feature_controls,
)


def test_get_and_toggle_privacy_controls():
    """Verify retrieval and toggling of per-feature data permissions."""
    student = "student_priv_826"
    init_res = get_student_feature_controls(student)
    assert init_res["success"] is True
    controls = init_res["controls"]
    assert "resume_text" in controls
    assert controls["resume_text"]["features"]["recruiter_showcase"] is False

    # Toggle permission on
    upd = update_student_feature_controls(
        student_id=student,
        data_category="resume_text",
        feature_name="recruiter_showcase",
        enabled=True,
    )
    assert upd["success"] is True
    assert upd["updated_controls"]["features"]["recruiter_showcase"] is True


def test_invalid_category_error():
    """Verify error on invalid category."""
    res = update_student_feature_controls("s1", "invalid_cat", "some_feature", True)
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_privacy_controls():
    """Test API endpoint for privacy controls."""
    client = _make_app().test_client()

    resp = client.get("/api/privacy/feature-controls")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True

    resp2 = client.post(
        "/api/privacy/feature-controls",
        json={"data_category": "voice_recordings", "feature_name": "cloud_backup", "enabled": True},
    )
    assert resp2.status_code == 200
    assert resp2.get_json()["success"] is True
