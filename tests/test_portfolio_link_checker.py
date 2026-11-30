"""
Tests for Portfolio Broken-Link Checker Subsystem and API endpoint (Issue #821).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.portfolio_link_checker import check_portfolio_links


def test_clean_portfolio_healthy():
    """Verify that valid public links score 100% and are recruiter-ready."""
    res = check_portfolio_links(
        portfolio_url="https://janedoe.dev",
        project_links=[
            {"title": "Compiler Project", "url": "https://github.com/janedoe/compiler"},
            {"title": "Live Demo", "url": "https://demo.janedoe.dev"},
        ],
    )
    assert res["success"] is True
    assert res["overall_health_score"] == 100.0
    assert res["is_recruiter_ready"] is True
    assert res["broken_count"] == 0


def test_localhost_and_login_wall_detection():
    """Verify detection of localhost links and private login walls."""
    res = check_portfolio_links(
        portfolio_url="https://myportfolio.com",
        project_links=[
            {"title": "Internal App", "url": "http://localhost:3000/app"},
            {"title": "Private Admin Panel", "url": "https://service.com/login"},
        ],
    )
    assert res["success"] is True
    assert res["broken_count"] == 1
    assert res["warning_count"] == 1
    assert res["is_recruiter_ready"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_check_portfolio_links():
    """Test API endpoint for link checking."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/portfolio/check-links",
        json={
            "portfolio_url": "https://student.github.io",
            "project_links": [{"title": "Repo", "url": "https://github.com/student/project"}],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["total_links_checked"] == 2
