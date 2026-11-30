"""
Tests for Mock GD Topic Generator utility and API endpoints (Issue #805).
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.gd_topic_generator import (
    get_random_gd_topic,
    list_gd_topics,
    get_gd_topic_by_id,
    CATEGORIES,
)


# ── Unit tests ───────────────────────────────────────────────────────────────

def test_random_topic_returned():
    """get_random_gd_topic should return a topic with required fields."""
    result = get_random_gd_topic()
    assert result["success"] is True
    topic = result["topic"]
    assert "title" in topic
    assert "category" in topic
    assert "difficulty" in topic
    assert "key_talking_points" in topic
    assert len(topic["key_talking_points"]) >= 1


def test_random_topic_category_filter():
    """Filter by category should return only topics from that category."""
    result = get_random_gd_topic(category="Technology")
    assert result["success"] is True
    assert result["topic"]["category"] == "Technology"


def test_random_topic_invalid_filter_returns_error():
    """An invalid category+difficulty combination should return success=False."""
    result = get_random_gd_topic(category="NonExistentCategory", difficulty="Easy")
    assert result["success"] is False
    assert "available_categories" in result


def test_list_all_topics():
    """list_gd_topics with no filter should return all topics."""
    result = list_gd_topics()
    assert result["success"] is True
    assert result["total"] >= 4
    for t in result["topics"]:
        assert "id" in t
        assert "title" in t
        assert "category" in t


def test_list_topics_category_filter():
    """Filtering list by 'Social Issues' should return only Social Issues topics."""
    result = list_gd_topics(category="Social Issues")
    assert result["success"] is True
    assert all(t["category"] == "Social Issues" for t in result["topics"])


def test_get_topic_by_id():
    """get_gd_topic_by_id should return the correct topic."""
    result = get_gd_topic_by_id("gd_tech_01")
    assert result["success"] is True
    assert result["topic"]["id"] == "gd_tech_01"


def test_get_topic_invalid_id():
    """get_gd_topic_by_id with unknown id should return success=False."""
    result = get_gd_topic_by_id("gd_nonexistent_999")
    assert result["success"] is False


def test_categories_non_empty():
    """CATEGORIES constant should include at least 3 categories."""
    assert len(CATEGORIES) >= 3


# ── API endpoint tests ───────────────────────────────────────────────────────

def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_list_topics():
    """GET /api/gd/topics should return 200 with topics list."""
    client = _make_app().test_client()
    resp = client.get("/api/gd/topics")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert data["total"] >= 4


def test_api_random_topic():
    """GET /api/gd/topics/random should return a valid random topic."""
    client = _make_app().test_client()
    resp = client.get("/api/gd/topics/random")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["success"] is True
    assert "topic" in data
