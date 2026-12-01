"""
Tests for application document checklist utility and API endpoint (Issue #803).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ── Unit tests for the utility ──────────────────────────────────────────────

from utils.application_document_checklist import (
    build_application_document_checklist,
    STANDARD_DRIVE_DOCUMENTS,
)


def test_empty_checklist_all_pending():
    """With no completed docs, all required items should be Pending."""
    result = build_application_document_checklist(completed_doc_ids=[])
    assert result["success"] is True
    pending = [d for d in result["checklist"] if not d["is_completed"]]
    assert len(pending) == len(result["checklist"])
    assert result["is_ready_for_drive"] is False
    assert result["completion_percentage"] == 0.0


def test_full_completion_ready():
    """Completing all required documents should make the student drive-ready."""
    required_ids = [d["id"] for d in STANDARD_DRIVE_DOCUMENTS if d["required"]]
    result = build_application_document_checklist(completed_doc_ids=required_ids)
    assert result["is_ready_for_drive"] is True
    assert result["completion_percentage"] == 100.0
    assert result["missing_required_documents"] == []


def test_partial_completion_counts_missing():
    """Partial completion should list missing required documents."""
    result = build_application_document_checklist(
        completed_doc_ids=["resume_pdf"]
    )
    assert result["is_ready_for_drive"] is False
    missing = result["missing_required_documents"]
    assert len(missing) > 0
    # resume_pdf is done so it should not appear in missing
    titles = [d["title"] for d in STANDARD_DRIVE_DOCUMENTS if d["id"] == "resume_pdf"]
    for t in titles:
        assert t not in missing


def test_company_role_passthrough():
    """Company and role names should be echoed in the response."""
    result = build_application_document_checklist(
        completed_doc_ids=[],
        company_name="Infosys",
        role_title="Systems Engineer",
    )
    assert result["company_name"] == "Infosys"
    assert result["role_title"] == "Systems Engineer"


# ── API endpoint tests ───────────────────────────────────────────────────────

def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_endpoint_returns_json():
    """GET /api/applications/app123/document-checklist returns valid JSON."""
    client = _make_app().test_client()
    resp = client.get("/api/applications/app123/document-checklist")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert "checklist" in data
    assert "is_ready_for_drive" in data
    assert "completion_percentage" in data
