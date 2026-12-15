import sqlite3
import tempfile
from pathlib import Path

import pytest

from app import app
from config import Config
from utils.section_feedback import (
    SectionFeedbackError,
    get_feedback_db_connection,
    record_anonymous_feedback,
)
from utils.summarize_feedback import main as summarize_cli_main
from utils.summarize_feedback import summarize_section_feedback


@pytest.fixture
def isolated_feedback_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_feedback.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        monkeypatch.setattr(Config, "PROMPT_VERSION", "2026.12.1")
        yield str(db_path)


def test_feedback_table_schema_contains_zero_personal_or_resume_columns(isolated_feedback_db):
    conn = get_feedback_db_connection(isolated_feedback_db)
    try:
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(section_feedback)").fetchall()}
    finally:
        conn.close()

    assert cols == {"id", "section_name", "rating", "prompt_version", "reason", "created_at"}
    forbidden_cols = {"user_id", "analysis_id", "resume_text", "email", "ip_address", "session_id"}
    assert cols.isdisjoint(forbidden_cols)


def test_record_anonymous_feedback_redacts_pii_in_optional_reason(isolated_feedback_db):
    saved = record_anonymous_feedback(
        section_name="roadmap",
        rating="down",
        reason="Missing system design links; reach me at alice@example.com or +91 9876543210",
        db_path=isolated_feedback_db,
    )

    assert saved["section_name"] == "roadmap"
    assert saved["rating"] == "down"
    assert saved["prompt_version"] == "2026.12.1"
    assert "alice@example.com" not in saved["reason"]
    assert "9876543210" not in saved["reason"]
    assert "[REDACTED_EMAIL]" in saved["reason"]
    assert "[REDACTED_PHONE]" in saved["reason"]


def test_invalid_section_or_rating_rejected(isolated_feedback_db):
    with pytest.raises(SectionFeedbackError, match="Invalid section"):
        record_anonymous_feedback(
            section_name="unknown_block",
            rating="up",
            db_path=isolated_feedback_db,
        )

    with pytest.raises(SectionFeedbackError, match="Rating must be either 'up' or 'down'"):
        record_anonymous_feedback(
            section_name="skill_gaps",
            rating="5_stars",
            db_path=isolated_feedback_db,
        )


def test_summarize_feedback_script_and_api_endpoint(isolated_feedback_db, capsys):
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    # Submit feedback via REST endpoint (passing extra sensitive keys to ensure they are ignored)
    resp1 = client.post(
        "/api/feedback/section",
        json={
            "section_name": "skill_gaps",
            "rating": "up",
            "reason": "Actionable project ideas",
            "resume_text": "SENSITIVE_RESUME_SHOULD_NEVER_BE_STORED",
            "user_id": "secret-user-123",
        },
    )
    assert resp1.status_code == 201

    resp2 = client.post(
        "/api/feedback/section",
        json={
            "section_name": "skill_gaps",
            "rating": "down",
            "reason": "Too generic for ML roles",
        },
    )
    assert resp2.status_code == 201

    resp3 = client.post(
        "/api/feedback/section",
        json={
            "section_name": "interview_questions",
            "rating": "up",
        },
    )
    assert resp3.status_code == 201

    # Verify raw SQLite file contains zero trace of sensitive payload fields
    raw_bytes = Path(isolated_feedback_db).read_bytes()
    assert b"SENSITIVE_RESUME_SHOULD_NEVER_BE_STORED" not in raw_bytes
    assert b"secret-user-123" not in raw_bytes

    # Verify programmatic summary
    summary = summarize_section_feedback(db_path=isolated_feedback_db)
    assert summary["overall"]["total"] == 3
    assert summary["overall"]["thumbs_up"] == 2
    assert summary["overall"]["thumbs_down"] == 1
    assert summary["sections"]["skill_gaps"]["approval_rate_pct"] == 50.0
    assert summary["sections"]["interview_questions"]["approval_rate_pct"] == 100.0

    # Verify CLI summary script output
    exit_code = summarize_cli_main(["--db-path", isolated_feedback_db])
    assert exit_code == 0
    captured = capsys.readouterr().out
    assert "skill_gaps" in captured
    assert "50.0%" in captured
