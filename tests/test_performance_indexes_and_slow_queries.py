"""
Unit & Integration Tests for Performance Indexes & Slow Query Logging (#926).
==============================================================================
Tests cover:
1. Migration 020 creates performance indexes for frequent list queries.
2. Query plan inspection (EXPLAIN QUERY PLAN) confirms index usage on:
   - analyses list queries (student_id + created_at DESC)
   - analyses filtered by company (student_id + company_name + created_at DESC)
   - tracker job applications (student_id + status + application_date DESC)
   - notifications list queries (student_id + is_read + created_at DESC)
   - notification delivery logs (student_id + dispatched_at DESC)
3. Large-row seeding demonstrates index usage without full table scans.
4. Slow query logging is disabled by default.
5. Slow query logging records query shape and duration when enabled.
6. Privacy protection: Parameter values are strictly excluded and never logged.
"""

from datetime import datetime, timezone
import logging
from unittest.mock import patch
import uuid

import pytest

import config
from db.connection import get_db_connection
from db.migrations import run_migrations
from utils.slow_query_logger import (
    clear_recent_slow_queries,
    get_recent_slow_queries,
    is_slow_query_logging_enabled,
    normalize_query_shape,
    record_slow_query,
)


@pytest.fixture(autouse=True)
def setup_test_database():
    """Ensure migration 020 is applied and clear any slow query buffer."""
    run_migrations()
    clear_recent_slow_queries()
    yield
    clear_recent_slow_queries()


