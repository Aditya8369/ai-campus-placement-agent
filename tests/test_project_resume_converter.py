"""
Tests for Project Showcase-to-Resume Converter Subsystem and API endpoints (Issue #819).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.project_resume_converter import (
    convert_project_to_resume_bullets,
    approve_project_resume_bullet,
)


def test_convert_project_success():
    """Verify that project description converts into 3 structured bullets."""
    res = convert_project_to_resume_bullets(
        project_title="AI Placement Agent",
        raw_description="Developed a full-stack Flask application. Integrated Gemini API for resume analysis. Reduced review turnaround time.",
        tech_stack=["Python", "Flask", "SQLite", "Docker"],
        metrics="40%",
    )
    assert res["success"] is True
    assert res["total_bullets"] == 3
    bullets = res["bullets"]
    assert any("Architected" in b["action_verb"] for b in bullets)
    assert any("40%" in b["draft_bullet"] for b in bullets)


def test_approve_bullet():
    """Verify student approval and customization of a bullet point."""
    conv = convert_project_to_resume_bullets(
        project_title="Cloud Storage Tool",
        raw_description="A file storage manager with encryption and streaming.",
    )
    bullets = conv["bullets"]
    assert bullets[0]["is_approved"] is False

    appr = approve_project_resume_bullet(
        bullets=bullets,
        bullet_id="b_1",
        customized_text="Customized text with 10k users served.",
    )
    assert appr["success"] is True
    assert appr["approved_count"] == 1
    assert appr["bullets"][0]["draft_bullet"] == "Customized text with 10k users served."


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_convert_and_approve():
    """Test project converter endpoints via API."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/projects/convert-to-resume",
        json={
            "project_title": "E-Commerce App",
            "raw_description": "Built using React and Node.js with Stripe payment integration.",
            "tech_stack": ["React", "Node.js"],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert len(data["bullets"]) == 3

    resp2 = client.post(
        "/api/projects/convert-to-resume/approve",
        json={"bullets": data["bullets"], "bullet_id": "b_1"},
    )
    assert resp2.status_code == 200
    data2 = resp2.get_json()
    assert data2["success"] is True
    assert data2["approved_count"] == 1
