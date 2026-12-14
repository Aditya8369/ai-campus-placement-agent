import json
import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.star_bank import star_bank_bp
from config import Config
from utils.star_story_store import (
    StarStoryStoreError,
    analyze_star_weaknesses_and_metrics,
    create_star_story,
    export_star_stories_backup,
    import_star_stories_backup,
    list_star_stories,
)


@pytest.fixture
def isolated_star_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_star_bank.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_star_app(isolated_star_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-star-secret"
    test_app.register_blueprint(star_bank_bp)
    return test_app


def test_weakness_and_metric_detector_flags_missing_quantified_outcomes():
    weak_diag = analyze_star_weaknesses_and_metrics(
        situation="Our team had slow database queries.",
        task="Make the API faster.",
        action="Worked on adding indexes and refactoring queries.",
        result="The application became much faster and users were happy.",
    )
    assert weak_diag["has_quantified_outcome"] is False
    assert weak_diag["weakness_count"] >= 1
    assert any("Missing quantified outcome" in w for w in weak_diag["warnings"])

    strong_diag = analyze_star_weaknesses_and_metrics(
        situation="During peak placement registration, our Flask API suffered p95 timeouts.",
        task="I was tasked with eliminating database bottlenecks before the campus drive.",
        action="I profiled slow SQL joins, added composite indexes, and introduced Redis caching for recruiter metadata.",
        result="I reduced p95 API response time by 62% (from 950ms to 360ms) across 5,000 concurrent students.",
    )
    assert strong_diag["has_quantified_outcome"] is True
    assert strong_diag["weakness_count"] == 0
    assert strong_diag["readiness_score"] == 100


def test_create_filter_and_backup_restore_star_stories(isolated_star_db):
    user_a = "user-star-a"
    user_b = "user-star-b"

    create_star_story(
        user_id=user_a,
        payload={
            "title": "Resolved Merge Conflict & Architecture Disagreement",
            "competencies": ["conflict_resolution", "ownership"],
            "situation": "Two teammates disagreed on REST vs WebSocket telemetry during a 36-hour hackathon.",
            "task": "Align the team quickly without stalling backend integration.",
            "action": "I benchmarked both prototypes on 1,000 simulated clients and facilitated a 15-minute trade-off review.",
            "result": "We shipped on time and cut payload overhead by 40%, finishing in the top 5 teams.",
        },
        db_path=isolated_star_db,
    )

    create_star_story(
        user_id=user_a,
        payload={
            "title": "Recovered From Production Deployment Regression",
            "competencies": ["failure_recovery"],
            "situation": "A schema migration broke staging authentication an hour before demo.",
            "task": "Restore service availability and prevent recurrence.",
            "action": "I rolled back the migration and added automated pre-deploy schema checks.",
            "result": "Restored uptime quickly and avoided demo downtime.",
        },
        db_path=isolated_star_db,
    )

    # Filter by competency
    conflict_stories = list_star_stories(
        user_id=user_a,
        competency_filter="conflict_resolution",
        db_path=isolated_star_db,
    )
    assert len(conflict_stories) == 1
    assert conflict_stories[0]["diagnostics"]["has_quantified_outcome"] is True

    # Filter only stories missing quantified outcomes
    missing_metrics = list_star_stories(
        user_id=user_a,
        only_missing_metrics=True,
        db_path=isolated_star_db,
    )
    assert len(missing_metrics) == 1
    assert missing_metrics[0]["title"] == "Recovered From Production Deployment Regression"

    # Backup and restore round-trip
    backup = export_star_stories_backup(user_id=user_a, db_path=isolated_star_db)
    assert backup["count"] == 2

    restore_summary = import_star_stories_backup(
        user_id=user_b,
        raw_payload=json.dumps(backup),
        db_path=isolated_star_db,
    )
    assert restore_summary["imported_count"] == 2
    assert len(list_star_stories(user_id=user_b, db_path=isolated_star_db)) == 2


def test_validation_rejects_missing_star_fields_or_tags(isolated_star_db):
    with pytest.raises(StarStoryStoreError, match="All four S-T-A-R fields"):
        create_star_story(
            user_id="user-val",
            payload={
                "title": "Incomplete Story",
                "competencies": ["ownership"],
                "situation": "Context",
                "task": "Goal",
                "action": "",
                "result": "Outcome",
            },
            db_path=isolated_star_db,
        )

    with pytest.raises(StarStoryStoreError, match="valid competency tag"):
        create_star_story(
            user_id="user-val",
            payload={
                "title": "No Tags",
                "competencies": [],
                "situation": "Context",
                "task": "Goal",
                "action": "I built it",
                "result": "Saved 10 hours",
            },
            db_path=isolated_star_db,
        )


def test_star_bank_blueprint_routes(standalone_star_app):
    client = standalone_star_app.test_client()

    page = client.get("/star-bank")
    assert page.status_code == 200
    assert "STAR Behavioral Story Bank" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/star-stories",
        json={
            "title": "Built Automated Test Harness",
            "competencies": ["ownership", "technical_depth"],
            "situation": "Open-source repository lacked regression tests for PRs.",
            "task": "Build an automated CI test suite covering edge cases.",
            "action": "I wrote 25 pytest integration tests and configured GitHub Actions.",
            "result": "Reduced PR review regressions by 45% across 30+ community contributions.",
        },
    )
    assert create_resp.status_code == 201
    story = create_resp.get_json()["story"]
    assert story["diagnostics"]["has_quantified_outcome"] is True

    export_resp = client.get("/api/star-stories/export")
    assert export_resp.status_code == 200
    assert export_resp.get_json()["count"] == 1
