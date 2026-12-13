"""
Tests for partial backup-import failure reporting (Issue #1597).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.backup_import_reporter import (
    import_backup_with_partial_report,
    validate_backup_record,
)


def test_partial_backup_import_reports_record_level_failures():
    persisted = []

    def mock_persist(collection, rec):
        if rec.get("id") == "app_conflict":
            raise RuntimeError("Duplicate primary key")
        persisted.append((collection, rec["id"]))

    payload = {
        "applications": [
            {"id": "app_1", "company": "Google", "role": "SWE"},
            {"id": "app_bad", "company": "", "role": "PM"},
            {"id": "app_conflict", "company": "Amazon", "role": "SDE"},
        ],
        "analyses": [
            {"id": "ana_1", "ats_score": 88},
            {"id": "ana_bad", "ats_score": 150},
        ],
    }

    res = import_backup_with_partial_report(payload, persist_fn=mock_persist)
    assert res["success"] is True
    assert res["status"] == "partial_success"
    assert res["imported_count"] == 2
    assert res["failed_count"] == 3
    assert ("applications", "app_1") in persisted
    assert ("analyses", "ana_1") in persisted

    reasons = [f["reason"] for f in res["failures"]]
    assert any("Missing required field" in r for r in reasons)
    assert any("Duplicate primary key" in r for r in reasons)
    assert any("between 0 and 100" in r for r in reasons)


def test_clean_backup_import_completes_without_failures():
    payload = {
        "notes": [{"id": "n1", "content": "Review SQL joins"}],
    }
    res = import_backup_with_partial_report(payload)
    assert res["status"] == "completed"
    assert res["imported_count"] == 1
    assert res["failed_count"] == 0


def test_validate_backup_record_handles_non_dict():
    err = validate_backup_record("applications", "not-a-dict")
    assert err is not None
    assert "Expected object/dict" in err
