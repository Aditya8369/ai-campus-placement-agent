"""
Tests for Private Research Mode Subsystem and API endpoint (Issue #824).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.private_research_mode import process_private_resume_analysis


def test_private_analysis_zero_retention_and_redaction():
    """Verify private mode redacts PII and generates full transparency disclosure."""
    raw_resume = "Candidate John Doe (john@example.com, 9876543210). Proficient in Python, Java, SQL."
    res = process_private_resume_analysis(raw_resume, target_role="Backend Developer")

    assert res["success"] is True
    assert res["is_private_research_mode"] is True
    assert res["analysis_results"]["ats_score"] >= 70

    disc = res["privacy_disclosure"]
    assert disc["stored_in_database"] is False
    assert disc["resume_text_persisted"] is False
    assert disc["pii_redactions_applied"] >= 2
    assert "rate_limit_token_hash" in disc["transient_operational_retention"]


def test_empty_resume_fails():
    """Verify empty text produces validation error."""
    res = process_private_resume_analysis("")
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_private_research():
    """Test API endpoint for private research mode."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/analysis/private-research",
        json={"resume_text": "Experienced Python and Git engineer."},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["is_private_research_mode"] is True
    assert data["privacy_disclosure"]["stored_in_database"] is False
