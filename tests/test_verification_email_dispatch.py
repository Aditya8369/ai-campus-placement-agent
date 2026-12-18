"""Tests for utils.verification_email_dispatch."""

import unittest

from utils.verification_email_dispatch import (
    VerificationEmailResult,
    dispatch_verification_email,
    mask_email_address,
)


class TestVerificationEmailDispatch(unittest.TestCase):
    """Unit tests for registration verification email dispatch and resend."""

    def test_successful_dispatch_returns_sent_and_masked_email(self):
        res = dispatch_verification_email(
            "student@example.com",
            "tok-123",
            sender_fn=lambda email, tok: True,
        )
        self.assertIsInstance(res, VerificationEmailResult)
        self.assertTrue(res.sent)
        self.assertEqual(res.status, "sent")
        self.assertEqual(res.recipient_masked, "s***@example.com")

    def test_cooldown_blocks_rapid_resend(self):
        res = dispatch_verification_email(
            "student@example.com",
            "tok-123",
            sender_fn=lambda e, t: True,
            last_sent_at=1000.0,
            cooldown_seconds=60,
            now=1020.0,
        )
        self.assertFalse(res.sent)
        self.assertEqual(res.status, "cooldown_active")
        self.assertEqual(res.retry_after_seconds, 40)

    def test_unconfigured_or_failed_sender_returns_clear_status(self):
        unconf = dispatch_verification_email("a@b.com", "tok", sender_fn=None)
        self.assertEqual(unconf.status, "smtp_unconfigured")

        def failing_sender(_e, _t):
            raise ConnectionError("SMTP down")

        failed = dispatch_verification_email("a@b.com", "tok", sender_fn=failing_sender)
        self.assertEqual(failed.status, "delivery_failed")
        self.assertEqual(mask_email_address("a@b.com"), "*@b.com")


if __name__ == "__main__":
    unittest.main()
