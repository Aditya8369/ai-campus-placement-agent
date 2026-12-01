"""
Tests for Access Denial Explainer utility and API endpoint (Issue #809).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.access_denial_explainer import explain_access_denial, RESTRICTION_REASONS


def test_known_reasons_explanations():
    """Verify that standard restriction reasons produce plain-English explanations and actionable links."""
    for code, expected in RESTRICTION_REASONS.items():
        res = explain_access_denial(code, feature_name="Mock Interview")
        assert res["success"] is True
        assert res["reason_code"] == code
        assert expected["title"] in res["title"]
        assert "recommended_action" in res
        assert res["recommended_action"]["label"] == expected["action_label"]


def test_unknown_reason_fallback():
    """Verify fallback response for unmapped reason code."""
    res = explain_access_denial("unknown_custom_rule", feature_name="Aptitude Test")
    assert res["success"] is True
    assert res["title"] == "Access Restricted"
    assert "/dashboard" in res["recommended_action"]["url"]


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_explain_access():
    """Test /api/access/explain endpoint."""
    client = _make_app().test_client()
    resp = client.get("/api/access/explain?reason_code=email_unverified&feature_name=Drive+Registration")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert data["reason_code"] == "email_unverified"
    assert "Verification" in data["title"]
    assert "/verify-email" in data["recommended_action"]["url"]
