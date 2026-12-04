"""
Tests for Skill Verification Quizzes, Verified Markers, Retake Cooldowns,
12-Month Expiry, Schema Validation, and Profile / Skill Gap Badge Display (#989).
"""

from __future__ import annotations

import copy
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from utils.skill_quiz_service import (
    DEFAULT_PASS_MARK,
    DEFAULT_QUIZ_BANK_PATH,
    DEFAULT_QUIZ_SCHEMA_PATH,
    DEFAULT_RETAKE_COOLDOWN_DAYS,
    DEFAULT_VALIDITY_DAYS,
    QUESTIONS_PER_QUIZ,
    RetakeLimitError,
    build_verified_skill_lookup,
    get_quiz_catalog,
    get_verified_badge_for_skill,
    get_verified_skills_for_student,
    load_quiz_bank,
    start_quiz,
    submit_quiz,
    validate_quiz_bank_data,
    validate_quiz_bank_file,
)


@pytest.fixture
def isolated_quiz_db(tmp_path, monkeypatch):
    """Isolate SQLite storage for skill quiz unit tests."""
    db_file = str(tmp_path / "skill_quiz_test.db")

    def _connect():
        conn = sqlite3.connect(db_file)
        conn.row_factory = sqlite3.Row
        return conn

    monkeypatch.setattr("utils.skill_quiz_service._get_connection", _connect)
    return db_file


def _correct_answers_for_quiz(quiz_payload, correct_count=10):
    """Build an answer map with exact `correct_count` right answers using the bank."""
    bank = load_quiz_bank()
    entry = next(
        s for s in bank["skills"] if s["skill_key"] == quiz_payload["skill_key"]
    )
    by_id = {q["id"]: q for q in entry["questions"]}

    answers = {}
    for idx, q in enumerate(quiz_payload["questions"]):
        right_idx = by_id[q["id"]]["correct_index"]
        if idx < correct_count:
            answers[q["id"]] = right_idx
        else:
            answers[q["id"]] = (right_idx + 1) % 4
    return answers


class TestQuizBankSchemaValidation:
    def test_repository_quiz_bank_passes_strict_schema_validation(self):
        result = validate_quiz_bank_file(
            data_path=DEFAULT_QUIZ_BANK_PATH,
            schema_path=DEFAULT_QUIZ_SCHEMA_PATH,
        )
        assert result["valid"] is True, result["errors"]
        assert result["errors"] == []
        assert result["skill_count"] >= 6
        assert result["question_count"] == result["skill_count"] * QUESTIONS_PER_QUIZ

    def test_schema_validation_rejects_fewer_than_10_questions(self):
        data = copy.deepcopy(load_quiz_bank())
        data["skills"][0]["questions"] = data["skills"][0]["questions"][:9]
        result = validate_quiz_bank_data(data)
        assert result["valid"] is False
        assert any("exactly 10 items" in err for err in result["errors"])

    def test_schema_validation_rejects_out_of_range_or_boolean_correct_index(self):
        data = copy.deepcopy(load_quiz_bank())
        data["skills"][0]["questions"][0]["correct_index"] = 4
        data["skills"][0]["questions"][1]["correct_index"] = True
        result = validate_quiz_bank_data(data)
        assert result["valid"] is False
        assert len(result["errors"]) >= 2

    def test_schema_validation_rejects_duplicate_question_ids_and_options(self):
        data = copy.deepcopy(load_quiz_bank())
        dup_id = data["skills"][0]["questions"][0]["id"]
        data["skills"][1]["questions"][0]["id"] = dup_id
        data["skills"][0]["questions"][2]["options"][1] = data["skills"][0]["questions"][2]["options"][0]
        result = validate_quiz_bank_data(data)
        assert result["valid"] is False
        assert any("Duplicate question id" in err for err in result["errors"])
        assert any("4 distinct choices" in err for err in result["errors"])


