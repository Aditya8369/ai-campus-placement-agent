"""
Tests for Project Impact-Score Explanations Subsystem and API endpoint (Issue #820).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.project_impact_explainer import evaluate_project_impact_score


def test_full_evidence_exceptional():
    """Verify that projects meeting all criteria score in the Exceptional tier."""
    res = evaluate_project_impact_score(
        project_title="Distributed Key-Value Store",
        evidence={
            "has_metrics": True,
            "has_modular_code": True,
            "has_tests": True,
            "has_docs": True,
            "is_deployed": True,
            "has_clean_git": True,
        },
    )
    assert res["success"] is True
    assert res["total_impact_score"] == 100
    assert res["quality_tier"] == "Exceptional"
    assert len(res["dimension_breakdown"]) == 6


def test_missing_tests_and_metrics_breakdown():
    """Verify that gaps in testing and metrics are explicitly explained."""
    res = evaluate_project_impact_score(
        project_title="Basic Portfolio Site",
        evidence={"has_tests": False, "has_metrics": False},
    )
    assert res["success"] is True
    assert res["total_impact_score"] < 80
    test_dim = next(d for d in res["dimension_breakdown"] if d["dimension"] == "testing_and_ci")
    assert test_dim["status"] == "Critical Gap"
    assert "pytest" in test_dim["explanation"]


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_project_impact_score():
    """Test project impact score API endpoint."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/projects/impact-score",
        json={
            "project_title": "AI Resume Scanner",
            "evidence": {"has_metrics": True, "has_tests": True},
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "dimension_breakdown" in data
    assert data["total_impact_score"] > 60
