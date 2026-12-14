import json
import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.interview_experiences import interview_experiences_bp
from config import Config
from utils.interview_exp_store import (
    InterviewExperienceError,
    create_interview_experience,
    delete_interview_experience,
    export_interview_experiences,
    search_interview_experiences,
)


@pytest.fixture
def isolated_exp_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_interview_exp.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_exp_app(isolated_exp_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(interview_experiences_bp)
    return test_app


def test_sqlite_experience_store_filters_by_company_role_difficulty_and_verdict(isolated_exp_db):
    created = create_interview_experience(
        payload={
            "company_name": "Razorpay",
            "role_title": "SDE-1 Payments",
            "drive_year": 2026,
            "difficulty": "Hard",
            "verdict": "Selected",
            "ctc_lpa": 24.0,
            "rounds_summary": "Round 1: OA. Round 2: Distributed Payments LLD. Round 3: Hiring Manager.",
            "questions_asked": "Design an idempotent payment capture API.\nExplain 2-phase commit vs. Saga pattern.",
            "prep_tips": "Focus on database locking and idempotency keys.",
            "contributor_alias": "Aditya M.",
        },
        db_path=isolated_exp_db,
    )
    assert created["company_name"] == "Razorpay"
    assert len(created["questions_asked"]) == 2

    filtered = search_interview_experiences(
        company_query="Razorpay",
        role_query="Payments",
        difficulty="Hard",
        verdict="Selected",
        db_path=isolated_exp_db,
    )
    assert filtered["matched_count"] == 1
    assert filtered["experiences"][0]["id"] == created["id"]

    md_text, md_mime, md_name = export_interview_experiences(filtered, export_format="markdown")
    assert "text/markdown" in md_mime
    assert md_name == "campus_interview_experiences.md"
    assert "## 1. Razorpay — SDE-1 Payments (2026)" in md_text

    json_text, json_mime, json_name = export_interview_experiences(filtered, export_format="json")
    assert "application/json" in json_mime
    parsed = json.loads(json_text)
    assert parsed["matched_count"] == 1

    assert delete_interview_experience(created["id"], db_path=isolated_exp_db) is True


def test_validation_guards_reject_missing_company_or_questions(isolated_exp_db):
    with pytest.raises(InterviewExperienceError, match="Company name is required"):
        create_interview_experience({"company_name": ""}, db_path=isolated_exp_db)

    with pytest.raises(InterviewExperienceError, match="at least one interview question"):
        create_interview_experience(
            {
                "company_name": "Wipro",
                "role_title": "Project Engineer",
                "rounds_summary": "Round 1: Aptitude and coding test followed by HR.",
                "questions_asked": "",
            },
            db_path=isolated_exp_db,
        )


def test_interview_experiences_blueprint_routes(standalone_exp_app):
    client = standalone_exp_app.test_client()

    page = client.get("/interview-experiences")
    assert page.status_code == 200
    assert "Company Interview Experience & Question Bank Logger" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/interview-experiences",
        json={
            "company_name": "Zoho",
            "role_title": "Member Technical Staff",
            "difficulty": "Medium",
            "verdict": "Not Selected",
            "rounds_summary": "Round 1: C/Java output prediction. Round 2: LLD console app.",
            "questions_asked": "Build a console-based railway reservation system.",
        },
    )
    assert create_resp.status_code == 201

    search_resp = client.get("/api/interview-experiences?company=Zoho&verdict=Not%20Selected")
    assert search_resp.status_code == 200
    assert search_resp.get_json()["matched_count"] == 1

    export_resp = client.get("/api/interview-experiences/export?format=json&company=Zoho")
    assert export_resp.status_code == 200
    assert "application/json" in export_resp.headers["Content-Type"]
