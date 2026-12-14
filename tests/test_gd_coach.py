import tempfile
from pathlib import Path

import pytest

from app import app
from config import Config
from utils.gd_coach import (
    GD_CATEGORIES,
    GDCoachError,
    evaluate_gd_response,
    get_topics_by_category,
)


@pytest.fixture(autouse=True)
def isolated_gd_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_gd.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.mark.parametrize("category", list(GD_CATEGORIES.keys()))
def test_topics_by_category_returns_non_partisan_topics(category):
    bundle = get_topics_by_category(category=category, pick_random=True)
    assert bundle["category"] == category
    assert len(bundle["topics"]) >= 3
    assert bundle["selected_topic"]["title"]


def test_partisan_political_topics_are_rejected():
    with pytest.raises(GDCoachError, match="Partisan political topics are excluded"):
        evaluate_gd_response(
            topic="Which political party manifesto is better for the upcoming election campaign?",
            category="social_issues",
            points_for="Party A promises subsidies.",
            points_against="Party B promises tax cuts.",
            use_ai=False,
        )


def test_evaluate_gd_response_scores_structure_balance_and_examples():
    result = evaluate_gd_response(
        topic="Should generative AI tools be permitted during university coding assessments?",
        category="technology",
        points_for="For example, modern software engineers use AI copilots daily to ship faster and write unit tests.",
        points_against="Over-reliance can weaken algorithmic debugging skills during live technical interviews.",
        points_neutral="Universities can split assessments into an AI-free fundamentals round and an AI-assisted system-building round.",
        timed_mode=True,
        seconds_used=95,
        use_ai=False,
    )

    assert result["scores"]["structure"] >= 85
    assert result["scores"]["balance"] >= 90
    assert result["scores"]["examples"] >= 80
    assert "For example" in result["feedback"]["examples"] or result["scores"]["examples"] == 85
    assert "95s" in result["feedback"]["pacing"]
    assert result["suggested_opening_line"]
    assert result["suggested_closing_line"]


def test_gd_routes_end_to_end():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    page = client.get("/group-discussion")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "2-Minute Timer" in html
    assert "Points For" in html
    assert "Points Against" in html
    assert "Neutral" in html

    topics_resp = client.get("/api/gd/topics?category=abstract&random=true")
    assert topics_resp.status_code == 200
    assert topics_resp.get_json()["category"] == "abstract"

    eval_resp = client.post(
        "/api/gd/evaluate",
        json={
            "category": "abstract",
            "topic": "Perfection is the Enemy of Progress",
            "points_for": "For instance, launching an MVP quickly lets teams gather real user feedback.",
            "points_against": "In aviation or medical software, shipping unverified code risks critical failures.",
            "points_neutral": "Teams should match rigor to risk: iterate rapidly on UI experiments while enforcing strict verification on core safety paths.",
            "timed_mode": True,
            "seconds_used": 110,
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.get_json()
    assert body["success"] is True
    assert "suggested_opening_line" in body["evaluation"]
    assert "suggested_closing_line" in body["evaluation"]
