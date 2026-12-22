"""
Tests for Issue #2383: Opt-In SMS Deadline & Interview Reminders.
"""

from __future__ import annotations

import importlib.util
import io
import logging
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jinja2 import Environment

from utils.sms_reminder_service import (
    SMS_CIPHERTEXT_PREFIX,
    SmsReminderError,
    decrypt_phone_number,
    get_sms_preferences,
    handle_inbound_sms_stop,
    is_sms_feature_enabled,
    send_sms_reminder,
    start_sms_verification,
    unsubscribe_sms,
    update_sms_timing_preferences,
    verify_sms_otp,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class _MemoryLogHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(self.format(record))


class TestSmsReminders2383(unittest.TestCase):
    def test_feature_disabled_when_no_provider_configured(self):
        with patch.dict(os.environ, {"SMS_PROVIDER": ""}, clear=False):
            self.assertFalse(is_sms_feature_enabled())
            prefs = get_sms_preferences("student_disabled")
            self.assertFalse(prefs["enabled"])

            with self.assertRaises(SmsReminderError) as ctx:
                start_sms_verification(
                    student_id="student_disabled",
                    phone_number="+919876543210",
                )
            self.assertEqual(ctx.exception.status_code, 503)

            res = send_sms_reminder(
                student_id="student_disabled",
                reminder_type="deadline",
                message_text="Deadline tomorrow",
            )
            self.assertFalse(res["sent"])
            self.assertEqual(res["reason"], "sms_provider_not_configured")

    def test_verification_encryption_log_redaction_and_unsubscribe(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "sms_test.db")
            sent_messages = []

            def fake_provider(to_phone: str, body: str):
                sent_messages.append((to_phone, body))
                return {"status": "sent", "provider": "fake_test"}

            log_handler = _MemoryLogHandler()
            sms_logger = logging.getLogger("utils.sms_reminder_service")
            orig_level = sms_logger.level
            sms_logger.setLevel(logging.INFO)
            sms_logger.addHandler(log_handler)

            raw_phone = "+919876543210"
            try:
                with patch.dict(
                    os.environ,
                    {"SMS_PROVIDER": "stub", "SMS_ENCRYPTION_KEY": "unit-test-sms-key-material-32bytes"},
                    clear=False,
                ):
                    # 1. Start verification -> OTP dispatched, unverified so reminders blocked
                    pending = start_sms_verification(
                        student_id="student_sms_1",
                        phone_number="9876543210",
                        lead_hours=12,
                        deadline_reminders=True,
                        interview_reminders=True,
                        db_path=db_path,
                        provider_sender=fake_provider,
                        fixed_otp_for_test="482910",
                    )
                    self.assertFalse(pending["is_verified"])
                    self.assertFalse(pending["opted_in"])
                    self.assertEqual(pending["masked_phone"], "******3210")
                    self.assertEqual(len(sent_messages), 1)
                    self.assertIn("482910", sent_messages[0][1])

                    # Unverified number must NOT receive reminders
                    blocked = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="deadline",
                        message_text="Acme deadline in 12h",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertFalse(blocked["sent"])
                    self.assertEqual(blocked["reason"], "phone_not_verified")
                    self.assertEqual(len(sent_messages), 1)

                    # Raw SQLite storage encrypts phone number; plaintext never stored
                    conn = sqlite3.connect(db_path)
                    row = conn.execute("SELECT phone_encrypted, otp_hash FROM sms_reminder_subscriptions").fetchone()
                    conn.close()
                    self.assertTrue(row[0].startswith(SMS_CIPHERTEXT_PREFIX))
                    self.assertNotIn("9876543210", row[0])
                    self.assertNotIn("482910", row[1])
                    self.assertEqual(decrypt_phone_number(row[0]), raw_phone)

                    # Wrong OTP fails cleanly
                    with self.assertRaises(SmsReminderError):
                        verify_sms_otp(
                            student_id="student_sms_1",
                            code="000000",
                            db_path=db_path,
                            provider_sender=fake_provider,
                        )

                    # Correct OTP verifies and enables opt-in reminders
                    verified = verify_sms_otp(
                        student_id="student_sms_1",
                        code="482910",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertTrue(verified["is_verified"])
                    self.assertTrue(verified["opted_in"])

                    delivered = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="deadline",
                        message_text="Acme application closes tomorrow.",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertTrue(delivered["sent"])
                    self.assertEqual(len(sent_messages), 2)

                    # Timing preference adjustment & channel toggle
                    updated = update_sms_timing_preferences(
                        student_id="student_sms_1",
                        lead_hours=3,
                        deadline_reminders=False,
                        interview_reminders=True,
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertEqual(updated["lead_hours"], 3)
                    skipped_deadline = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="deadline",
                        message_text="Skipped category",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertFalse(skipped_deadline["sent"])

                    # Interview reminder still sends while opted in
                    delivered_iv = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="interview",
                        message_text="Mock interview starts in 3 hours.",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertTrue(delivered_iv["sent"])
                    self.assertEqual(len(sent_messages), 3)

                    # Unsubscribing stops messages immediately
                    unsub = unsubscribe_sms(
                        student_id="student_sms_1",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertFalse(unsub["opted_in"])
                    stopped = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="interview",
                        message_text="Should not send",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertFalse(stopped["sent"])
                    self.assertEqual(stopped["reason"], "unsubscribed")
                    self.assertEqual(len(sent_messages), 3)

                    # Re-verify and test inbound carrier STOP keyword
                    start_sms_verification(
                        student_id="student_sms_1",
                        phone_number=raw_phone,
                        db_path=db_path,
                        provider_sender=fake_provider,
                        fixed_otp_for_test="112233",
                    )
                    verify_sms_otp(
                        student_id="student_sms_1",
                        code="112233",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertTrue(handle_inbound_sms_stop(from_phone=raw_phone, body="STOP", db_path=db_path))
                    stopped_via_sms = send_sms_reminder(
                        student_id="student_sms_1",
                        reminder_type="deadline",
                        message_text="Blocked after STOP",
                        db_path=db_path,
                        provider_sender=fake_provider,
                    )
                    self.assertFalse(stopped_via_sms["sent"])

                    # Plaintext phone number never appears anywhere in logs
                    joined_logs = "\n".join(log_handler.messages)
                    self.assertNotIn("9876543210", joined_logs)
                    self.assertNotIn("482910", joined_logs)
            finally:
                sms_logger.removeHandler(log_handler)
                sms_logger.setLevel(orig_level)

    def test_template_syntax_and_blueprint_registration(self):
        env = Environment(autoescape=True)
        for path_str in ("templates/sms_reminders.html", "templates/notification_settings.html", "templates/base.html"):
            src = (REPO_ROOT / path_str).read_text(encoding="utf-8")
            env.parse(src, name=path_str)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("sms_reminders_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_sms_reminders_endpoints_when_disabled(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        client = app.test_client()

        with patch.dict(os.environ, {"SMS_PROVIDER": ""}, clear=False):
            page = client.get("/sms-reminders")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"SMS Reminders Disabled", page.data)

            res = client.post("/api/sms-reminders/send-otp", json={"phone_number": "+919876543210"})
            self.assertEqual(res.status_code, 503)


if __name__ == "__main__":
    unittest.main()
