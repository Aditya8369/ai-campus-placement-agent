"""
Tests for Saved Reports Document Text Search Subsystem and API endpoint (Issue #822).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.saved_reports_search import search_saved_documents


def test_phrase_search_and_snippet_anchors():
    """Verify phrase search finds occurrences, generates snippets, and produces anchor links."""
    docs = [
        {
            "id": "report_1",
            "doc_type": "Resume Analysis",
            "title": "Amazon SDE Report",
            "sections": [
                {
                    "section_name": "Skill Gaps",
                    "text": "The candidate has great Java foundations, but lacks production Kubernetes cluster administration experience.",
                },
                {"section_name": "Verdict", "text": "Promising candidate for SDE-1."},
            ],
        },
        {
            "id": "report_2",
            "doc_type": "Interview Feedback",
            "title": "TCS Technical Round",
            "sections": [{"section_name": "Notes", "text": "Need to practice SQL joins and indexing."}],
        },
    ]

    res = search_saved_documents(query="Kubernetes cluster", documents=docs)
    assert res["success"] is True
    assert res["total_matches"] == 1
    m = res["results"][0]
    assert m["document_id"] == "report_1"
    assert m["section_name"] == "Skill Gaps"
    assert "#skill-gaps" in m["anchor_link"]
    assert "Kubernetes cluster" in m["snippet"]


def test_empty_query_fails():
    """Verify empty query returns error."""
    res = search_saved_documents(query="")
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_search_reports():
    """Test API endpoint for searching reports."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/reports/search",
        json={
            "query": "PostgreSQL",
            "documents": [
                {
                    "id": "doc_sql",
                    "title": "DB Analysis",
                    "sections": [{"section_name": "Skills", "text": "Strong experience in PostgreSQL."}],
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["total_matches"] == 1
