"""Tests for utils.provider_timeout_recovery."""

import unittest

from utils.provider_timeout_recovery import (
    ProviderTimeoutResponse,
    build_timeout_recovery_response,
    is_timeout_exception,
)


class TestProviderTimeoutRecovery(unittest.TestCase):
    """Unit tests for recoverable AI provider timeout handling."""

    def test_is_timeout_exception_detects_timeout_error_and_messages(self):
        self.assertTrue(is_timeout_exception(TimeoutError("Read timed out")))
        self.assertTrue(is_timeout_exception(RuntimeError("504 Gateway Timeout")))
        self.assertFalse(is_timeout_exception(ValueError("Invalid JSON")))

    def test_build_timeout_recovery_response_prevents_duplicate_save_and_allows_retry(self):
        resp = build_timeout_recovery_response("req-555", timeout_seconds=30, retry_after_seconds=5)
        self.assertIsInstance(resp, ProviderTimeoutResponse)
        self.assertTrue(resp.timed_out)
        self.assertEqual(resp.http_status, 504)
        self.assertEqual(resp.error_code, "ai_provider_timeout")
        self.assertFalse(resp.should_save_result)
        self.assertTrue(resp.can_retry)
        self.assertIn("after 30s", resp.user_message)
        self.assertEqual(resp.to_dict()["request_id"], "req-555")


if __name__ == "__main__":
    unittest.main()