class TestDatabaseIndexQueryPlans:
    """Verifies that indexes exist and are actively selected by query plans."""

    def test_analyses_list_query_uses_index(self):
        """Query for student analysis history uses composite index."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM analyses "
                "WHERE student_id = ? "
                "ORDER BY created_at DESC"
            )
            cursor.execute(query, ("student_test_101",))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)
            # Must use index on student_id and created_at
            assert "USING INDEX" in plan_text
            assert (
                "idx_perf_analyses_student_created" in plan_text
                or "idx_analyses_student_created" in plan_text
            )
            assert "SCAN TABLE analyses" not in plan_text
        finally:
            conn.close()

    def test_analyses_by_company_query_uses_index(self):
        """Query for student analyses filtered by company uses index."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM analyses "
                "WHERE student_id = ? AND company_name = ? "
                "ORDER BY created_at DESC"
            )
            cursor.execute(query, ("student_test_101", "Google"))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)
            assert "USING INDEX" in plan_text
            assert (
                "idx_perf_analyses_student_company_created" in plan_text
                or "idx_analyses_student_company" in plan_text
            )
        finally:
            conn.close()

    def test_job_applications_status_filter_uses_index(self):
        """Tracker query filtered by student and status uses index."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM job_applications "
                "WHERE student_id = ? AND status = ? "
                "ORDER BY application_date DESC, created_at DESC"
            )
            cursor.execute(query, ("student_test_101", "Applied"))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)
            assert "USING INDEX" in plan_text
            assert "idx_perf_job_apps_student_status_appdate" in plan_text
            assert "SCAN TABLE job_applications" not in plan_text
        finally:
            conn.close()

    def test_notifications_unread_query_uses_index(self):
        """Notification list query filtered by student and is_read uses index."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM in_app_notifications "
                "WHERE student_id = ? AND is_read = ? "
                "ORDER BY created_at DESC"
            )
            cursor.execute(query, ("student_test_101", 0))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)
            assert "USING INDEX" in plan_text
            assert "idx_perf_ian_student_read_created" in plan_text
            assert "SCAN TABLE in_app_notifications" not in plan_text
        finally:
            conn.close()

    def test_delivery_logs_query_uses_index(self):
        """Notification delivery logs query ordered by date uses index."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM notification_delivery_logs "
                "WHERE student_id = ? "
                "ORDER BY dispatched_at DESC"
            )
            cursor.execute(query, ("student_test_101",))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)
            assert "USING INDEX" in plan_text
            assert "idx_perf_ndl_student_dispatched" in plan_text
            assert "SCAN TABLE notification_delivery_logs" not in plan_text
        finally:
            conn.close()

    def test_seeded_large_dataset_index_selection(self):
        """Confirms SQLite optimizer chooses index over scan on populated table."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            # Seed 300 rows across several student IDs
            rows_data = []
            now_str = datetime.now(timezone.utc).isoformat()
            for i in range(300):
                rows_data.append((
                    f"seed_app_{uuid.uuid4().hex[:10]}",
                    f"student_{(i % 10):03d}",
                    f"Company {(i % 5)}",
                    "Software Engineer",
                    "Applied" if i % 2 == 0 else "Interviewing",
                    "2026-11-20",
                    now_str,
                ))

            cursor.executemany(
                """
                INSERT OR IGNORE INTO job_applications (
                    id, student_id, company_name, role_title, status,
                    application_date, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows_data,
            )
            conn.commit()

            # Analyze table to update SQLite statistics
            cursor.execute("ANALYZE job_applications")
            conn.commit()

            # Execute query plan for specific student and status
            query = (
                "EXPLAIN QUERY PLAN "
                "SELECT * FROM job_applications "
                "WHERE student_id = ? AND status = ? "
                "ORDER BY application_date DESC, created_at DESC"
            )
            cursor.execute(query, ("student_001", "Applied"))
            plan_rows = cursor.fetchall()
            plan_text = " ".join(str(row[3]) for row in plan_rows)

            assert "USING INDEX" in plan_text
            assert "SCAN TABLE job_applications" not in plan_text
        finally:
            conn.close()


class TestSlowQueryLogging:
    """Verifies slow query detection, thresholding, and privacy protection."""

    def test_slow_query_logging_off_by_default(self):
        """Slow query logging must be disabled by default."""
        # Ensure default config is not overridden
        assert is_slow_query_logging_enabled() is False

        # Attempt to record slow query when disabled
        result = record_slow_query(
            sql="SELECT * FROM analyses WHERE student_id = ?",
            duration_ms=500.0,
        )
        assert result is None
        assert len(get_recent_slow_queries()) == 0

    def test_slow_query_logged_when_enabled_and_threshold_exceeded(self, caplog):
        """When enabled, queries >= threshold are recorded with query shape."""
        with patch.object(config, "SLOW_QUERY_LOGGING_ENABLED", True):
            with patch.object(config, "SLOW_QUERY_THRESHOLD_MS", 50.0):
                with caplog.at_level(logging.WARNING):
                    sql = (
                        "SELECT id, company_name FROM analyses "
                        "WHERE student_id = ? ORDER BY created_at DESC"
                    )
                    entry = record_slow_query(sql=sql, duration_ms=125.4)

                    assert entry is not None
                    assert entry["duration_ms"] == 125.4
                    assert entry["threshold_ms"] == 50.0
                    assert entry["query_shape"] == normalize_query_shape(sql)

                    # Check in-memory circular buffer
                    recent = get_recent_slow_queries()
                    assert len(recent) == 1
                    assert recent[0]["query_shape"] == normalize_query_shape(sql)

                    # Check logger output
                    assert "[SLOW QUERY]" in caplog.text
                    assert "125.40ms" in caplog.text

    def test_query_below_threshold_is_not_logged(self, caplog):
        """Fast queries below threshold are not recorded."""
        with patch.object(config, "SLOW_QUERY_LOGGING_ENABLED", True):
            with patch.object(config, "SLOW_QUERY_THRESHOLD_MS", 100.0):
                with caplog.at_level(logging.WARNING):
                    entry = record_slow_query(
                        sql="SELECT 1",
                        duration_ms=12.5,
                    )
                    assert entry is None
                    assert len(get_recent_slow_queries()) == 0
                    assert "[SLOW QUERY]" not in caplog.text

    def test_parameter_values_are_never_logged(self, caplog):
        """
        Acceptance Criterion: Parameter values are strictly omitted from logs
        to prevent sensitive student PII or credential leakage.
        """
        sensitive_password = "SuperSecretPlainTextPassword123!"
        sensitive_email = "candidate_pii_confidential@university.edu"
        sensitive_resume_snippet = "John Doe, SSN 000-12-3456, Salary: $150K"

        with patch.object(config, "SLOW_QUERY_LOGGING_ENABLED", True):
            with patch.object(config, "SLOW_QUERY_THRESHOLD_MS", 0.0):
                with caplog.at_level(logging.WARNING):
                    conn = get_db_connection()
                    try:
                        cursor = conn.cursor()
                        # Execute query with sensitive parameters through monitored cursor
                        cursor.execute(
                            "SELECT * FROM users WHERE email = ? AND password_hash = ?",
                            (sensitive_email, sensitive_password),
                        )
                    finally:
                        conn.close()

                    # 1. Verify log text NEVER contains the sensitive parameters
                    assert sensitive_password not in caplog.text
                    assert sensitive_email not in caplog.text
                    assert sensitive_resume_snippet not in caplog.text

                    # 2. Verify recent buffer NEVER contains sensitive parameters
                    recent = get_recent_slow_queries()
                    assert len(recent) >= 1
                    for r in recent:
                        assert sensitive_password not in r["query_shape"]
                        assert sensitive_email not in r["query_shape"]
                        assert sensitive_password not in str(r)
                        assert sensitive_email not in str(r)

    def test_query_shape_normalization(self):
        """Whitespace and newlines are collapsed cleanly into single-line shape."""
        multiline_sql = """
            SELECT a.id, a.company_name
            FROM   analyses a
            WHERE  a.student_id = ?
              AND  a.version_number > ?
            ORDER  BY a.created_at DESC
        """
        shape = normalize_query_shape(multiline_sql)
        assert "\n" not in shape
        assert "  " not in shape
        expected = (
            "SELECT a.id, a.company_name FROM analyses a "
            "WHERE a.student_id = ? AND a.version_number > ? "
            "ORDER BY a.created_at DESC"
        )
        assert shape == expected
