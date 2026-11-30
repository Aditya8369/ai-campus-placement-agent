"""
Tests for Unsaved Work Recovery Subsystem and API endpoints (Issue #810).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.unsaved_work_recovery import (
    save_unsaved_draft,
    get_unsaved_draft,
    list_unsaved_drafts,
    discard_unsaved_draft,
)


def test_save_and_retrieve_draft():
    """Verify that a draft can be stored and correctly retrieved."""
    student = "test_user_810"
    data = {"company_name": "Microsoft", "role": "Cloud Architect", "notes": "Interview on Friday"}
    res = save_unsaved_draft(student_id=student, form_type="job_application", form_data=data)
    assert res["success"] is True
    assert res["draft"]["title"] == "Microsoft"

    fetch = get_unsaved_draft(student_id=student, form_type="job_application")
    assert fetch["success"] is True
    assert fetch["has_draft"] is True
    assert fetch["draft"]["data"]["role"] == "Cloud Architect"


def test_list_and_discard_draft():
    """Verify listing and discarding drafts."""
    student = "test_user_810_2"
    save_unsaved_draft(student_id=student, form_type="interview_notes", form_data={"topic": "Graphs"})
    save_unsaved_draft(student_id=student, form_type="resume_edit", form_data={"summary": "Updated bio"})

    listing = list_unsaved_drafts(student_id=student)
    assert listing["success"] is True
    assert listing["total_drafts"] == 2

    discard = discard_unsaved_draft(student_id=student, form_type="interview_notes")
    assert discard["success"] is True

    fetch = get_unsaved_draft(student_id=student, form_type="interview_notes")
    assert fetch["has_draft"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_drafts_flow():
    """Test drafts endpoints over API."""
    client = _make_app().test_client()

    # Save
    resp = client.post(
        "/api/drafts/save",
        json={"form_type": "app_tracker", "form_data": {"company": "Amazon", "status": "Applied"}},
    )
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True

    # Get
    resp2 = client.get("/api/drafts/app_tracker")
    assert resp2.status_code == 200
    assert resp2.get_json()["has_draft"] is True

    # Delete
    resp3 = client.delete("/api/drafts/app_tracker")
    assert resp3.status_code == 200
    assert resp3.get_json()["success"] is True
