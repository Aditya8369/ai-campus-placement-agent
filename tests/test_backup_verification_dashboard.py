"""
Tests for Database Backup Verification Dashboard (Issue #792)
=============================================================
Validates backup directory inspection, integrity checking, table/row counting,
staleness thresholds, admin view authorization, and single backup verification.
"""

import os
import time
import sqlite3
import unittest
from unittest.mock import patch, MagicMock

from app import create_app
from utils.backup_verification_dashboard import (
    get_backup_verification_summary,
    verify_specific_backup,
    STALENESS_THRESHOLD_HOURS,
)


class TestBackupVerificationDashboard(unittest.TestCase):
    """Test suite for database backup verification dashboard."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_summary_empty_backups(self):
        """When no backups exist, reports status=CRITICAL."""
        with patch("utils.backup_verification_dashboard.list_available_backups", return_value=[]):
            summary = get_backup_verification_summary()
            self.assertEqual(summary["status"], "CRITICAL")
            self.assertEqual(summary["total_backups_count"], 0)
            self.assertIn("No database backups found", summary["message"])

    def test_summary_valid_recent_backup(self):
        """When a valid fresh backup exists, reports status=HEALTHY."""
        mock_backups = [
            {
                "filename": "backup_2026.db",
                "filepath": "/tmp/backup_2026.db",
                "size_bytes": 10240,
                "size_kb": 10.0,
                "modified_at": time.time() - 3600,  # 1 hour ago
                "modified_time_str": "2026-11-30 12:00:00",
            }
        ]
        mock_val = {
            "valid": True,
            "tables": ["users", "analyses", "interviews"],
            "table_counts": {"users": 5, "analyses": 10, "interviews": 3},
            "errors": [],
        }

        with patch("utils.backup_verification_dashboard.list_available_backups", return_value=mock_backups), \
             patch("utils.backup_verification_dashboard.validate_backup_file", return_value=mock_val):
            summary = get_backup_verification_summary()
            self.assertEqual(summary["status"], "HEALTHY")
            self.assertEqual(summary["total_backups_count"], 1)
            self.assertEqual(summary["valid_backups_count"], 1)
            self.assertEqual(summary["corrupt_backups_count"], 0)
            self.assertTrue(summary["has_recent_valid_backup"])
            self.assertEqual(summary["backups"][0]["total_rows"], 18)

    def test_summary_stale_backup_warning(self):
        """When backup is older than 24 hours, reports status=WARNING."""
        mock_backups = [
            {
                "filename": "old_backup.db",
                "filepath": "/tmp/old_backup.db",
                "size_bytes": 10240,
                "size_kb": 10.0,
                "modified_at": time.time() - (30 * 3600),  # 30 hours ago
                "modified_time_str": "2026-11-28 12:00:00",
            }
        ]
        mock_val = {
            "valid": True,
            "tables": ["users", "analyses", "interviews"],
            "table_counts": {"users": 1},
            "errors": [],
        }

        with patch("utils.backup_verification_dashboard.list_available_backups", return_value=mock_backups), \
             patch("utils.backup_verification_dashboard.validate_backup_file", return_value=mock_val):
            summary = get_backup_verification_summary()
            self.assertEqual(summary["status"], "WARNING")
            self.assertFalse(summary["has_recent_valid_backup"])
            self.assertTrue(summary["backups"][0]["is_stale"])

    def test_summary_corrupted_backup_detection(self):
        """When a backup fails validation, it is counted as corrupted."""
        mock_backups = [
            {
                "filename": "corrupt.db",
                "filepath": "/tmp/corrupt.db",
                "size_bytes": 50,
                "size_kb": 0.05,
                "modified_at": time.time() - 3600,
                "modified_time_str": "2026-11-30 12:00:00",
            }
        ]
        mock_val = {
            "valid": False,
            "tables": [],
            "table_counts": {},
            "errors": ["PRAGMA integrity_check failed"],
        }

        with patch("utils.backup_verification_dashboard.list_available_backups", return_value=mock_backups), \
             patch("utils.backup_verification_dashboard.validate_backup_file", return_value=mock_val):
            summary = get_backup_verification_summary()
            self.assertEqual(summary["status"], "WARNING")
            self.assertEqual(summary["corrupt_backups_count"], 1)
            self.assertFalse(summary["backups"][0]["valid"])

    def test_verify_specific_backup_nonexistent(self):
        """verify_specific_backup handles nonexistent files cleanly."""
        res = verify_specific_backup("definitely_not_a_real_backup.db")
        self.assertFalse(res["success"])
        self.assertEqual(res["error"], "Backup file not found")

    def test_admin_view_requires_authentication(self):
        """Unauthenticated requests to admin backup verification redirect to login."""
        response = self.client.get("/admin/backups/verification")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)


    def test_admin_api_authorized(self):
        """Authenticated admin can query backup verification summary in JSON."""
        with self.client.session_transaction() as sess:
            sess["user_id"] = "admin_user"
            sess["user_role"] = "admin"
            sess["is_admin"] = True

        response = self.client.get("/api/admin/backups/verification")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("status", data)
        self.assertIn("total_backups_count", data)


if __name__ == "__main__":
    unittest.main()
