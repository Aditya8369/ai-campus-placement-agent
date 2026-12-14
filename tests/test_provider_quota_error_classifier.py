"""Tests for utils.provider_quota_error_classifier."""

import unittest

from utils.provider_quota_error_classifier import (
    AnalysisFailureClassification,
    classify_analysis_error,
    format_error_response_payload,
)


class TestProviderQuotaErrorClassifier(unittest.TestCase):
    """Unit tests for distinguishing quota errors from general analysis failures."""

    def test_quota_exhaustion_disables_immediate_retry(self):
        result = classify_analysis_error("You exceeded your current quota, please check your billing.")
        self.assertIsInstance(result, AnalysisFailureClassification)
        self.assertEqual(result.category, "quota_exhausted")
        self.assertEqual(result.http_status, 429)
        self.assertFalse(result.retry_recommended)
        self.assertIn("quota", result.user_message.lower())

    def test_rate_limit_429_extracts_retry_after_seconds(self):
        result = classify_analysis_error("429 Too Many Requests. Retry after 45 seconds.", status_code=429)
        self.assertEqual(result.category, "rate_limited")
        self.assertEqual(result.http_status, 429)
        self.assertFalse(result.retry_recommended)
        self.assertEqual(result.retry_after_seconds, 45)
        self.assertIn("45 seconds", result.user_message)

    def test_rate_limit_extracts_minutes_and_converts_to_seconds(self):
        result = classify_analysis_error("Rate limit reached. Try again in 2 minutes.")
        self.assertEqual(result.category, "rate_limited")
        self.assertEqual(result.retry_after_seconds, 120)

    def test_invalid_input_error_classified_as_400_without_retry(self):
        result = classify_analysis_error("maximum context length exceeded", status_code=400)
        self.assertEqual(result.category, "invalid_input")
        self.assertEqual(result.http_status, 400)
        self.assertFalse(result.retry_recommended)

    def test_transient_timeout_recommends_retry(self):
        result = classify_analysis_error("504 Gateway Timeout while calling model", status_code=504)
        self.assertEqual(result.category, "transient_server")
        self.assertEqual(result.http_status, 503)
        self.assertTrue(result.retry_recommended)
        self.assertEqual(result.retry_after_seconds, 10)

    def test_general_error_fallback(self):
        result = classify_analysis_error("Unexpected KeyError in parser")
        self.assertEqual(result.category, "general_error")
        self.assertEqual(result.http_status, 500)
        self.assertTrue(result.retry_recommended)

    def test_format_error_response_payload_returns_dict_and_status(self):
        payload, code = format_error_response_payload("insufficient_quota", retry_after_seconds=300)
        self.assertEqual(code, 429)
        self.assertEqual(payload["error"]["category"], "quota_exhausted")
        self.assertEqual(payload["error"]["retry_after_seconds"], 300)
        self.assertFalse(payload["error"]["retry_recommended"])

    def test_is_quota_or_rate_limit_error_helper(self):
        from utils.provider_quota_error_classifier import is_quota_or_rate_limit_error

        self.assertTrue(is_quota_or_rate_limit_error("RESOURCE_EXHAUSTED", status_code=429))
        self.assertFalse(is_quota_or_rate_limit_error("504 Gateway Timeout", status_code=504))

    def test_get_retry_guidance_message_formats_wait_and_no_retry(self):
        from utils.provider_quota_error_classifier import get_retry_guidance_message

        quota_cls = classify_analysis_error("insufficient_quota")
        self.assertIn("Do not retry immediately", get_retry_guidance_message(quota_cls))

        rate_cls = classify_analysis_error("Too Many Requests. Retry after 30 seconds.")
        self.assertIn("Wait 30s", get_retry_guidance_message(rate_cls))

        transient_cls = classify_analysis_error("Service unavailable", status_code=503)
        self.assertIn("Safe to retry after 10s", get_retry_guidance_message(transient_cls))


if __name__ == "__main__":
    unittest.main()
