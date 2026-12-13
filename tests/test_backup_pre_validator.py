"""
Tests for validating imported backup data before applying any changes (Issue #1596).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.backup_pre_validator import (
    compute_payload_checksum,
    validate_backup_before_apply,
)


def test_valid_backup_with_checksum_passes_pre_validation():
    collections = {
        "applications": [{"id": "a1", "company": "Google"}],
        "notes": [{"id": "n1", "content": "Prep DP"}],
        "profile": {"name": "Student"},
    }
    doc = {
        "schema_version": "1.1",
        "collections": collections,
        "checksum_sha256": compute_payload_checksum(collections),
    }

    res = validate_backup_before_apply(doc, require_checksum=True)
    assert res["can_apply"] is True
    assert res["errors"] == []
    assert res["record_counts"]["applications"] == 1
    assert res["record_counts"]["profile"] == 1


def test_corrupted_checksum_and_duplicate_ids_block_import():
    collections = {
        "applications": [{"id": "dup_1"}, {"id": "dup_1"}],
        "unknown_table": [],
    }
    doc = {
        "schema_version": "9.9",
        "collections": collections,
        "checksum_sha256": "deadbeef",
    }

    res = validate_backup_before_apply(doc, require_checksum=True)
    assert res["can_apply"] is False
    fields = {e["field"] for e in res["errors"]}
    assert "schema_version" in fields
    assert "checksum_sha256" in fields
    assert "collections.unknown_table" in fields
    assert "collections.applications[1].id" in fields


def test_non_dict_root_rejected():
    res = validate_backup_before_apply(["invalid"])
    assert res["can_apply"] is False
    assert res["errors"][0]["field"] == "root"
