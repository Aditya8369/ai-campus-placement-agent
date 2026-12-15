import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.star_builder import star_builder_bp
from config import Config
from utils.star_story_store import (
    StarStoryError,
    create_star_story,
    delete_star_story,
    evaluate_star_word_balance,
    list_star_stories,
    render_star_crib_sheet_markdown,
    update_star_story,
)


@pytest.fixture
def isolated_star_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_star_stories.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_star_app(isolated_star_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-star-secret"
    test_app.register_blueprint(star_builder_bp)
    return test_app


def test_star_word_count_balance_evaluator_flags_skewed_vs_balanced_stories():
    # Balanced story (~160 words: ~20% S, ~12% T, ~44% A, ~24% R)
    balanced = evaluate_star_word_balance(
        situation="During our final-year campus placement portal launch, peak concurrent student logins caused SQLite database lock errors during drive registration windows.",
        task="I was responsible for eliminating lock contention and keeping p95 registration API latency under 100 milliseconds without migrating databases.",
        action="I profiled slow queries, enabled WAL journaling mode, introduced connection timeouts, refactored batch reads into single indexed queries, and wrote a 20-thread concurrency stress test in Pytest to validate zero lock failures under load.",
        result="As a result, database lock errors dropped to 0%, p95 latency improved from 480ms to 42ms, and 1,500+ students registered smoothly across the placement season.",
    )
    assert balanced["balance_score"] >= 80
    assert balanced["is_well_balanced"] is True

    # Skewed story (long Situation, tiny Action/Result)
    skewed = evaluate_star_word_balance(
        situation=" ".join(["context"] * 90),
        task=" ".join(["goal"] * 25),
        action="Fixed the bug.",
        result="It worked.",
    )
    assert skewed["balance_score"] < 60
    assert skewed["is_well_balanced"] is False
    assert any("Action section" in note for note in skewed["coaching_notes"])


def test_sqlite_star_story_crud_competency_filter_and_markdown_crib_sheet(isolated_star_db):
    user_id = "user-star-1"
    s1 = create_star_story(
        user_id=user_id,
        payload={
            "title": "Eliminated Race Condition in Webhook Worker",
            "project_context": "Backend Internship",
            "competencies": ["ownership_bias", "debugging_crisis"],
            "situation": "Duplicate payment webhooks were occasionally crediting user wallets twice during network retries.",
            "task": "Make webhook processing strictly idempotent within 48 hours.",
            "action": "I added a unique event_id constraint in PostgreSQL, wrapped balance updates inside an atomic transaction with row-level locking, and added replay unit tests.",
            "result": "Reduced duplicate credit incidents to zero across 100,000+ daily webhook events.",
        },
        db_path=isolated_star_db,
    )

    assert "ownership_bias" in s1["competencies"]
    assert "debugging_crisis" in s1["competencies"]

    crisis_stories = list_star_stories(
        user_id=user_id, competency_filter="debugging_crisis", db_path=isolated_star_db
    )
    assert len(crisis_stories) == 1

    updated = update_star_story(
        user_id=user_id,
        story_id=s1["id"],
        updates={"title": "Idempotent Webhook Processing Engine"},
        db_path=isolated_star_db,
    )
    assert updated["title"] == "Idempotent Webhook Processing Engine"

    md = render_star_crib_sheet_markdown([updated])
    assert "# Behavioral Interview STAR Story Crib Sheet" in md
    assert "## 1. Idempotent Webhook Processing Engine" in md
    assert "### A — Action" in md

    assert delete_star_story(user_id=user_id, story_id=s1["id"], db_path=isolated_star_db) is True
    assert list_star_stories(user_id=user_id, db_path=isolated_star_db) == []


def test_validation_guards_require_title_and_all_four_star_sections(isolated_star_db):
    with pytest.raises(StarStoryError, match="Story title is required"):
        create_star_story(user_id="u", payload={"title": ""}, db_path=isolated_star_db)

    with pytest.raises(StarStoryError, match="All four STAR sections"):
        create_star_story(
            user_id="u",
            payload={"title": "Valid Title", "situation": "S", "task": "T", "action": "", "result": "R"},
            db_path=isolated_star_db,
        )


def test_star_builder_blueprint_routes(standalone_star_app):
    client = standalone_star_app.test_client()

    page = client.get("/star-builder")
    assert page.status_code == 200
    assert "Behavioral STAR Story Builder & Competency Mapper" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/star-stories",
        json={
            "title": "Mentored 15 Open-Source Contributors",
            "project_context": "Winter Of Code Social 2026",
            "competencies": ["mentorship_impact", "ownership_bias"],
            "situation": "New student contributors struggled with repository setup and PR guidelines.",
            "task": "Improve onboarding velocity and PR merge quality.",
            "action": "I authored CONTRIBUTING.md templates, labeled good-first-issues, and reviewed 25+ pull requests with actionable feedback.",
            "result": "15 contributors merged their first production PRs ahead of milestone deadlines.",
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.get_json()["story"]["balance"]["total_words"] > 40

    export_resp = client.get("/api/star-stories/export.md")
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
    assert b"# Behavioral Interview STAR Story Crib Sheet" in export_resp.data
