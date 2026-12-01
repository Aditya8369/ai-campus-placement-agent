"""
Tests for Archived Report Comparison Subsystem and API endpoint (Issue #823).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.archived_report_comparer import compare_archived_reports


def test_compare_archived_reports_flow():
    """Verify ATS delta, resolved skills, and section status labeling."""
    old_rep = {
        "id": "rep_101",
        "ats_score": 65,
        "missing_skills": ["Docker", "Kubernetes", "Redis"],
        "sections": [
            {"name": "Summary", "content": "Aspiring developer"},
            {"name": "Projects", "content": "Basic web app"},
            {"name": "Old Section", "content": "To be removed"},
        ],
    }
    new_rep = {
        "id": "rep_102",
        "ats_score": 82,
        "missing_skills": ["Redis", "GraphQL"],
        "sections": [
            {"name": "Summary", "content": "Aspiring full stack developer with cloud background"},
            {"name": "Projects", "content": "Basic web app"},
            {"name": "Certifications", "content": "AWS Certified"},
        ],
    }

    res = compare_archived_reports(old_rep, new_rep)
    assert res["success"] is True

    # Score comparison
    sc = res["score_comparison"]
    assert sc["older_score"] == 65
    assert sc["newer_score"] == 82
    assert sc["delta"] == 17
    assert sc["trajectory"] == "Improved"

    # Skills comparison
    sk = res["skills_delta"]
    assert "Docker" in sk["resolved_skills"]
    assert "Kubernetes" in sk["resolved_skills"]
    assert "GraphQL" in sk["newly_missing_skills"]
    assert "Redis" in sk["persistent_gaps"]

    # Section changes
    sec_map = {s["section"]: s["status"] for s in res["section_changes"]}
    assert sec_map["Certifications"] == "Newly Introduced"
    assert sec_map["Old Section"] == "Removed / Deleted"
    assert sec_map["Summary"] == "Modified"
    assert sec_map["Projects"] == "Unchanged"


def test_missing_report_error():
    """Verify validation error when either report is missing."""
    res = compare_archived_reports(older_report={}, newer_report={"ats_score": 70})
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_compare_archived():
    """Test API endpoint for archived report comparison."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/reports/compare-archived",
        json={
            "older_report": {"id": "1", "ats_score": 60, "missing_skills": ["SQL"]},
            "newer_report": {"id": "2", "ats_score": 75, "missing_skills": []},
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["score_comparison"]["delta"] == 15
    assert "SQL" in data["skills_delta"]["resolved_skills"]
