"""
Tests for Data Ownership and Export Freshness Indicator Subsystem and API endpoint (Issue #828).
"""
import json
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.data_export_freshness import evaluate_export_freshness


def test_export_freshness_stale_detection():
    """Verify stale warning when records were modified after last export."""
    res = evaluate_export_freshness(
        student_id="student_exp_1",
        last_export_timestamp="2026-11-20T10:00:00Z",
        last_modified_timestamp="2026-11-25T15:30:00Z",
        current_record_counts={"applications": 10, "resumes": 2},
    )
    assert res["success"] is True
    meta = res["export_metadata"]
    assert meta["is_stale"] is True
    assert meta["freshness_status"] == "Outdated / Stale"
    assert meta["total_records"] == 12
    assert "ZIP Archive" in meta["available_formats"]


def test_export_freshness_up_to_date():
    """Verify fresh status when last export is newer than last modification."""
    res = evaluate_export_freshness(
        student_id="student_exp_2",
        last_export_timestamp="2026-11-30T10:00:00Z",
        last_modified_timestamp="2026-11-28T09:00:00Z",
    )
    assert res["success"] is True
    meta = res["export_metadata"]
    assert meta["is_stale"] is False
    assert meta["freshness_status"] == "Fresh & Up-to-date"


def _make_app():
    from app import app as flask_app
    flask_app.config["TESTING"] = True
    flask_app.config["WTF_CSRF_ENABLED"] = False
    return flask_app


def test_api_export_freshness():
    """Test API endpoint for export freshness."""
    client = _make_app().test_client()

    resp = client.get("/api/data-export/freshness")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert "export_metadata" in data
    assert data["export_metadata"]["freshness_status"] == "Never Exported"
