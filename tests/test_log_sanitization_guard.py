"""Tests for utils.log_sanitization_guard."""

import unittest

from utils.log_sanitization_guard import (
    redact_pii_from_text,
    sanitize_exception_for_log,
    sanitize_log_payload,
)


class TestLogSanitizationGuard(unittest.TestCase):
    """Unit tests for preventing resume data from appearing in server error logs."""

    def test_redact_pii_from_text_masks_email_and_phone(self):
        raw = "Failed parsing for alice@example.com or +91-9876543210"
        cleaned = redact_pii_from_text(raw)
        self.assertNotIn("alice@example.com", cleaned)
        self.assertNotIn("9876543210", cleaned)
        self.assertIn("[REDACTED_EMAIL]", cleaned)
        self.assertIn("[REDACTED_PHONE]", cleaned)

    def test_sanitize_exception_for_log_strips_resume_text_and_keeps_context(self):
        resume = "Jane Doe Senior Backend Engineer Python Flask Docker"
        exc = ValueError(f"Unexpected token in: {resume}")
        log_entry = sanitize_exception_for_log(
            exc,
            stage="pdf_extract",
            request_id="req-99",
            resume_text=resume,
        )
        self.assertEqual(log_entry["stage"], "pdf_extract")
        self.assertEqual(log_entry["request_id"], "req-99")
        self.assertEqual(log_entry["error_type"], "ValueError")
        self.assertEqual(log_entry["resume_char_count"], len(resume))
        self.assertNotIn("Jane Doe", log_entry["error_message"])
        self.assertEqual(log_entry["error_message"], "[REDACTED_RESUME_CONTEXT]")

    def test_sanitize_log_payload_redacts_nested_sensitive_fields(self):
        payload = {
            "request_id": "req-1",
            "resume_text": "Confidential CV content",
            "nested": {"email": "bob@example.com", "status": "failed"},
        }
        cleaned = sanitize_log_payload(payload)
        self.assertEqual(cleaned["request_id"], "req-1")
        self.assertTrue(cleaned["resume_text"].startswith("[REDACTED len="))
        self.assertTrue(cleaned["nested"]["email"].startswith("[REDACTED len="))
        self.assertEqual(cleaned["nested"]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
