import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.peer_rubric import peer_rubric_bp
from config import Config
from utils.peer_rubric_engine import (
    RUBRIC_DIMENSIONS,
    PeerRubricError,
    delete_peer_rubric_session,
    list_peer_rubric_sessions,
    normalize_and_score_rubric,
    render_shareable_markdown_feedback,
    save_peer_rubric_session,
)


@pytest.fixture
def isolated_rubric_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_peer_rubric.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_rubric_app(isolated_rubric_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-rubric-secret"
    test_app.register_blueprint(peer_rubric_bp)
    return test_app


def test_rubric_scoring_across_6_dimensions_and_markdown_generation():
    assert len(RUBRIC_DIMENSIONS) == 6

    scored = normalize_and_score_rubric(
        {
            "interviewee_name": "Tejas Kulkarni",
            "interviewer_name": "Aditya Mahajan",
            "problem_title": "Merge K Sorted Lists",
            "round_type": "DSA & Problem Solving",
            "session_date": "2026-12-02",
            "ratings": {
                "problem_clarification": 5,
                "algorithmic_approach": 5,
                "edge_cases_testing": 4,
                "code_cleanliness": 4,
                "complexity_analysis": 5,
                "communication_collaboration": 4,
            },
            "strengths": "Identified min-heap complexity O(N log K) immediately\nClean comparator implementation",
            "action_items": "Verify empty-sublist edge case before running dry run",
        }
    )

    assert scored["total_score"] == 27
    assert scored["max_score"] == 30
    assert scored["percentage_score"] == 90.0
    assert "Strong Hire Signal" in scored["readiness_band"]

    md = render_shareable_markdown_feedback(scored)
    assert "# Peer Mock Interview Scorecard — Tejas Kulkarni" in md
    assert "| Problem Clarification & Constraints | **5 / 5** |" in md
    assert "## Key Strengths" in md
    assert "## Actionable Next Steps" in md
    assert "- [ ] Verify empty-sublist edge case before running dry run" in md


def test_sqlite_session_persistence_and_validation_guards(isolated_rubric_db):
    user_id = "user-peer-1"
    valid_ratings = {dim["id"]: 4 for dim in RUBRIC_DIMENSIONS}

    saved = save_peer_rubric_session(
        user_id=user_id,
        payload={
            "interviewee_name": "Riya Sharma",
            "problem_title": "Rate Limiter LLD",
            "ratings": valid_ratings,
            "strengths": "Clear interface separation",
            "action_items": "Discuss thread safety under concurrent bursts",
        },
        db_path=isolated_rubric_db,
    )
    assert saved["total_score"] == 24
    assert "Riya Sharma" in saved["markdown_summary"]

    sessions = list_peer_rubric_sessions(user_id=user_id, db_path=isolated_rubric_db)
    assert len(sessions) == 1

    assert delete_peer_rubric_session(
        user_id=user_id, session_id=saved["id"], db_path=isolated_rubric_db
    ) is True
    assert list_peer_rubric_sessions(user_id=user_id, db_path=isolated_rubric_db) == []

    # Out-of-range rating (6 > 5) must be rejected
    bad_ratings = dict(valid_ratings)
    bad_ratings["code_cleanliness"] = 6
    with pytest.raises(PeerRubricError, match="between 1 and 5"):
        normalize_and_score_rubric(
            {
                "interviewee_name": "Riya Sharma",
                "problem_title": "Rate Limiter",
                "ratings": bad_ratings,
            }
        )


def test_peer_rubric_blueprint_routes(standalone_rubric_app):
    client = standalone_rubric_app.test_client()

    page = client.get("/peer-rubric")
    assert page.status_code == 200
    assert "Peer Mock Interview Partner Rubric & Scorecard" in page.get_data(as_text=True)

    ratings = {dim["id"]: 5 for dim in RUBRIC_DIMENSIONS}
    create_resp = client.post(
        "/api/peer-rubric/sessions",
        json={
            "interviewee_name": "Saurabh Joshi",
            "interviewer_name": "Aditya Mahajan",
            "problem_title": "Dijkstra Shortest Path",
            "ratings": ratings,
            "strengths": "Optimal priority queue implementation",
            "action_items": "Handle disconnected graph nodes explicitly",
        },
    )
    assert create_resp.status_code == 201
    session_obj = create_resp.get_json()["session"]
    assert session_obj["total_score"] == 30

    md_resp = client.get(f"/api/peer-rubric/sessions/{session_obj['id']}/export.md")
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["Content-Type"]
    assert b"# Peer Mock Interview Scorecard" in md_resp.data
