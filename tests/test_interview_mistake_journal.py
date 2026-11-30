"""
Tests for Technical Interview Mistake Journal and API endpoints (Issue #816).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.interview_mistake_journal import (
    log_interview_mistake,
    get_mistake_patterns_and_revision,
    mark_mistake_revised,
)


def test_log_and_pattern_analysis():
    """Verify logging mistakes produces correct patterns and revision lists."""
    student = "student_mistake_816"
    log_interview_mistake(
        student_id=student,
        problem_title="LRU Cache",
        category="missing_edge_cases",
        notes="Forgot capacity=0 and single element eviction",
        company="Amazon",
    )
    log_interview_mistake(
        student_id=student,
        problem_title="Serialize Binary Tree",
        category="missing_edge_cases",
        notes="Failed on null root",
        company="Google",
    )
    log_interview_mistake(
        student_id=student,
        problem_title="Two Sum",
        category="suboptimal_complexity",
        notes="Used O(N^2) brute force instead of hash map",
    )

    report = get_mistake_patterns_and_revision(student_id=student)
    assert report["success"] is True
    assert report["total_mistakes"] == 3
    assert report["category_distribution"]["missing_edge_cases"] == 2
    assert report["top_recurring_pattern"]["category"] == "missing_edge_cases"
    assert len(report["revision_list"]) == 3

    # Mark one revised
    m_id = report["revision_list"][0]["id"]
    mark_res = mark_mistake_revised(student_id=student, mistake_id=m_id)
    assert mark_res["success"] is True

    # Check unrevised count decreases
    report2 = get_mistake_patterns_and_revision(student_id=student)
    assert report2["unrevised_count"] == 2


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_mistake_journal():
    """Test mistake journal API endpoints."""
    client = _make_app().test_client()

    # Log
    resp = client.post(
        "/api/interview/mistakes",
        json={
            "problem_title": "Merge Intervals",
            "category": "time_management",
            "notes": "Spent 25 mins drawing before coding",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    m_id = data["entry"]["id"]

    # Get pattern report
    resp2 = client.get("/api/interview/mistakes")
    assert resp2.status_code == 200
    data2 = resp2.get_json()
    assert data2["success"] is True
    assert "category_distribution" in data2

    # Mark revised
    resp3 = client.post(f"/api/interview/mistakes/{m_id}/revise")
    assert resp3.status_code == 200
    assert resp3.get_json()["success"] is True
