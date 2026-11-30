"""
Tests for Question Difficulty Feedback Calibration Subsystem and API endpoint (Issue #818).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.question_difficulty_feedback import (
    submit_difficulty_feedback,
    evaluate_question_calibration,
)


def test_insufficient_data_initially():
    """Verify that fewer than 3 votes marks reliability as insufficient_data."""
    res = submit_difficulty_feedback(
        question_id="q_test_818_1",
        student_id="student_a",
        rating="too_easy",
    )
    assert res["success"] is True
    assert res["calibration"]["reliability"] == "insufficient_data"
    assert res["calibration"]["sample_size"] == 1


def test_calibration_shift_to_hard():
    """Verify consistent 'too_difficult' votes shifts calibrated difficulty."""
    q_id = "q_test_818_hard"
    for s_id in ["s1", "s2", "s3", "s4"]:
        submit_difficulty_feedback(
            question_id=q_id,
            student_id=s_id,
            rating="too_difficult",
            nominal_difficulty="Medium",
        )

    eval_res = evaluate_question_calibration(question_id=q_id, nominal_difficulty="Medium")
    assert eval_res["success"] is True
    cal = eval_res["calibration"]
    assert cal["reliability"] == "high"
    assert cal["calibrated_difficulty"] == "Hard"
    assert cal["next_question_sequence_action"] == "serve_foundational_followup"


def test_invalid_rating_rejected():
    """Verify invalid rating strings return an error."""
    res = submit_difficulty_feedback(
        question_id="q1",
        student_id="s1",
        rating="super_impossible",
    )
    assert res["success"] is False
    assert "Invalid rating" in res["error"]


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_question_difficulty_feedback():
    """Test API endpoint for submitting and fetching difficulty feedback."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/interview/questions/q_api_818/difficulty-feedback",
        json={"rating": "appropriate", "nominal_difficulty": "Medium"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "calibration" in data

    resp2 = client.get("/api/interview/questions/q_api_818/difficulty-feedback")
    assert resp2.status_code == 200
    data2 = resp2.get_json()
    assert data2["success"] is True
    assert data2["calibration"]["question_id"] == "q_api_818"
