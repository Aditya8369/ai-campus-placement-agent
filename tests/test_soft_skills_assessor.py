"""
Tests for Soft Skills Assessment Tracker utility and API endpoints (Issue #806).
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.soft_skills_assessor import (
    assess_soft_skills,
    list_soft_skill_categories,
    SOFT_SKILLS,
)


# ── Unit tests ───────────────────────────────────────────────────────────────

def test_full_scores_excellent_band():
    """Perfect scores (10 each) should yield Excellent overall band."""
    scores = {k: 10 for k in SOFT_SKILLS}
    result = assess_soft_skills(scores=scores)
    assert result["success"] is True
    assert result["overall_percentage"] == 100.0
    assert "Excellent" in result["overall_band"]
    assert result["priority_gaps"] == []


def test_zero_scores_critical_band():
    """Zero scores should yield 0% and a Critical band."""
    result = assess_soft_skills(scores={})
    assert result["overall_percentage"] == 0.0
    assert "Critical" in result["overall_band"]


def test_partial_scores_generates_gaps():
    """Low scores on most skills should produce priority gaps."""
    scores = {"communication": 5, "teamwork": 4, "leadership": 3}
    result = assess_soft_skills(scores=scores)
    assert len(result["priority_gaps"]) >= 1
    gap_skills = [g["skill"] for g in result["priority_gaps"]]
    assert any("Leadership" in s or "Teamwork" in s or "Communication" in s for s in gap_skills)


def test_student_name_echoed():
    """student_name should be returned in the result."""
    result = assess_soft_skills(scores={"communication": 7}, student_name="Priya")
    assert result["student_name"] == "Priya"


def test_clamping_above_max():
    """Scores above 10 should be clamped to 10."""
    result = assess_soft_skills(scores={"communication": 99})
    comm = next(s for s in result["skills"] if s["skill_key"] == "communication")
    assert comm["score"] == 10


def test_list_categories():
    """list_soft_skill_categories should return all 5 skills."""
    result = list_soft_skill_categories()
    assert result["success"] is True
    assert result["total"] == 5
    keys = [s["key"] for s in result["skills"]]
    assert "communication" in keys
    assert "leadership" in keys


# ── API endpoint tests ───────────────────────────────────────────────────────

def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_post_assessment():
    """POST /api/assessment/soft-skills with scores returns JSON assessment."""
    client = _make_app().test_client()
    payload = {"scores": {"communication": 7, "problem_solving": 6, "teamwork": 8}}
    resp = client.post(
        "/api/assessment/soft-skills",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert "overall_band" in data
    assert len(data["skills"]) == 5


def test_api_categories():
    """GET /api/assessment/soft-skills/categories returns all categories."""
    client = _make_app().test_client()
    resp = client.get("/api/assessment/soft-skills/categories")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["total"] == 5
