"""
Tests for Workplace & Recruiter Email Writing Practice (#2216).

Verifies:
1. At least 10 curated scenarios are available and schema-valid.
2. Evaluation provides feedback across all 5 areas: subject_line, tone,
   length, structure, and politeness, plus a suggested improved version.
3. The student's original draft is stored verbatim and never overwritten
   by the suggested version; multiple attempts can be compared side by side.
4. Over-length drafts are rejected with clear error messages.
5. Account deletion purges saved attempts; templates pass title & SRI checks.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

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
if not _HAS_FLASK and "flask" not in sys.modules:
    flask_stub = types.ModuleType("flask")
    flask_stub.request = None
    flask_stub.jsonify = lambda *a, **kw: None
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: ""
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    sys.modules["flask"] = flask_stub

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import create_user, delete_user_account_and_personal_data  # noqa: E402
from utils.dataset_cache_manager import validate_json_data_files  # noqa: E402
from utils.email_writing_service import (  # noqa: E402
    EMAIL_SCENARIOS_PATH,
    FEEDBACK_AREAS,
    MAX_BODY_LEN,
    MAX_SUBJECT_LEN,
    compare_email_attempts,
    ensure_email_writing_schema,
    list_email_attempts,
    load_email_scenarios,
    submit_email_practice_attempt,
)
from utils.input_validator import ValidationError  # noqa: E402
from utils.sri_validator import scan_template_content  # noqa: E402


class TestEmailWritingPracticeService2216(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "email_practice_test.db"
        config.DATABASE_PATH = str(self._db_path)
        run_migrations(str(self._db_path))
        ensure_email_writing_schema()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_at_least_10_scenarios_exist_and_data_validates(self) -> None:
        scenarios = load_email_scenarios(EMAIL_SCENARIOS_PATH)
        self.assertGreaterEqual(len(scenarios), 10)
        self.assertTrue(any(s["id"] == "deadline_extension" for s in scenarios))

        data_check = validate_json_data_files(PROJECT_ROOT / "data", raise_on_error=False)
        self.assertTrue(data_check["valid"], f"Invalid JSON data files: {data_check.get('invalid_files')}")

    def test_five_area_feedback_non_overwriting_draft_and_attempt_comparison(self) -> None:
        create_user("stu_ew", "Writer Student", "ew@example.invalid", "hash")

        first_subject = "hey"
        first_body = "plz extend my deadline till wednesday thx"
        with patch("utils.gemini.generate_json_response", side_effect=RuntimeError("offline")):
            att1 = submit_email_practice_attempt(
                student_id="stu_ew",
                scenario_id="deadline_extension",
                subject=first_subject,
                body=first_body,
            )

        # All 5 feedback areas present
        self.assertEqual(set(att1["feedback"].keys()), set(FEEDBACK_AREAS))
        self.assertEqual(set(att1["scores"].keys()), set(FEEDBACK_AREAS))
        for area in FEEDBACK_AREAS:
            self.assertTrue(att1["feedback"][area].strip())

        # Student draft preserved verbatim and NOT overwritten by suggested improvement
        self.assertEqual(att1["student_subject"], first_subject)
        self.assertEqual(att1["student_body"], first_body)
        self.assertNotEqual(att1["suggested_body"], att1["student_body"])
        self.assertTrue(att1["suggested_subject"])
        self.assertEqual(att1["attempt_number"], 1)

        # Second improved draft stored separately and compared cleanly
        second_subject = "Request for Offer Decision Extension – Software Engineer Offer"
        second_body = (
            "Dear Hiring Team,\n\n"
            "Thank you very much for extending the Software Engineer offer at NovaPay. "
            "I am excited about joining your engineering team and contributing to payments reliability.\n\n"
            "Could I kindly request a brief extension on the acceptance deadline until next Wednesday "
            "so I can complete final family discussions carefully? Thank you for your time and consideration.\n\n"
            "Best regards,\nWriter Student"
        )
        with patch("utils.gemini.generate_json_response", side_effect=RuntimeError("offline")):
            att2 = submit_email_practice_attempt(
                student_id="stu_ew",
                scenario_id="deadline_extension",
                subject=second_subject,
                body=second_body,
            )
        self.assertEqual(att2["attempt_number"], 2)
        self.assertGreater(att2["overall_score"], att1["overall_score"])

        history = list_email_attempts("stu_ew", scenario_id="deadline_extension")
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["student_body"], second_body)
        self.assertEqual(history[1]["student_body"], first_body)

        comp = compare_email_attempts("stu_ew", att1["attempt_id"], att2["attempt_id"])
        self.assertGreater(comp["overall_delta"], 0)
        self.assertGreater(comp["criteria_deltas"]["politeness"], 0)

        # Account deletion purges attempts
        purge = delete_user_account_and_personal_data("stu_ew")
        self.assertGreaterEqual(purge["deleted_counts"].get("email_writing_attempts", 0), 2)
        self.assertEqual(list_email_attempts("stu_ew"), [])

    def test_long_drafts_rejected_with_clear_message(self) -> None:
        too_long_subject = "S" * (MAX_SUBJECT_LEN + 1)
        with self.assertRaises(ValidationError) as ctx_subj:
            submit_email_practice_attempt(
                student_id="stu_lim",
                scenario_id="deadline_extension",
                subject=too_long_subject,
                body="Dear Recruiter,\n\nThank you for the interview offer. Best regards,\nStudent",
            )
        self.assertIn(f"{MAX_SUBJECT_LEN:,}-character limit", ctx_subj.exception.message)

        too_long_body = "Word " * ((MAX_BODY_LEN // 5) + 50)
        with self.assertRaises(ValidationError) as ctx_body:
            submit_email_practice_attempt(
                student_id="stu_lim",
                scenario_id="deadline_extension",
                subject="Request for Deadline Extension",
                body=too_long_body,
            )
        self.assertIn(f"{MAX_BODY_LEN:,}-character limit", ctx_body.exception.message)

    def test_template_title_sri_and_non_overwrite_ui(self) -> None:
        html_text = (PROJECT_ROOT / "templates" / "email_writing_practice.html").read_text(encoding="utf-8")
        self.assertIn("Email Writing Practice –", html_text)
        self.assertIn("ewSubjectInput", html_text)
        self.assertIn("ewBodyInput", html_text)
        self.assertIn("ewSuggestedCard", html_text)
        self.assertIn("Your Draft Remains Above", html_text)
        self.assertEqual(scan_template_content(html_text, "email_writing_practice.html"), [])


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP email writing practice tests")
class TestEmailWritingPracticeHTTP2216(unittest.TestCase):
    def setUp(self) -> None:
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "ew_http_test.db"
        config.DATABASE_PATH = str(self._db_path)
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))
        self.client = app.test_client()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_email_practice_endpoints(self) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = "default_student"
            sess["last_activity"] = time.time()

        page = self.client.get("/email-practice")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Workplace &amp; Recruiter Email Practice", page.data)

        scenarios_resp = self.client.get("/api/email-practice/scenarios")
        self.assertEqual(scenarios_resp.status_code, 200)
        self.assertGreaterEqual(scenarios_resp.get_json()["count"], 10)


if __name__ == "__main__":
    unittest.main()
