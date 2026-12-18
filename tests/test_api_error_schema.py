"""Tests for utils.api_error_schema."""

import unittest

from utils.api_error_schema import (
    build_api_error,
    internal_server_error,
    not_found_error,
    unauthorized_error,
    validation_error,
)


class TestAPIErrorSchema(unittest.TestCase):
    """Unit tests for standardized API error responses."""

    def test_validation_and_not_found_and_unauthorized_share_consistent_envelope(self):
        for payload, status in (
            validation_error("Invalid page number", field="page"),
            not_found_error("Analysis"),
            unauthorized_error(),
        ):
            self.assertFalse(payload["ok"])
            self.assertIn("error", payload)
            self.assertIn("code", payload["error"])
            self.assertIn("message", payload["error"])
            self.assertEqual(payload["error"]["status"], status)

    def test_internal_server_error_includes_request_id_and_safe_message(self):
        payload, status = internal_server_error(request_id="req-77")
        self.assertEqual(status, 500)
        self.assertEqual(payload["error"]["code"], "internal_error")
        self.assertEqual(payload["error"]["request_id"], "req-77")
        self.assertNotIn("Traceback", payload["error"]["message"])


if __name__ == "__main__":
    unittest.main()
