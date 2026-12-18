"""Tests for utils.public_health_filter."""

import unittest

from utils.public_health_filter import (
    HealthCheckResponse,
    build_health_response,
    contains_sensitive_health_fields,
    redact_sensitive_diagnostics,
)


class TestPublicHealthFilter(unittest.TestCase):
    """Unit tests for limiting public health checks to non-sensitive status."""

    def test_public_health_response_excludes_paths_versions_and_internals(self):
        diagnostics = {
            "db_path": "/var/data/placement.db",
            "python_version": "3.11.9",
            "api_key": "sk-secret-123",
            "uptime_seconds": 4200,
        }
        public_payload = build_health_response(
            is_healthy=True,
            timestamp="2026-12-17T00:00:00Z",
            is_authenticated_admin=False,
            diagnostics=diagnostics,
        )
        self.assertEqual(set(public_payload.keys()), {"status", "healthy", "timestamp"})
        self.assertEqual(contains_sensitive_health_fields(public_payload), [])
        self.assertNotIn("db_path", public_payload)
        self.assertNotIn("diagnostics", public_payload)

    def test_protected_admin_response_includes_diagnostics_with_secrets_redacted(self):
        diagnostics = {
            "db_path": "/var/data/placement.db",
            "database_url": "postgres://user:pass@host/db",
            "api_key": "sk-secret-123",
            "uptime_seconds": 4200,
        }
        admin_payload = build_health_response(
            is_healthy=True,
            timestamp="2026-12-17T00:00:00Z",
            is_authenticated_admin=True,
            diagnostics=diagnostics,
        )
        self.assertIn("diagnostics", admin_payload)
        self.assertEqual(admin_payload["diagnostics"]["uptime_seconds"], 4200)
        self.assertEqual(admin_payload["diagnostics"]["api_key"], "[REDACTED]")
        self.assertEqual(admin_payload["diagnostics"]["database_url"], "[REDACTED]")

    def test_contains_sensitive_health_fields_flags_leaked_keys(self):
        leaked = {"status": "ok", "healthy": True, "timestamp": "t", "db_path": "/tmp/a.db"}
        self.assertEqual(contains_sensitive_health_fields(leaked), ["db_path"])


if __name__ == "__main__":
    unittest.main()
