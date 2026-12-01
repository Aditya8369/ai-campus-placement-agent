"""
Tests for company-specific preparation guide utility and API endpoints (Issue #804).
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.company_prep_guide import get_company_prep_guide, list_supported_companies


# ── Unit tests ───────────────────────────────────────────────────────────────

def test_known_company_google():
    """Google should return a matched guide with process stages and tips."""
    result = get_company_prep_guide("Google")
    assert result["success"] is True
    guide = result["guide"]
    assert guide["matched_company"] is True
    assert guide["display_name"] == "Google"
    assert len(guide["process_stages"]) >= 2
    assert len(guide["focus_areas"]) >= 2
    assert len(guide["key_tips"]) >= 1


def test_case_insensitive_match():
    """Lookup should be case-insensitive."""
    result = get_company_prep_guide("AMAZON")
    assert result["guide"]["matched_company"] is True
    assert result["guide"]["display_name"] == "Amazon"


def test_unknown_company_fallback():
    """An unknown company should return a generic guide."""
    result = get_company_prep_guide("XYZ Unicorn Corp")
    assert result["success"] is True
    assert result["guide"]["matched_company"] is False
    assert "process_stages" in result["guide"]


def test_list_supported_companies():
    """list_supported_companies should return at least 5 companies."""
    result = list_supported_companies()
    assert result["success"] is True
    assert result["total"] >= 5
    keys = [c["key"] for c in result["companies"]]
    assert "google" in keys
    assert "amazon" in keys


# ── API endpoint tests ───────────────────────────────────────────────────────

def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_known_company():
    """GET /api/company/Infosys/prep-guide should return 200 with guide."""
    client = _make_app().test_client()
    resp = client.get("/api/company/Infosys/prep-guide")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert "guide" in data


def test_api_supported_list():
    """GET /api/company/prep-guide/supported should list companies."""
    client = _make_app().test_client()
    resp = client.get("/api/company/prep-guide/supported")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["total"] >= 5
