"""
Tests for Route and Template Health Checker Subsystem and API endpoint (Issue #831).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.route_template_health_checker import audit_routes_and_templates


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_audit_routes_and_templates_success():
    """Verify route audit inspects rules and checks templates directory."""
    app = _make_app()
    res = audit_routes_and_templates(app=app)
    assert res["success"] is True
    assert res["is_healthy"] is True
    assert res["total_routes_checked"] > 20
    assert res["total_templates_discovered"] > 5
    assert res["missing_critical_templates"] == []


def test_api_audit_routes():
    """Test API endpoint for auditing routes and templates."""
    client = _make_app().test_client()
    resp = client.get("/api/health/audit-routes-templates")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["is_healthy"] is True
