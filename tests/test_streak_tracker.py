import sqlite3
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from flask import Flask

from blueprints.streak_tracker import streak_tracker_bp
from config import Config
from utils.streak_analytics import (
    StreakTrackerError,
    build_streak_and_weekly_digest,
    compute_streaks,
    record_daily_checkin,
    render_weekly_digest_markdown,
    save_weekly_goals,
)


@pytest.fixture
def db_with_existing_activity(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_streak_tracker.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))

        # Pre-populate existing application tables to verify read-only aggregation
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            "CREATE TABLE analyses (id TEXT PRIMARY KEY, created_at TEXT, is_demo INTEGER DEFAULT 0)"
        )
        conn.execute(
            "CREATE TABLE gd_practice_sessions (id TEXT PRIMARY KEY, created_at TEXT)"
        )
        today = date(2026, 12, 1)
        yesterday = (today - timedelta(days=1)).isoformat()
        two_days_ago = (today - timedelta(days=2)).isoformat()

        conn.execute(
            "INSERT INTO analyses (id, created_at, is_demo) VALUES (?, ?, 0)",
            ("ana-1", f"{two_days_ago}T10:00:00+00:00"),
        )
        conn.execute(
            "INSERT INTO gd_practice_sessions (id, created_at) VALUES (?, ?)",
            ("gd-1", f"{yesterday}T14:30:00+00:00"),
        )
        conn.commit()
        conn.close()
        yield str(db_path), today


@pytest.fixture
def standalone_streak_app(db_with_existing_activity):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-streak-secret"
    test_app.register_blueprint(streak_tracker_bp)
    return test_app


def test_compute_current_and_longest_streaks():
    ref = date(2026, 12, 10)
    days = [
        date(2026, 11, 1),
        date(2026, 11, 2),
        date(2026, 11, 3),
        date(2026, 11, 4),  # 4-day historical longest streak
        date(2026, 12, 8),
        date(2026, 12, 9),
        date(2026, 12, 10),  # 3-day active current streak
    ]
    current, longest = compute_streaks(days, reference_date=ref)
    assert current == 3
    assert longest == 4


def test_aggregates_readonly_existing_tables_and_daily_checkins(db_with_existing_activity):
    db_path, ref_today = db_with_existing_activity
    user_id = "user-streak-1"

    # Log today's check-in -> connects with yesterday (gd-1) and 2 days ago (ana-1) = 3-day streak
    record_daily_checkin(
        user_id=user_id,
        category="dsa_coding",
        minutes_spent=60,
        note="Solved 3 Dynamic Programming problems",
        checkin_date=ref_today.isoformat(),
        db_path=db_path,
    )

    save_weekly_goals(
        user_id=user_id,
        goals_payload={"daily_checkins": 2, "analyses": 1, "practice_sessions": 1, "dsa_reviews": 1},
        db_path=db_path,
    )

    digest = build_streak_and_weekly_digest(
        user_id=user_id,
        weeks=12,
        reference_date=ref_today,
        db_path=db_path,
    )

    assert digest["streaks"]["current_streak_days"] == 3
    assert digest["streaks"]["longest_streak_days"] == 3
    assert digest["streaks"]["readonly_events_aggregated"] == 2
    assert len(digest["heatmap_days"]) == 84

    md = render_weekly_digest_markdown(digest)
    assert "# Weekly Campus Placement Readiness Digest" in md
    assert "**Current Streak:** 3 day(s)" in md
    assert "Solved 3 Dynamic Programming problems" in md


def test_invalid_checkin_inputs_rejected(db_with_existing_activity):
    db_path, _ = db_with_existing_activity
    with pytest.raises(StreakTrackerError, match="Unsupported check-in category"):
        record_daily_checkin(user_id="u1", category="invalid_cat", db_path=db_path)

    with pytest.raises(StreakTrackerError, match="between 5 and 720"):
        record_daily_checkin(user_id="u1", category="dsa_coding", minutes_spent=2, db_path=db_path)


def test_streak_tracker_blueprint_routes(standalone_streak_app):
    client = standalone_streak_app.test_client()

    page = client.get("/streak-tracker")
    assert page.status_code == 200
    assert "Placement Readiness Weekly Digest & Streak Tracker" in page.get_data(as_text=True)

    checkin_resp = client.post(
        "/api/streak/checkin",
        json={
            "category": "core_cs",
            "minutes_spent": 40,
            "note": "Revised DBMS indexing and ACID properties",
        },
    )
    assert checkin_resp.status_code == 201
    body = checkin_resp.get_json()
    assert body["success"] is True
    assert body["streaks"]["current_streak_days"] >= 1

    md_resp = client.get("/api/streak/export.md")
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["Content-Type"]
    assert b"# Weekly Campus Placement Readiness Digest" in md_resp.data
