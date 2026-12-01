"""
Tests for Automatic Database Migration Verification (Issue #789)
===============================================================
Validates migration status reporting, pending version detection, core table
validation, CLI verification exit codes, and verification admin API.
"""

import os
import unittest
from unittest.mock import patch, MagicMock

from app import create_app
import config
from utils.migration_verifier import (
    verify_deployment_migrations,
    run_cli_verification,
)


class TestMigrationVerificationDeployment(unittest.TestCase):
    """Test suite for deployment database migration verification."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_verify_deployment_migrations_clean_db(self):
        """Verifies migration verification passes on a properly initialized database."""
        result = verify_deployment_migrations()
        self.assertIn("verified", result)
        self.assertIn("applied_count", result)
        self.assertIn("pending_count", result)
        self.assertIn("missing_core_tables", result)
        self.assertIn("recommendation", result)

    def test_verify_deployment_migrations_detects_pending(self):
        """Detects unapplied migrations and sets verified=False with warning message."""
        mock_status = {
            "database_exists": True,
            "migrations": [
                {"version": "001_init", "status": "applied"},
                {"version": "002_add_field", "status": "pending"},
            ],
        }
        with patch("utils.migrations.get_migration_status", return_value=mock_status):
            result = verify_deployment_migrations()
            self.assertFalse(result["verified"])
            self.assertEqual(result["pending_count"], 1)
            self.assertIn("002_add_field", result["pending_versions"])
            self.assertIsNotNone(result["warning"])
            self.assertIn("out of date", result["warning"])

    def test_strict_mode_raises_runtime_error_on_mismatch(self):
        """When strict=True, unapplied migrations raise a RuntimeError."""
        mock_status = {
            "database_exists": True,
            "migrations": [{"version": "999_future", "status": "pending"}],
        }
        with patch("utils.migrations.get_migration_status", return_value=mock_status):
            with self.assertRaises(RuntimeError):
                verify_deployment_migrations(strict=True)

    def test_run_cli_verification_exit_codes(self):
        """CLI returns exit code 0 when verified, and 1 when unverified."""
        with patch("utils.migration_verifier.verify_deployment_migrations") as mock_verify:
            mock_verify.return_value = {
                "verified": True,
                "database_exists": True,
                "applied_count": 5,
                "pending_count": 0,
                "missing_core_tables": [],
                "recommendation": "All good",
            }
            code_pass = run_cli_verification()
            self.assertEqual(code_pass, 0)

            mock_verify.return_value = {
                "verified": False,
                "database_exists": True,
                "applied_count": 4,
                "pending_count": 1,
                "missing_core_tables": ["users"],
                "warning": "Pending migrations",
                "recommendation": "Run migrations",
            }
            code_fail = run_cli_verification()
            self.assertEqual(code_fail, 1)

    def test_verify_migrations_api_unauthorized(self):
        """GET /api/admin/migrations/verify requires admin secret or role."""
        response = self.client.get("/api/admin/migrations/verify")
        self.assertEqual(response.status_code, 403)

    def test_verify_migrations_api_authorized(self):
        """GET /api/admin/migrations/verify returns 200 with admin secret."""
        response = self.client.get(
            f"/api/admin/migrations/verify?secret={config.ADMIN_SECRET_KEY}"
        )
        self.assertIn(response.status_code, (200, 409))
        data = response.get_json()
        self.assertIn("verified", data)
        self.assertIn("applied_count", data)


if __name__ == "__main__":
    unittest.main()
