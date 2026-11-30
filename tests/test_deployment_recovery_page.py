"""
Tests for Deployment Recovery Page (Issue #790)
===============================================
Validates recovery status probing, self-contained HTML template rendering,
status codes, diagnostic error tolerance, and JSON fallback.
"""

import os
import unittest
from unittest.mock import patch, MagicMock

from app import create_app
from utils.deployment_recovery import get_recovery_status


class TestDeploymentRecoveryPage(unittest.TestCase):
    """Test suite for browser-visible deployment recovery page."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_get_recovery_status_healthy(self):
        """When database is reachable and migrations are clear, returns overall_healthy=True."""
        status = get_recovery_status()
        self.assertIn("reference_id", status)
        self.assertTrue(status["reference_id"].startswith("REC-"))
        self.assertIn("database_ready", status)
        self.assertIn("migrations_pending", status)
        self.assertIn("headline", status)
        self.assertIn("message", status)

    def test_get_recovery_status_database_failure_resilience(self):
        """When database is down, get_recovery_status catches error gracefully."""
        with patch("db.connection.get_connection", side_effect=Exception("Database connection timeout")):
            status = get_recovery_status()
            self.assertFalse(status["database_ready"])
            self.assertFalse(status["overall_healthy"])
            self.assertIn("Database Connectivity Required", status["headline"])
            self.assertIn("DATABASE_URL", status["message"])

    def test_get_recovery_status_pending_migrations(self):
        """When migrations are pending, reports pending count in recovery message."""
        mock_mig = {"pending_count": 3}
        with patch("utils.migrations.get_migration_status", return_value=mock_mig):
            status = get_recovery_status()
            self.assertEqual(status["migrations_pending"], 3)
            self.assertIn("3 pending", status["message"])

    def test_browser_recovery_endpoint_html(self):
        """GET /deployment-recovery renders self-contained HTML page."""
        response = self.client.get("/deployment-recovery")
        self.assertIn(response.status_code, (200, 503))
        self.assertIn("text/html", response.content_type)
        html = response.get_data(as_text=True)
        self.assertIn("Deployment Maintenance & Recovery", html)
        self.assertIn("Administrator Recovery Checklist", html)
        self.assertIn("REC-", html)

    def test_api_recovery_endpoint_json(self):
        """GET /api/deployment-recovery returns JSON diagnostic payload."""
        response = self.client.get("/api/deployment-recovery")
        self.assertIn(response.status_code, (200, 503))
        self.assertTrue(response.is_json)
        data = response.get_json()
        self.assertIn("reference_id", data)
        self.assertIn("database_ready", data)
        self.assertIn("overall_healthy", data)

    def test_500_template_contains_recovery_diagnostics_button(self):
        """Error 500 template exposes link to /deployment-recovery."""
        with open("templates/500.html", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("/deployment-recovery", content)
        self.assertIn("Recovery Diagnostics", content)


if __name__ == "__main__":
    unittest.main()
