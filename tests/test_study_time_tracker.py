"""
Tests for Study Time Tracker, Timer Capping, and Weekly Chart Aggregation (#917).
==================================================================================
Covers:
1. Sessions can be started, stopped, and added manually.
2. The weekly chart aggregation matches the stored session data per topic.
3. Forgotten timers (> 4 hours) are capped and flagged with capping reason.
4. Manual entries > 4 hours are capped and flagged.
5. REST API endpoints for timer status, start, stop, manual log, and weekly summary.
"""

from datetime import datetime, date, timedelta, timezone
import json
import pytest

from app import app
from utils.database import get_db_connection
from utils.study_time_tracker import (
    StudyTimeTrackerService,
    ensure_study_time_tables,
    VALID_TOPICS,
    DEFAULT_MAX_SESSION_HOURS,
    DEFAULT_MAX_SESSION_SECONDS
)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client


@pytest.fixture
def clean_db():
    ensure_study_time_tables()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM study_sessions WHERE student_id LIKE 'test_study_%'")
        conn.commit()
    yield
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM study_sessions WHERE student_id LIKE 'test_study_%'")
        conn.commit()


def test_start_and_stop_session(clean_db):
    """Criterion 1: Sessions can be started and stopped."""
    tracker = StudyTimeTrackerService()
    student_id = "test_study_alice"

    # Start coding session
    session = tracker.start_session(student_id, "coding", notes="Binary Trees Practice")
    assert session["status"] == "IN_PROGRESS"
    assert session["topic"] == "coding"

    active = tracker.get_active_session(student_id)
    assert active is not None
    assert active["id"] == session["session_id"]
    assert active["status"] == "IN_PROGRESS"

    # Stop session
    stopped = tracker.stop_session(session["session_id"], student_id)
    assert stopped["status"] == "COMPLETED"
    assert stopped["is_capped"] == 0
    assert stopped["duration_seconds"] >= 0

    # No active session left
    assert tracker.get_active_session(student_id) is None


def test_manual_session_logging(clean_db):
    """Criterion 1: Sessions can be added manually."""
    tracker = StudyTimeTrackerService()
    student_id = "test_study_bob"

    # Log 45 minutes of interview practice
    logged = tracker.log_manual_session(
        student_id=student_id,
        topic="interview",
        duration_minutes=45.0,
        session_date=date.today().isoformat(),
        notes="Behavioral STAR questions"
    )

    assert logged["status"] == "COMPLETED"
    assert logged["is_manual"] == 1
    assert logged["duration_seconds"] == 45 * 60
    assert logged["is_capped"] == 0
    assert logged["topic"] == "interview"


