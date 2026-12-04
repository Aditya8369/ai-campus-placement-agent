import json
import sqlite3

import pytest

import config
from app import app
from utils.database import (
    get_analysis_by_id,
    init_db,
    save_analysis,
    update_analysis_section,
)

ANALYSIS_ID = "analysis-column-944"

PAYLOAD = {
    "ats_score": 88,
    "skill_gap": [
        {"skill": "Kubernetes", "importance": "High"},
        {"skill": "Terraform", "importance": "Medium"},
    ],
    "job_match": {"match_percentage": 72, "missing_skills": ["Kubernetes", "Terraform"]},
    "failed_sections": {"interview_questions": "timeout"},
    "section_status": {"interview_questions": "failed"},
}


@pytest.fixture
def real_schema_db(tmp_path, monkeypatch):
    db_path = str(tmp_path / "placement_column.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    init_db()
    return db_path


def assert_column(db_path, expected):
    conn = sqlite3.connect(db_path)
    try:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(analyses)")}
        assert expected in columns
        assert "result_json" not in columns
    finally:
        conn.close()


def test_analyses_table_only_has_results_json(real_schema_db):
    assert_column(real_schema_db, "results_json")


def test_get_analysis_by_id_deserializes_stored_payload(real_schema_db):
    save_analysis(
        ANALYSIS_ID,
        "resume.pdf",
        "Google",
        "SDE role",
        dict(PAYLOAD),
        student_id="student-944",
    )

    record = get_analysis_by_id(ANALYSIS_ID)
    assert record is not None
    assert record["result"] == PAYLOAD
    assert record["result"]["ats_score"] == 88


def test_update_analysis_section_persists_and_returns_payload(real_schema_db):
    save_analysis(
        ANALYSIS_ID,
        "resume.pdf",
        "Google",
        "SDE role",
        dict(PAYLOAD),
        student_id="student-944",
    )

    questions = [{"category": "Technical", "question": "Explain WAL mode."}]
    patched = update_analysis_section(
        analysis_id=ANALYSIS_ID,
        section_db_key="interview_questions",
        section_payload=questions,
        section_key="interview_questions",
    )

    assert patched["interview_questions"] == questions
    assert patched["ats_score"] == 88
    assert "interview_questions" not in patched["failed_sections"]
    assert patched["section_status"]["interview_questions"] == "completed"

    # The write must land in the column the schema actually defines.
    conn = sqlite3.connect(real_schema_db)
    try:
        stored = json.loads(conn.execute(
            "SELECT results_json FROM analyses WHERE id = ?", (ANALYSIS_ID,)
        ).fetchone()[0])
    finally:
        conn.close()
    assert stored["interview_questions"] == questions

    reloaded = get_analysis_by_id(ANALYSIS_ID)
    assert reloaded["result"]["interview_questions"] == questions


def test_skill_certifications_endpoint_sees_skill_gaps(real_schema_db):
    save_analysis(
        ANALYSIS_ID,
        "resume.pdf",
        "Google",
        "SDE role",
        dict(PAYLOAD),
        student_id="student-944",
    )

    app.config["TESTING"] = True
    client = app.test_client()
    resp = client.get(f"/api/analysis/{ANALYSIS_ID}/skill-certifications")

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["count"] == 2
