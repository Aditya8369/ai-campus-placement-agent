"""
Tests for Focus Restoration Subsystem and API endpoint (Issue #830).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.focus_restoration import get_accessible_dialog_config


def test_dialog_config_generation():
    """Verify accessible dialog metadata and focus target mapping."""
    res = get_accessible_dialog_config(dialog_id="modal_feedback", trigger_element_id="btn_open_feedback")
    assert res["success"] is True
    attrs = res["accessibility_attributes"]
    assert attrs["role"] == "dialog"
    assert attrs["aria_modal"] == "true"
    assert attrs["data_restore_focus_target"] == "btn_open_feedback"


def test_missing_params_fails():
    """Verify validation error when missing arguments."""
    res = get_accessible_dialog_config(dialog_id="", trigger_element_id="")
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_dialog_config():
    """Test API endpoint for dialog focus restoration metadata."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/accessibility/dialog-config",
        json={"dialog_id": "modal_upload", "trigger_element_id": "btn_upload_resume"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["accessibility_attributes"]["data_restore_focus_target"] == "btn_upload_resume"
