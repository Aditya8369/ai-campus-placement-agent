"""
Tests for Interview Invitation Reply Generator (#2217).

Verifies:
1. Accept, reschedule, and decline reply types produce complete drafts from
   entered company, role, date, and alternative time fields.
2. Missing required fields return clear structured validation errors.
3. Drafts contain zero unfilled placeholder tokens even when optional fields
   (recruiter_name, candidate_name, reason, time_zone) are omitted.
4. UI renders confirmation checklist (time zone, mode, documents), editable
   draft controls, and integrates `writeToClipboard` with execCommand fallback.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

from utils.input_validator import ValidationError  # noqa: E402
from utils.interview_reply_service import (  # noqa: E402
    CONFIRMATION_CHECKLIST,
    VALID_REPLY_TYPES,
    generate_interview_reply,
    has_unfilled_placeholders,
)
from utils.sri_validator import scan_template_content  # noqa: E402


class TestInterviewReplyGeneratorService2217(unittest.TestCase):
    def test_accept_reschedule_and_decline_produce_complete_drafts_without_placeholders(self) -> None:
        # 1. Accept (minimal required fields only)
        acc = generate_interview_reply(
            reply_type="accept",
            company="Razorpay",
            role="Backend Engineer Intern",
            date="Friday, March 20 at 2:00 PM IST",
        )
        self.assertEqual(acc["reply_type"], "accept")
        self.assertIn("Razorpay", acc["subject"])
        self.assertIn("Backend Engineer Intern", acc["body"])
        self.assertIn("Friday, March 20 at 2:00 PM IST", acc["body"])
        self.assertFalse(acc["has_unfilled_placeholders"])
        self.assertFalse(has_unfilled_placeholders(acc["full_text"]))

        # 2. Reschedule (uses alternative time & optional reason/names)
        resched = generate_interview_reply(
            reply_type="reschedule",
            company="Google",
            role="STEP Intern",
            date="Tuesday, April 7 at 11:00 AM",
            alternative_time="Wednesday, April 8 between 10:00 AM and 4:00 PM",
            time_zone="IST",
            reason="a university end-semester examination",
            recruiter_name="Ananya",
            candidate_name="Rohan Verma",
        )
        self.assertIn("Dear Ananya,", resched["body"])
        self.assertIn("Tuesday, April 7 at 11:00 AM (IST)", resched["body"])
        self.assertIn("Wednesday, April 8 between 10:00 AM and 4:00 PM (IST)", resched["body"])
        self.assertIn("university end-semester examination", resched["body"])
        self.assertIn("Rohan Verma", resched["body"])
        self.assertFalse(has_unfilled_placeholders(resched["full_text"]))

        # 3. Decline
        dec = generate_interview_reply(
            reply_type="decline",
            company="Acme Analytics",
            role="Data Analyst",
            date="Monday, April 13 at 3:30 PM",
        )
        self.assertEqual(dec["reply_type"], "decline")
        self.assertIn("decline", dec["body"].lower())
        self.assertIn("Acme Analytics", dec["body"])
        self.assertFalse(has_unfilled_placeholders(dec["full_text"]))

        # Verify confirmation checklist covers time zone, mode, documents
        checklist_ids = {item["id"] for item in CONFIRMATION_CHECKLIST}
        self.assertEqual(checklist_ids, {"timezone", "mode", "documents"})
        self.assertEqual(set(VALID_REPLY_TYPES), {"accept", "reschedule", "decline"})

    def test_missing_required_fields_raise_clear_validation_errors(self) -> None:
        # Missing company, role, date
        with self.assertRaises(ValidationError) as ctx_base:
            generate_interview_reply(reply_type="accept", company="", role="", date="")
        self.assertIn("company", ctx_base.exception.field_errors)
        self.assertIn("role", ctx_base.exception.field_errors)
        self.assertIn("date", ctx_base.exception.field_errors)
        self.assertIn("Company name is required", ctx_base.exception.message)

        # Missing alternative_time on reschedule
        with self.assertRaises(ValidationError) as ctx_resched:
            generate_interview_reply(
                reply_type="reschedule",
                company="Infosys",
                role="Systems Engineer",
                date="Friday 10 AM",
                alternative_time="   ",
            )
        self.assertIn("alternative_time", ctx_resched.exception.field_errors)
        self.assertIn("alternative", ctx_resched.exception.message.lower())

        # Invalid reply_type
        with self.assertRaises(ValidationError) as ctx_type:
            generate_interview_reply(
                reply_type="unknown",
                company="Infosys",
                role="Systems Engineer",
                date="Friday 10 AM",
            )
        self.assertIn("reply_type", ctx_type.exception.field_errors)

    def test_template_title_sri_checklist_and_clipboard_fallback_wiring(self) -> None:
        html_text = (PROJECT_ROOT / "templates" / "interview_reply.html").read_text(encoding="utf-8")
        utils_js = (PROJECT_ROOT / "static" / "js" / "modules" / "utils.js").read_text(encoding="utf-8")

        self.assertIn("Interview Invitation Reply Generator –", html_text)
        self.assertIn("writeToClipboard", html_text)
        self.assertIn("js/modules/utils.js", html_text)
        self.assertIn("<textarea id=\"replyDraftBody\"", html_text)
        self.assertIn("replyConfirmationChecklistCard", html_text)
        self.assertIn('execCommand("copy")', utils_js)
        self.assertEqual(scan_template_content(html_text, "interview_reply.html"), [])


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP reply generator tests")
class TestInterviewReplyGeneratorHTTP2217(unittest.TestCase):
    def setUp(self) -> None:
        import config
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "reply_http_test.db"
        config.DATABASE_PATH = str(self._db_path)
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))
        self.client = app.test_client()

    def tearDown(self) -> None:
        import config

        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_reply_page_and_generate_endpoint(self) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = "default_student"
            sess["last_activity"] = time.time()

        page = self.client.get("/interview-reply")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Interview Invitation Reply Generator", page.data)

        bad = self.client.post(
            "/api/interview-reply/generate",
            json={"reply_type": "reschedule", "company": "TCS", "role": "Ninja", "date": "Mon 2 PM"},
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("alternative_time", bad.get_json()["field_errors"])

        ok = self.client.post(
            "/api/interview-reply/generate",
            json={
                "reply_type": "reschedule",
                "company": "TCS",
                "role": "Prime",
                "date": "Mon 2 PM",
                "alternative_time": "Tue 4 PM IST",
            },
        )
        self.assertEqual(ok.status_code, 200)
        data = ok.get_json()
        self.assertTrue(data["success"])
        self.assertIn("Tue 4 PM IST", data["body"])


if __name__ == "__main__":
    unittest.main()
