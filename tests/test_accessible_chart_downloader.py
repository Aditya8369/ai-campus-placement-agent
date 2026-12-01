"""
Tests for Accessible Inline Chart Data Download Subsystem and API endpoint (Issue #829).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.accessible_chart_downloader import convert_chart_to_accessible_formats


def test_convert_chart_csv_and_text_table():
    """Verify CSV string generation and plain-text table formatting."""
    res = convert_chart_to_accessible_formats(
        chart_id="ats_distribution",
        chart_title="Batch ATS Score Distribution",
        headers=["Score Range", "Student Count"],
        rows=[["90-100", 15], ["80-89", 42], ["70-79", 28]],
        description="Distribution across campus 2026 batch",
    )
    assert res["success"] is True
    assert "Score Range,Student Count" in res["csv_content"]
    assert "90-100 | 15" in res["accessible_text_table"]
    assert res["download_filename"] == "ats_distribution_data.csv"
    assert res["total_rows"] == 3


def test_missing_chart_id_fails():
    """Verify missing chart_id fails."""
    res = convert_chart_to_accessible_formats(chart_id="", chart_title="T", headers=[], rows=[])
    assert res["success"] is False


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_accessible_chart():
    """Test API endpoint for accessible chart conversion."""
    client = _make_app().test_client()

    resp = client.post(
        "/api/charts/accessible-data",
        json={
            "chart_id": "prep_progress",
            "chart_title": "Weekly Prep Progress",
            "headers": ["Week", "Modules Completed"],
            "rows": [["Week 1", 5], ["Week 2", 8]],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "csv_content" in data
