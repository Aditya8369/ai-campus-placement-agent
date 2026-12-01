"""
Tests for Question of the Day & Daily Streak Integration (#918).
================================================================
Covers:
1. The same question is shown to all users on a given day and changes the next day (tested with fixed dates).
2. Answering updates the student's preparation streak once per day.
3. Multiple answers on the same day do not falsely inflate the streak count.
4. Banks with too few questions fall back to repeats without errors (modulo arithmetic).
5. Archive returns past days' questions and previous answers.
6. REST API endpoints for GET /api/qotd, POST /api/qotd/submit, GET /api/qotd/archive.
"""

from datetime import date, datetime, timedelta, timezone
import json
import pytest

from app import app
from utils.database import get_db_connection
from utils.question_of_the_day_service import (
    QuestionOfTheDayService,
    ensure_qotd_tables
)
from db.streaks import get_student_streak


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client


@pytest.fixture
def clean_db():
    ensure_qotd_tables()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM daily_question_submissions WHERE student_id LIKE 'test_qotd_%'")
        cursor.execute("DELETE FROM preparation_activity_log WHERE student_id LIKE 'test_qotd_%'")
        cursor.execute("DELETE FROM student_streaks WHERE student_id LIKE 'test_qotd_%'")
        conn.commit()
    yield
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM daily_question_submissions WHERE student_id LIKE 'test_qotd_%'")
        cursor.execute("DELETE FROM preparation_activity_log WHERE student_id LIKE 'test_qotd_%'")
        cursor.execute("DELETE FROM student_streaks WHERE student_id LIKE 'test_qotd_%'")
        conn.commit()


def test_same_question_shown_to_all_users_on_given_day(clean_db):
    """Criterion 1: The same question is shown to all users on a given day and changes the next day."""
    service = QuestionOfTheDayService()

    # Fixed Clock Date 1
    fixed_day_1 = date(2026, 10, 20)
    q_alice_day1 = service.get_daily_status("test_qotd_alice", target_date=fixed_day_1)
    q_bob_day1 = service.get_daily_status("test_qotd_bob", target_date=fixed_day_1)

    # Both users see the exact same question
    assert q_alice_day1["question"]["id"] == q_bob_day1["question"]["id"]
    assert q_alice_day1["question"]["question"] == q_bob_day1["question"]["question"]
    assert q_alice_day1["question"]["date"] == "2026-10-20"

    # Fixed Clock Date 2 (Next Day)
    fixed_day_2 = date(2026, 10, 21)
    q_alice_day2 = service.get_daily_status("test_qotd_alice", target_date=fixed_day_2)

    # Next day changes deterministically
    assert q_alice_day2["question"]["id"] != q_alice_day1["question"]["id"]
    assert q_alice_day2["question"]["date"] == "2026-10-21"


def test_answering_updates_streak_once_per_day(clean_db):
    """Criterion 2: Answering updates the streak once per day."""
    service = QuestionOfTheDayService()
    student_id = "test_qotd_streak_student"

    # Today with fixed clock
    today = date.today()
    res1 = service.submit_answer(student_id, answer="4/9", target_date=today)
    assert res1["status"] == "success"
    assert res1["streak"]["current_streak"] == 1
    assert res1["streak"]["total_active_days"] == 1

    # Submitting again today must NOT inflate streak
    res1_duplicate = service.submit_answer(student_id, answer="4/9", target_date=today)
    assert res1_duplicate["streak"]["current_streak"] == 1
    assert res1_duplicate["streak"]["total_active_days"] == 1


def test_bank_with_too_few_questions_repeats_without_error(tmp_path):
    """Criterion 3: Banks with too few questions fall back to repeats without errors."""
    # Create isolated temp data dir with only 1 question
    single_question_file = tmp_path / "aptitude_questions.json"
    single_question_data = [
        {
            "id": "single_q",
            "category": "quantitative",
            "topic": "Solo Question",
            "difficulty": "easy",
            "question": "What is 2 + 2?",
            "options": ["3", "4", "5"],
            "answer": "4",
            "explanation": "2 + 2 is 4."
        }
    ]
    with open(single_question_file, "w", encoding="utf-8") as f:
        json.dump(single_question_data, f)

    # Create service pointing to this 1-item bank
    single_service = QuestionOfTheDayService(data_dir=tmp_path)

    # Rotating across 10 consecutive fixed dates
    start_d = date(2026, 12, 1)
    for i in range(10):
        test_d = start_d + timedelta(days=i)
        q = single_service.get_question_for_date(test_d)
        assert q["id"] == "single_q"
        assert q["question"] == "What is 2 + 2?"
        assert q["date"] == test_d.isoformat()


def test_archive_returns_previous_days(clean_db):
    """Small archive of previous days' questions is maintained."""
    service = QuestionOfTheDayService()
    student_id = "test_qotd_archive_user"
    base_date = date(2026, 11, 10)

    # Answer question on 2026-11-09
    yesterday = base_date - timedelta(days=1)
    service.submit_answer(student_id, answer="4/9", target_date=yesterday)

    archive = service.get_archive(student_id, limit_days=5, current_date=base_date)
    assert len(archive) == 5

    # Check yesterday's archived entry has answered status
    yesterday_entry = next((item for item in archive if item["date"] == yesterday.isoformat()), None)
    assert yesterday_entry is not None
    assert yesterday_entry["has_answered"] is True
    assert yesterday_entry["student_answer"] == "4/9"


def test_api_qotd_endpoints(clean_db, client):
    """Test REST API routes for QOTD status, submit, and archive."""
    student_id = "test_qotd_api_user"

    with client.session_transaction() as sess:
        sess["user_id"] = student_id

    # 1. GET QOTD Status
    resp = client.get(f"/api/qotd?student_id={student_id}")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["status"] == "success"
    assert data["data"]["question"] is not None
    assert data["data"]["has_answered"] is False

    # 2. POST Submit Answer
    sub_resp = client.post("/api/qotd/submit", json={"answer": "Option 1 or sample answer"})
    assert sub_resp.status_code == 200
    sub_data = json.loads(sub_resp.data)
    assert sub_data["status"] == "success"
    assert "explanation" in sub_data

    # 3. GET Status again (should be answered)
    resp_after = client.get(f"/api/qotd?student_id={student_id}")
    data_after = json.loads(resp_after.data)
    assert data_after["data"]["has_answered"] is True

    # 4. GET Archive
    arch_resp = client.get(f"/api/qotd/archive?student_id={student_id}&limit=3")
    assert arch_resp.status_code == 200
    arch_data = json.loads(arch_resp.data)
    assert arch_data["count"] == 3
