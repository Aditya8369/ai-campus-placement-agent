"""
Tests for Consent and Processing Receipts Subsystem and API endpoint (Issue #825).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.consent_receipt_generator import generate_processing_receipt


def test_generate_receipt_structure_and_hash():
    """Verify cryptographic verification hash and audit receipt structure."""
    res = generate_processing_receipt(
        student_id="student_rcpt_1",
        action_type="ai_mock_interview",
        privacy_options={"allow_recruiter_sharing": True, "allow_ai_training": False},
        ai_provider="Google Gemini",
        model_name="gemini-1.5-pro",
        files_processed=[{"filename": "project.zip", "size_bytes": 500000}],
    )
    assert res["success"] is True
    rcpt = res["receipt"]
    assert "rcpt_" in rcpt["receipt_id"]
    assert len(rcpt["verification_hash"]) == 64
    assert rcpt["ai_processing_details"]["model_name"] == "gemini-1.5-pro"
    assert rcpt["ai_processing_details"]["zero_training_guarantee"] is True
    assert "download_filename" in rcpt


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_generate_receipt():
    """Test API endpoint for generating processing receipts."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/privacy/receipts/generate",
        json={"action_type": "ats_resume_scan", "model_name": "gemini-1.5-flash"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "verification_hash" in data["receipt"]
