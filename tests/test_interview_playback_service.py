"""
Tests for Browser-based Mock Interview Playback Service and API endpoints (Issue #817).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.interview_playback_service import (
    register_playback_session,
    get_playback_session,
    update_answer_personal_notes,
)


def test_register_and_playback():
    """Verify registration, timestamp layout, and playback retrieval."""
    sess_id = "test_sess_817"
    answers = [
        {"id": "q1", "question": "Tell me about yourself", "start_time_seconds": 0, "end_time_seconds": 45},
        {"id": "q2", "question": "Explain quicksort", "start_time_seconds": 50, "end_time_seconds": 120},
    ]
    res = register_playback_session(
        session_id=sess_id,
        student_id="student_1",
        title="Technical Round 1",
        duration_seconds=120,
        answers=answers,
    )
    assert res["success"] is True
    assert len(res["session"]["answers"]) == 2
    assert 1.5 in res["session"]["supported_playback_speeds"]

    fetch = get_playback_session(sess_id)
    assert fetch["success"] is True
    assert fetch["session"]["title"] == "Technical Round 1"


def test_update_notes():
    """Verify adding notes to a specific question answer."""
    sess_id = "test_sess_817_notes"
    register_playback_session(
        session_id=sess_id,
        student_id="student_1",
        title="Behavioral",
        answers=[{"id": "q_beh_1", "question": "Why Google?"}],
    )

    note_res = update_answer_personal_notes(
        session_id=sess_id,
        answer_id="q_beh_1",
        notes="Remember to mention Kubernetes contributions.",
    )
    assert note_res["success"] is True
    assert note_res["answer"]["personal_notes"] == "Remember to mention Kubernetes contributions."


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_playback():
    """Test interview playback endpoints via API."""
    client = _make_app().test_client()

    # Register
    resp = client.post(
        "/api/interview/playback/session_api_817",
        json={
            "title": "DSA Mock Interview",
            "answers": [{"id": "ans_1", "question": "Implement BFS"}],
        },
    )
    assert resp.status_code == 200

    # Get
    resp2 = client.get("/api/interview/playback/session_api_817")
    assert resp2.status_code == 200
    assert resp2.get_json()["session"]["title"] == "DSA Mock Interview"

    # Notes
    resp3 = client.post(
        "/api/interview/playback/session_api_817/answers/ans_1/notes",
        json={"notes": "Good queue explanation."},
    )
    assert resp3.status_code == 200
    assert resp3.get_json()["success"] is True