class TestQuizExecutionScoringLimitsExpiry:
    def test_start_quiz_randomizes_order_and_hides_answers(self, isolated_quiz_db):
        t0 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
        quiz_a = start_quiz("student_rand", "python", seed=101, now=t0)
        quiz_b = start_quiz("student_rand", "python", seed=202, now=t0)

        assert len(quiz_a["questions"]) == QUESTIONS_PER_QUIZ
        assert quiz_a["pass_mark"] == DEFAULT_PASS_MARK
        ids_a = [q["id"] for q in quiz_a["questions"]]
        ids_b = [q["id"] for q in quiz_b["questions"]]
        assert set(ids_a) == set(ids_b)
        assert ids_a != ids_b

        for q in quiz_a["questions"]:
            assert "correct_index" not in q
            assert "explanation" not in q
            assert len(q["options"]) == 4

    def test_failing_quiz_records_attempt_without_verified_marker(self, isolated_quiz_db):
        t0 = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
        quiz = start_quiz("student_fail", "python", seed=7, now=t0)
        answers = _correct_answers_for_quiz(quiz, correct_count=DEFAULT_PASS_MARK - 1)

        result = submit_quiz(
            "student_fail",
            quiz["attempt_id"],
            answers,
            now=t0 + timedelta(minutes=5),
        )
        assert result["score"] == DEFAULT_PASS_MARK - 1
        assert result["passed"] is False
        assert result["verified"] is False
        assert result["verified_at"] is None
        assert result["expires_at"] is None
        assert get_verified_skills_for_student(
            "student_fail", now=t0 + timedelta(minutes=6)
        ) == []

    def test_passing_quiz_awards_verified_marker_and_expires_after_12_months(
        self, isolated_quiz_db
    ):
        t0 = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
        quiz = start_quiz("student_pass", "python", seed=12, now=t0)
        answers = _correct_answers_for_quiz(quiz, correct_count=DEFAULT_PASS_MARK)
        submit_time = t0 + timedelta(minutes=4)

        result = submit_quiz("student_pass", quiz["attempt_id"], answers, now=submit_time)
        assert result["score"] == DEFAULT_PASS_MARK
        assert result["passed"] is True
        assert result["verified"] is True

        expected_expiry = submit_time + timedelta(days=DEFAULT_VALIDITY_DAYS)
        assert result["expires_at"] == expected_expiry.isoformat()

        # Active just before 12 months
        before_expiry = expected_expiry - timedelta(hours=1)
        active = get_verified_skills_for_student("student_pass", now=before_expiry)
        assert len(active) == 1
        assert active[0]["skill_key"] == "python"
        assert active[0]["skill_name"] == "Python"

        # Alias matching works while active
        lookup = build_verified_skill_lookup("student_pass", now=before_expiry)
        assert get_verified_badge_for_skill("Python 3", lookup) is not None
        assert get_verified_badge_for_skill("python", lookup) is not None

        # Expired at exact 12-month boundary
        after_expiry = expected_expiry + timedelta(seconds=1)
        assert get_verified_skills_for_student("student_pass", now=after_expiry) == []
        expired_lookup = build_verified_skill_lookup("student_pass", now=after_expiry)
        assert get_verified_badge_for_skill("Python", expired_lookup) is None

        catalog = get_quiz_catalog("student_pass", now=after_expiry)
        py_entry = next(item for item in catalog if item["skill_key"] == "python")
        assert py_entry["is_verified"] is False
        assert py_entry["expired"] is True

    def test_retake_limit_blocks_within_7_days_and_unlocks_after(self, isolated_quiz_db):
        t0 = datetime(2026, 3, 1, 9, 0, tzinfo=timezone.utc)
        quiz = start_quiz("student_cooldown", "sql", seed=3, now=t0)
        answers = _correct_answers_for_quiz(quiz, correct_count=4)
        completed_at = t0 + timedelta(minutes=3)
        submit_quiz("student_cooldown", quiz["attempt_id"], answers, now=completed_at)

        # Blocked after 6 days 23 hours
        too_soon = completed_at + timedelta(days=DEFAULT_RETAKE_COOLDOWN_DAYS) - timedelta(hours=1)
        with pytest.raises(RetakeLimitError) as exc_info:
            start_quiz("student_cooldown", "sql", now=too_soon)
        assert exc_info.value.remaining_seconds > 0

        catalog = get_quiz_catalog("student_cooldown", now=too_soon)
        sql_entry = next(item for item in catalog if item["skill_key"] == "sql")
        assert sql_entry["can_attempt"] is False

        # Other skills remain attemptable for the same student
        git_quiz = start_quiz("student_cooldown", "git", seed=5, now=too_soon)
        assert git_quiz["skill_key"] == "git"

        # Unlocked once 7 full days have elapsed
        after_cooldown = completed_at + timedelta(days=DEFAULT_RETAKE_COOLDOWN_DAYS)
        retake_quiz = start_quiz("student_cooldown", "sql", seed=9, now=after_cooldown)
        assert retake_quiz["skill_key"] == "sql"

    def test_other_student_cannot_submit_attempt(self, isolated_quiz_db):
        t0 = datetime(2026, 4, 10, 15, 0, tzinfo=timezone.utc)
        quiz = start_quiz("owner_student", "docker", seed=1, now=t0)
        answers = _correct_answers_for_quiz(quiz, correct_count=10)
        with pytest.raises(PermissionError):
            submit_quiz("other_student", quiz["attempt_id"], answers, now=t0)