def test_forgotten_timer_is_capped_and_flagged(clean_db):
    """Criterion 3: A forgotten timer is capped and flagged."""
    tracker = StudyTimeTrackerService(max_session_hours=4.0)
    student_id = "test_study_forgotten"

    # Insert a simulated session started 6 hours ago
    six_hours_ago = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO study_sessions (student_id, topic, start_time, status, is_manual, is_capped)
            VALUES (?, 'coding', ?, 'IN_PROGRESS', 0, 0)
        """, (student_id, six_hours_ago))
        session_id = cursor.lastrowid
        conn.commit()

    # Stop forgotten session
    stopped = tracker.stop_session(session_id, student_id)
    assert stopped["status"] == "COMPLETED"
    assert stopped["is_capped"] == 1
    # Duration must be capped at 4 hours = 14400 seconds
    assert stopped["duration_seconds"] == 14400
    assert "automatically capped at 4 hours" in stopped["capped_reason"]


def test_manual_session_over_cap_is_capped(clean_db):
    """Manual sessions exceeding cap are also capped and flagged."""
    tracker = StudyTimeTrackerService(max_session_hours=4.0)
    student_id = "test_study_charlie"

    # Log 300 minutes (5 hours) -> exceeds 240 mins (4 hours)
    logged = tracker.log_manual_session(
        student_id=student_id,
        topic="aptitude",
        duration_minutes=300.0
    )
    assert logged["is_capped"] == 1
    assert logged["duration_seconds"] == 240 * 60
    assert "exceeded 4h cap" in logged["capped_reason"]


def test_weekly_chart_matches_stored_data(clean_db):
    """Criterion 2: The weekly chart matches the stored data."""
    tracker = StudyTimeTrackerService()
    student_id = "test_study_analytics"
    today = date.today()

    # Log 1 hour coding today
    tracker.log_manual_session(student_id, "coding", 60.0, session_date=today.isoformat())
    # Log 2 hours aptitude today
    tracker.log_manual_session(student_id, "aptitude", 120.0, session_date=today.isoformat())
    # Log 1.5 hours interview yesterday
    yesterday = today - timedelta(days=1)
    tracker.log_manual_session(student_id, "interview", 90.0, session_date=yesterday.isoformat())
    # Log 0.5 hours resume 2 days ago
    two_days_ago = today - timedelta(days=2)
    tracker.log_manual_session(student_id, "resume", 30.0, session_date=two_days_ago.isoformat())

    weekly = tracker.get_weekly_study_data(student_id, end_date=today)

    assert weekly["student_id"] == student_id
    assert len(weekly["chart_labels"]) == 7
    assert len(weekly["chart_dates"]) == 7

    # Check topic totals
    assert weekly["topic_totals"]["coding"] == 1.0
    assert weekly["topic_totals"]["aptitude"] == 2.0
    assert weekly["topic_totals"]["interview"] == 1.5
    assert weekly["topic_totals"]["resume"] == 0.5
    assert weekly["total_hours"] == 5.0

    # Check chart series alignment
    today_idx = weekly["chart_dates"].index(today.isoformat())
    assert weekly["chart_series"]["coding"][today_idx] == 1.0
    assert weekly["chart_series"]["aptitude"][today_idx] == 2.0

    yesterday_idx = weekly["chart_dates"].index(yesterday.isoformat())
    assert weekly["chart_series"]["interview"][yesterday_idx] == 1.5


def test_invalid_topic_and_duration_validation(clean_db):
    """Validation checks on invalid topics and negative durations."""
    tracker = StudyTimeTrackerService()
    student_id = "test_study_val"

    with pytest.raises(ValueError) as exc:
        tracker.start_session(student_id, "invalid_topic")
    assert "Invalid topic" in str(exc.value)

    with pytest.raises(ValueError) as exc_dur:
        tracker.log_manual_session(student_id, "coding", duration_minutes=-10)
    assert "greater than 0 minutes" in str(exc_dur.value)


def test_api_endpoints_integration(clean_db, client):
    """Test REST API routes for start, stop, status, manual log, and weekly chart data."""
    student_id = "test_study_api_user"

    with client.session_transaction() as sess:
        sess["user_id"] = student_id

    # 1. Start timer
    resp = client.post("/api/study-timer/start", json={"topic": "coding", "notes": "LeetCode drills"})
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["status"] == "success"
    session_id = data["session"]["session_id"]

    # 2. Status
    resp_stat = client.get(f"/api/study-timer/status?student_id={student_id}")
    assert resp_stat.status_code == 200
    stat_data = json.loads(resp_stat.data)
    assert stat_data["active_session"] is not None
    assert stat_data["active_session"]["id"] == session_id

    # 3. Stop timer
    resp_stop = client.post("/api/study-timer/stop", json={"session_id": session_id})
    assert resp_stop.status_code == 200
    stop_data = json.loads(resp_stop.data)
    assert stop_data["status"] == "success"
    assert stop_data["session"]["status"] == "COMPLETED"

    # 4. Manual log
    resp_man = client.post("/api/study-timer/log-manual", json={
        "topic": "resume",
        "duration_minutes": 60,
        "notes": "Action verbs revamp"
    })
    assert resp_man.status_code == 201
    man_data = json.loads(resp_man.data)
    assert man_data["session"]["duration_seconds"] == 3600

    # 5. Weekly summary API
    resp_wk = client.get(f"/api/study-timer/weekly?student_id={student_id}")
    assert resp_wk.status_code == 200
    wk_data = json.loads(resp_wk.data)["data"]
    assert wk_data["topic_totals"]["resume"] == 1.0
