"""
Tests for Personalized Homepage Summary utility and API endpoint (Issue #808).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.personalized_homepage_summary import build_personalized_homepage_summary


def test_empty_summary_defaults():
    """Build summary with empty inputs provides meaningful fallbacks."""
    res = build_personalized_homepage_summary()
    assert res["success"] is True
    summary = res["summary"]
    assert "todays_important_task" in summary
    assert summary["todays_important_task"]["due_today"] is True
    assert "recommended_next_action" in summary
    assert "action_url" in summary["recommended_next_action"]
    assert summary["stale_count"] == 0


def test_summary_with_tasks_and_stale_apps():
    """Summary correctly extracts high-priority pending task and stale applications."""
    tasks = [
        {"id": "t1", "title": "System Design Revision", "priority": "Low", "completed": False},
        {"id": "t2", "title": "Solve 2 Leetcode Trees Problems", "priority": "High", "completed": False},
    ]
    apps = [
        {
            "id": "app_1",
            "company_name": "Google",
            "role_title": "SWE",
            "days_inactive": 15,
            "deadline": "2026-12-05",
        }
    ]
    analyses = [{"score": 85, "role": "Software Engineer"}]

    res = build_personalized_homepage_summary(
        student_id="student_123",
        applications=apps,
        tasks=tasks,
        recent_analyses=analyses,
    )
    assert res["success"] is True
    summary = res["summary"]
    assert summary["todays_important_task"]["title"] == "Solve 2 Leetcode Trees Problems"
    assert summary["stale_count"] == 1
    assert summary["stale_applications"][0]["company"] == "Google"
    assert summary["recent_score"]["score"] == 85
    assert len(summary["upcoming_deadlines"]) == 1
    assert "Follow up on your application" in summary["recommended_next_action"]["text"]


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_homepage_summary():
    """Test /api/homepage/summary endpoint."""
    client = _make_app().test_client()
    resp = client.get("/api/homepage/summary")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert "summary" in data
    assert "todays_important_task" in data["summary"]