class TestSkillVerificationFlaskUI:
    @pytest.fixture
    def flask_quiz_env(self, tmp_path, monkeypatch):
        import config
        from db.migrations import run_migrations
        from utils.database import get_db_connection

        db_path = str(tmp_path / "flask_skill_quiz.db")
        monkeypatch.setattr(config, "DATABASE_PATH", db_path)
        run_migrations(db_path)

        student_id = "quiz_ui_student"
        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO student_profiles (
                    student_id, full_name, skills
                ) VALUES (?, ?, ?)
                """,
                (student_id, "Ada Student", "Python, SQL, Docker"),
            )
            analysis_id = str(uuid.uuid4())
            results_payload = {
                "overall_score": 82,
                "skills_comparison": {
                    "matched_skills": ["Python"],
                    "missing_skills": ["SQL"],
                    "matched_count": 1,
                    "missing_count": 1,
                    "match_percentage": 50,
                    "missing_percentage": 50,
                },
                "skill_gap": [
                    {
                        "skill": "Python",
                        "importance": "High",
                        "priority": "Medium",
                        "is_required": True,
                    },
                    {
                        "skill": "SQL",
                        "importance": "High",
                        "priority": "High",
                        "is_required": True,
                    },
                ],
                "matched_skills": ["Python"],
            }
            conn.execute(
                """
                INSERT INTO analyses (
                    id, resume_filename, company_name, job_description,
                    results_json, student_id, target_role
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    "ada_resume.pdf",
                    "Acme Corp",
                    "Seeking Python and SQL engineer",
                    json.dumps(results_payload),
                    student_id,
                    "Backend Engineer",
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return {"student_id": student_id, "analysis_id": analysis_id, "db_path": db_path}

    def test_quiz_api_flow_cooldown_and_verified_marker_on_profile_and_skill_gap(
        self, client, flask_quiz_env
    ):
        student_id = flask_quiz_env["student_id"]
        analysis_id = flask_quiz_env["analysis_id"]

        with client.session_transaction() as sess:
            sess["user_id"] = student_id
            sess["student_id"] = student_id

        # Hub page loads cleanly
        hub_resp = client.get("/skills-verification")
        assert hub_resp.status_code == 200
        assert b"Skill Verification Quizzes" in hub_resp.data

        # Start Python quiz via API and ensure answers aren't leaked
        start_resp = client.post("/api/skills-quiz/python/start", json={})
        assert start_resp.status_code == 200
        quiz = start_resp.get_json()["quiz"]
        assert len(quiz["questions"]) == 10
        assert all("correct_index" not in q for q in quiz["questions"])

        # Submit passing answers (8/10)
        answers = _correct_answers_for_quiz(quiz, correct_count=8)
        submit_resp = client.post(
            f"/api/skills-quiz/{quiz['attempt_id']}/submit",
            json={"answers": answers},
        )
        assert submit_resp.status_code == 200
        result = submit_resp.get_json()["result"]
        assert result["passed"] is True
        assert result["verified"] is True

        # Retaking immediately via HTTP returns 429 cooldown limit
        retake_resp = client.post("/api/skills-quiz/python/start", json={})
        assert retake_resp.status_code == 429
        assert retake_resp.get_json()["code"] == "retake_limit"

        # Profile view renders Verified marker
        profile_resp = client.get("/profile")
        assert profile_resp.status_code == 200
        profile_html = profile_resp.data.decode("utf-8")
        assert "skill-verified-badge" in profile_html
        assert "Verified" in profile_html

        # Skill Gap / Dashboard view renders Verified marker
        dash_resp = client.get(f"/dashboard/{analysis_id}")
        assert dash_resp.status_code == 200
        dash_html = dash_resp.data.decode("utf-8")
        assert "skill-verified-badge" in dash_html

        # Expire the verification in DB and confirm badge disappears from Profile & Skill Gap
        from utils.database import get_db_connection

        expired_ts = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        conn = get_db_connection()
        try:
            conn.execute(
                "UPDATE skill_verifications SET expires_at = ? WHERE student_id = ? AND skill_key = 'python'",
                (expired_ts, student_id),
            )
            conn.commit()
        finally:
            conn.close()

        profile_after = client.get("/profile")
        assert "skill-verified-badge" not in profile_after.data.decode("utf-8")
        dash_after = client.get(f"/dashboard/{analysis_id}")
        assert "skill-verified-badge" not in dash_after.data.decode("utf-8")
