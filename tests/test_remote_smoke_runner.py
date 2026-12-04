"""
Tests for Live Deployed URL Smoke Test Runner (Issue #791)
=========================================================
Validates URL normalization, probe execution, mock HTTP responses, JSON serialization,
and CLI argument parsing.
"""

import io
import json
import unittest
from unittest.mock import patch, MagicMock
import urllib.error

from utils.remote_smoke_runner import (
    normalize_base_url,
    probe_single_endpoint,
    run_remote_smoke_tests,
    DEFAULT_SMOKE_PROBES,
    cli_main,
)


class TestRemoteSmokeRunner(unittest.TestCase):
    """Test suite for live deployed smoke test runner."""

    def test_normalize_base_url(self):
        """Trims trailing slashes and prepends https if missing."""
        self.assertEqual(normalize_base_url("my-app.vercel.app/"), "https://my-app.vercel.app")
        self.assertEqual(normalize_base_url("http://localhost:5000/"), "http://localhost:5000")
        self.assertEqual(normalize_base_url("https://example.com"), "https://example.com")

    def test_probe_single_endpoint_success(self):
        """Verifies a successful probe with status 200 and matching body substring."""
        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 200
        mock_resp.info.return_value = {"X-Request-ID": "test-req-123", "Content-Type": "text/html"}
        mock_resp.read.return_value = b"<html><body>Welcome to AI Campus Placement Agent</body></html>"
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        probe = {"path": "/", "expected_code": 200, "content_match": "AI Campus", "desc": "Home"}

        with patch("urllib.request.urlopen", return_value=mock_resp):
            res = probe_single_endpoint("https://example.com", probe)
            self.assertTrue(res["passed"])
            self.assertEqual(res["status_code"], 200)
            self.assertTrue(res["has_request_id"])
            self.assertIsNone(res["error"])

    def test_probe_single_endpoint_http_error_handled(self):
        """Handles HTTPError (e.g. 404) properly and passes when expected_code matches."""
        mock_err = urllib.error.HTTPError(
            url="https://example.com/not-found",
            code=404,
            msg="Not Found",
            hdrs={"X-Request-ID": "404-req"},
            fp=io.BytesIO(b"404 Custom Not Found"),
        )

        probe = {"path": "/not-found", "expected_code": 404, "content_match": "404", "desc": "Not Found"}

        with patch("urllib.request.urlopen", side_effect=mock_err):
            res = probe_single_endpoint("https://example.com", probe)
            self.assertTrue(res["passed"])
            self.assertEqual(res["status_code"], 404)
            self.assertIsNone(res["error"])

    def test_probe_single_endpoint_content_mismatch_fails(self):
        """Fails when response body is missing expected substring."""
        mock_resp = MagicMock()
        mock_resp.getcode.return_value = 200
        mock_resp.info.return_value = {}
        mock_resp.read.return_value = b"Completely different content"
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        probe = {"path": "/healthz", "expected_code": 200, "content_match": "status", "desc": "Health"}

        with patch("urllib.request.urlopen", return_value=mock_resp):
            res = probe_single_endpoint("https://example.com", probe)
            self.assertFalse(res["passed"])
            self.assertIn("not found in body", res["error"])

    def test_run_remote_smoke_tests_aggregation(self):
        """Verifies summary metrics and calculation of average latency across probes."""
        custom_probes = [
            {"path": "/", "expected_code": 200, "content_match": "Home", "desc": "Home"},
            {"path": "/healthz", "expected_code": 200, "content_match": "ok", "desc": "Health"},
        ]

        def fake_probe(base_url, probe, timeout_seconds=10.0):
            return {
                "path": probe["path"],
                "url": f"{base_url}{probe['path']}",
                "description": probe["desc"],
                "expected_code": (200,),
                "status_code": 200,
                "latency_ms": 50.0,
                "passed": True,
                "error": None,
                "has_request_id": True,
            }

        with patch("utils.remote_smoke_runner.probe_single_endpoint", side_effect=fake_probe):
            summary = run_remote_smoke_tests("https://app.vercel.app", probes=custom_probes)
            self.assertTrue(summary["all_passed"])
            self.assertEqual(summary["total_probes"], 2)
            self.assertEqual(summary["passed_count"], 2)
            self.assertEqual(summary["failed_count"], 0)
            self.assertEqual(summary["avg_latency_ms"], 50.0)

    def test_cli_main_json_flag(self):
        """CLI runs and outputs valid JSON when --json flag is passed."""
        with patch("utils.remote_smoke_runner.run_remote_smoke_tests") as mock_run:
            mock_run.return_value = {
                "base_url": "https://test.vercel.app",
                "all_passed": True,
                "total_probes": 1,
                "passed_count": 1,
                "failed_count": 0,
                "avg_latency_ms": 25.0,
                "max_latency_threshold_ms": 3000.0,
                "probes": [],
            }
            with patch("sys.argv", ["remote_smoke_runner.py", "https://test.vercel.app", "--json"]):
                with patch("sys.stdout", new=io.StringIO()) as fake_out:
                    code = cli_main()
                    self.assertEqual(code, 0)
                    output = fake_out.getvalue()
                    data = json.loads(output)
                    self.assertTrue(data["all_passed"])


if __name__ == "__main__":
    unittest.main()
