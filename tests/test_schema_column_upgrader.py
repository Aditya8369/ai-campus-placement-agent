"""
Tests for handling database upgrades when optional columns are missing (Issue #1593).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.schema_column_upgrader import (
    OPTIONAL_COLUMN_SPECS,
    ensure_optional_columns,
    get_existing_columns,
    upgrade_all_optional_columns,
)


def test_adds_missing_optional_columns_idempotently():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE analyses (id TEXT PRIMARY KEY, ats_score INTEGER)")
    conn.execute("INSERT INTO analyses (id, ats_score) VALUES ('a1', 85)")
    conn.commit()

    first = ensure_optional_columns(conn, "analyses", OPTIONAL_COLUMN_SPECS["analyses"])
    assert first["success"] is True
    assert set(first["added_columns"]) == {"target_company", "confidence_level", "is_archived"}
    assert first["skipped_columns"] == []

    # Second run must be a no-op without raising duplicate column errors
    second = ensure_optional_columns(conn, "analyses", OPTIONAL_COLUMN_SPECS["analyses"])
    assert second["success"] is True
    assert second["added_columns"] == []
    assert set(second["skipped_columns"]) == {"target_company", "confidence_level", "is_archived"}

    # Existing row data must remain intact with safe defaults
    row = conn.execute(
        "SELECT id, ats_score, target_company, confidence_level, is_archived FROM analyses WHERE id='a1'"
    ).fetchone()
    assert row == ("a1", 85, "", "medium", 0)
    conn.close()


def test_upgrade_all_skips_absent_tables_and_upgrades_present_ones():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE job_applications (id TEXT PRIMARY KEY, company TEXT)")
    conn.commit()

    res = upgrade_all_optional_columns(conn)
    assert res["success"] is True
    assert "job_applications" in res["tables"]
    assert "analyses" not in res["tables"]
    assert "recruiter_email" in get_existing_columns(conn, "job_applications")
    conn.close()


def test_missing_table_returns_clear_error():
    conn = sqlite3.connect(":memory:")
    res = ensure_optional_columns(conn, "nonexistent", [("col", "TEXT")])
    assert res["success"] is False
    assert "does not exist" in res["error"]
    conn.close()
