"""
Tests for Interview Question Difficulty Calibrator utility and API endpoints (Issue #807).
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.question_difficulty_calibrator import (
    calibrate_question_difficulty,
    calibrate_question_batch,
)


# ── Unit tests ───────────────────────────────────────────────────────────────

def test_easy_question_detected():
    """A simple Fibonacci question should be calibrated as Easy."""
    result = calibrate_question_difficulty("Write a function to compute the Fibonacci sequence.")
    assert result["success"] is True
    assert result["difficulty"] == "Easy"
    assert result["signal_counts"]["easy"] >= 1


def test_medium_question_detected():
    """A binary search question should be calibrated as Medium."""
    result = calibrate_question_difficulty(
        "Implement binary search to find the target in a sorted array."
    )
    assert result["success"] is True
    assert result["difficulty"] == "Medium"


def test_hard_question_detected():
    """A system design question should be calibrated as Hard or Expert."""
    result = calibrate_question_difficulty(
        "Design a scalable distributed system like Twitter with microservices and load balancing."
    )
    assert result["success"] is True
    assert result["difficulty"] in ("Hard", "Expert")


def test_expert_question_detected():
    """A Paxos/distributed consensus question should be Expert."""
    result = calibrate_question_difficulty(
        "Implement the Raft consensus algorithm for a distributed transaction system."
    )
    assert result["success"] is True
    assert result["difficulty"] == "Expert"


def test_empty_question_error():
    """An empty question should return success=False."""
    result = calibrate_question_difficulty("")
    assert result["success"] is False
    assert "error" in result


def test_topics_detected():
    """Dynamic programming question should detect DP topic."""
    result = calibrate_question_difficulty(
        "Solve the 0/1 knapsack problem using dynamic programming."
    )
    assert result["success"] is True
    assert any("Dynamic" in t or "Programming" in t for t in result["detected_topics"])


def test_batch_calibration():
    """Batch calibration should return distribution and overall difficulty."""
    questions = [
        "Write a palindrome check function.",  # Easy
        "Implement binary search on a rotated sorted array.",  # Medium
        "Design system like YouTube using distributed microservices.",  # Hard/Expert
    ]
    result = calibrate_question_batch(questions=questions)
    assert result["success"] is True
    assert result["total_questions"] == 3
    assert "distribution" in result
    assert result["overall_difficulty"] in ("Medium", "Hard", "Expert")


def test_batch_empty_error():
    """Empty batch should return success=False."""
    result = calibrate_question_batch(questions=[])
    assert result["success"] is False


# ── API endpoint tests ───────────────────────────────────────────────────────

def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_single_calibration():
    """POST /api/interview/calibrate-difficulty returns difficulty label."""
    client = _make_app().test_client()
    payload = {"question": "Implement binary search on an array."}
    resp = client.post(
        "/api/interview/calibrate-difficulty",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert data["difficulty"] in ("Easy", "Medium", "Hard", "Expert")
    assert "preparation_time" in data


def test_api_batch_calibration():
    """POST /api/interview/calibrate-difficulty/batch returns distribution."""
    client = _make_app().test_client()
    payload = {
        "questions": [
            "Write a function to reverse a string.",
            "Design a scalable distributed system using microservices.",
        ]
    }
    resp = client.post(
        "/api/interview/calibrate-difficulty/batch",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert data["total_questions"] == 2
    assert "distribution" in data
