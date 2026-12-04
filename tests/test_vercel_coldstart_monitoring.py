"""
Tests for Vercel Cold-Start & Warm-Up Monitoring (Issue #788)
============================================================
Validates cold-start detection, warm-up endpoint responses, database health check,
invocation lifecycle tracking, and diagnostic metadata.
"""

import os
import unittest
from unittest.mock import patch, MagicMock

from app import create_app
from utils.coldstart_monitor import (
    get_instance_id,
    get_uptime_seconds,
    record_invocation,
    perform_warmup_check,
    get_coldstart_diagnostics,
)


class TestVercelColdStartMonitoring(unittest.TestCase):
    """Test suite for serverless cold start and warm up monitoring."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_instance_id_and_uptime(self):
        """Instance ID is a non-empty string and uptime is positive."""
        instance_id = get_instance_id()
        self.assertIsInstance(instance_id, str)
        self.assertTrue(len(instance_id) > 0)

        uptime = get_uptime_seconds()
        self.assertIsInstance(uptime, float)
        self.assertGreaterEqual(uptime, 0.0)

    def test_record_invocation_tracking(self):
        """record_invocation increments counter and calculates idle time."""
        first = record_invocation()
        self.assertIn("instance_id", first)
        self.assertIn("invocation_count", first)
        self.assertIn("process_uptime_seconds", first)
        self.assertIn("environment", first)

        second = record_invocation()
        self.assertEqual(second["invocation_count"], first["invocation_count"] + 1)
        self.assertFalse(second["is_cold_start"])

    def test_perform_warmup_check(self):
        """perform_warmup_check executes fast database check and returns metrics."""
        result = perform_warmup_check()
        self.assertEqual(result["status"], "ready")
        self.assertIn("warmup_duration_ms", result)
        self.assertIn("database", result)
        self.assertIn("instance_id", result)
        self.assertIn("message", result)
        self.assertGreaterEqual(result["warmup_duration_ms"], 0.0)

    def test_warmup_endpoint_api(self):
        """GET /api/warmup returns HTTP 200 with JSON payload."""
        response = self.client.get("/api/warmup")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "ready")
        self.assertIn("warmup_duration_ms", data)
        self.assertIn("database", data)

    def test_warmup_v1_endpoint_alias(self):
        """GET /api/v1/warmup returns HTTP 200 via versioned endpoint."""
        response = self.client.get("/api/v1/warmup")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "ready")

    def test_coldstart_diagnostics_endpoint(self):
        """GET /api/diagnostics/coldstart returns diagnostic information."""
        response = self.client.get("/api/diagnostics/coldstart")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("instance_id", data)
        self.assertIn("invocations_served", data)
        self.assertIn("uptime_seconds", data)
        self.assertIn("cron_recommendation", data)
        self.assertEqual(data["warmup_endpoint"], "/api/warmup")

    def test_database_warning_resilience_in_warmup(self):
        """Warmup endpoint handles database connection issues gracefully without crashing."""
        with patch("db.connection.get_connection", side_effect=Exception("DB pool timeout")):
            result = perform_warmup_check()
            self.assertEqual(result["status"], "ready")
            self.assertIn("warning", result["database"]["status"])


if __name__ == "__main__":
    unittest.main()
