"""
Unit and integration tests for LinkedIn & Email Alumni/Recruiter Outreach Generator (#1220).
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without python-dotenv.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    import jinja2  # type: ignore
    from bs4 import BeautifulSoup  # type: ignore
    HAS_TEMPLATE_DEPS = True
except ImportError:
    HAS_TEMPLATE_DEPS = False

from db.migrations import _migration_022_outreach_drafts
from utils.cold_outreach_service import (
    COLD_OUTREACH_TEMPLATES,
    delete_outreach_draft,
    evaluate_politeness_checklist,
    generate_cold_outreach_message,
    inspect_profile_completeness_for_outreach,
    list_outreach_drafts,
    save_outreach_draft,
)


COMPLETE_PROFILE = {
    "full_name": "Riya Verma",
    "college": "NIT Trichy",
    "department": "Computer Science and Engineering",
    "grad_year": 2027,
    "skills": ["Python", "Distributed Systems", "PostgreSQL"],
}


class TestColdOutreachTemplatesAndLimits(unittest.TestCase):
    """Tests platform length enforcement, personal detail inclusion, and politeness checklist."""

    def test_all_templates_respect_length_limit_and_include_personal_detail(self) -> None:
        detail = "loved your talk on payment idempotency keys"
        for key, meta in COLD_OUTREACH_TEMPLATES.items():
            res = generate_cold_outreach_message(
                template_key=key,
                target_company="Stripe",
                target_role="Backend Engineering Intern",
                recipient_name="Arjun",
                personal_detail=detail,
                profile=COMPLETE_PROFILE,
            )
            self.assertLessEqual(res["char_count"], meta["max_chars"], f"{key} exceeded limit")
            self.assertEqual(res["char_count"], len(res["message_body"]))
            self.assertIn(detail, res["message_body"])
            self.assertIn("Stripe", res["message_body"])
            checks = {c["id"]: c["passed"] for c in res["politeness_checklist"]}
            self.assertTrue(checks["within_limit"], f"{key} failed within_limit")
            self.assertTrue(checks["no_first_line_referral"], f"{key} asked for referral in line 1")
            self.assertTrue(checks["includes_personal_detail"])
            self.assertTrue(checks["includes_company"])
            self.assertTrue(checks["polite_greeting"])

    def test_linkedin_connection_note_enforces_300_char_limit_even_with_long_names(self) -> None:
        long_profile = {
            "full_name": "Siddharth Subramanian Venkataraman",
            "college": "National Institute of Technology Tiruchirappalli",
            "department": "Electronics and Instrumentation Engineering",
            "skills": ["C++", "Linux"],
        }
        detail = "appreciated your article on low-latency order matching engines"
        res = generate_cold_outreach_message(
            template_key="connection_request",
            target_company="Atlassian Corporation",
            target_role="Software Development Engineer",
            recipient_name="Prashanth",
            personal_detail=detail,
            profile=long_profile,
        )
        self.assertLessEqual(len(res["message_body"]), 300)
        self.assertIn(detail, res["message_body"])

    def test_missing_profile_data_returns_helpful_prompt(self) -> None:
        res = generate_cold_outreach_message(
            template_key="alumni_chat",
            target_company="Google",
            personal_detail="saw your post on cloud reliability",
            profile={},
        )
        self.assertIn("Full Name", res["missing_profile_fields"])
        self.assertIn("College / Institution", res["missing_profile_fields"])
        self.assertTrue(res["profile_prompt"])

    def test_politeness_checklist_flags_first_line_referral_ask(self) -> None:
        checks = {
            c["id"]: c["passed"]
            for c in evaluate_politeness_checklist(
                "Hi, please refer me to Google right away!",
                template_key="connection_request",
                company="Google",
                personal_detail="loved your post",
                max_chars=300,
            )
        }
        self.assertFalse(checks["no_first_line_referral"])

    def test_mocked_ai_polish_respects_guardrails_and_falls_back_on_violation(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}, clear=False):
            # Good mocked AI response passes and sets source='ai'
            good_ai_msg = (
                "Hi Arjun, I'm Riya from NIT Trichy! Enjoyed your PyCon talk on retries at Stripe "
                "and would love to connect."
            )
            with patch("utils.cold_outreach_service._polish_with_ai", return_value=good_ai_msg) as mock_ai:
                res = generate_cold_outreach_message(
                    template_key="connection_request",
                    target_company="Stripe",
                    recipient_name="Arjun",
                    personal_detail="Enjoyed your PyCon talk on retries",
                    profile=COMPLETE_PROFILE,
                    use_ai=True,
                )
            self.assertEqual(mock_ai.call_count, 1)
            self.assertEqual(res["source"], "ai")
            self.assertEqual(res["message_body"], good_ai_msg)

            # Unsafe/overlong mocked AI response falls back cleanly to deterministic template
            bad_ai_msg = "Please refer me immediately! " + ("x" * 350)
            with patch("utils.cold_outreach_service._polish_with_ai", return_value=bad_ai_msg):
                res_fallback = generate_cold_outreach_message(
                    template_key="connection_request",
                    target_company="Stripe",
                    recipient_name="Arjun",
                    personal_detail="Enjoyed your PyCon talk on retries",
                    profile=COMPLETE_PROFILE,
                    use_ai=True,
                )
            self.assertEqual(res_fallback["source"], "template")
            self.assertLessEqual(res_fallback["char_count"], 300)


class TestSavedOutreachDraftsPersistence(unittest.TestCase):
    """Verifies only explicit user drafts are saved and generation stores nothing."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "outreach_drafts.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_022_outreach_drafts(cur)
        _migration_022_outreach_drafts(cur)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_generation_stores_nothing_and_explicit_drafts_isolate_users(self) -> None:
        gen = generate_cold_outreach_message(
            template_key="connection_request",
            target_company="Razorpay",
            personal_detail="admired your API docs design",
            profile=COMPLETE_PROFILE,
        )
        # Generating never persists any database record automatically
        self.assertEqual(list_outreach_drafts("stu_1", conn=self.conn), [])

        saved = save_outreach_draft(
            "stu_1",
            template_key="connection_request",
            target_company="Razorpay",
            personal_detail="admired your API docs design",
            message_body=gen["message_body"],
            conn=self.conn,
        )
        self.assertEqual(len(list_outreach_drafts("stu_1", conn=self.conn)), 1)
        self.assertEqual(list_outreach_drafts("stu_2", conn=self.conn), [])

        self.assertFalse(delete_outreach_draft("stu_2", saved["id"], conn=self.conn))
        self.assertTrue(delete_outreach_draft("stu_1", saved["id"], conn=self.conn))
        self.assertEqual(list_outreach_drafts("stu_1", conn=self.conn), [])

        with self.assertRaises(ValueError):
            save_outreach_draft(
                "stu_1",
                template_key="connection_request",
                target_company="Razorpay",
                personal_detail="note",
                message_body="a" * 301,
                conn=self.conn,
            )


@unittest.skipUnless(HAS_TEMPLATE_DEPS, "jinja2 and bs4 required for template checks")
class TestColdOutreachTemplate(unittest.TestCase):
    """Validates templates/outreach_messages.html controls."""

    def test_template_renders_counter_checklist_missing_prompt_and_copy_button(self) -> None:
        raw_html = (PROJECT_ROOT / "templates" / "outreach_messages.html").read_text(encoding="utf-8")
        c_start = raw_html.index("{% block content %}") + len("{% block content %}")
        c_end = raw_html.index("{% endblock %}", c_start)
        snippet = raw_html[c_start:c_end]

        import json
        env = jinja2.Environment(autoescape=True)
        rendered = env.from_string(snippet).render(
            templates=COLD_OUTREACH_TEMPLATES,
            templates_json=json.dumps(COLD_OUTREACH_TEMPLATES),
            profile_status=inspect_profile_completeness_for_outreach({}),
            saved_drafts=[],
            prefill_company="Stripe",
            prefill_role="SDE",
        )
        soup = BeautifulSoup(rendered, "html.parser")
        self.assertIsNotNone(soup.find(id="missingProfilePrompt"))
        self.assertIsNotNone(soup.find(id="coCharCounterBadge"))
        self.assertIsNotNone(soup.find(id="coPolitenessChecklist"))
        self.assertIsNotNone(soup.find(id="btnCopyColdOutreach"))
        self.assertIsNotNone(soup.find(id="btnSaveOutreachDraft"))


@unittest.skipUnless(HAS_FLASK, "Flask required for route integration tests")
class TestColdOutreachRoutes(unittest.TestCase):
    """Tests outreach generator and drafts endpoints."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "outreach_routes.db")

        import utils.database as db_mod
        from routes.tracker import tracker_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(tracker_bp)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_generate_and_save_draft_endpoints(self) -> None:
        gen_resp = self.client.post(
            "/api/outreach-messages/generate",
            json={
                "template_key": "connection_request",
                "target_company": "Google",
                "personal_detail": "loved your distributed systems post",
            },
        )
        self.assertEqual(gen_resp.status_code, 200)
        gdata = gen_resp.get_json()
        self.assertLessEqual(gdata["char_count"], 300)
        self.assertTrue(gdata["profile_prompt"])

        draft_resp = self.client.post(
            "/api/outreach-messages/drafts",
            json={
                "template_key": "connection_request",
                "target_company": "Google",
                "personal_detail": "loved your distributed systems post",
                "message_body": gdata["message_body"],
            },
        )
        self.assertEqual(draft_resp.status_code, 201)


if __name__ == "__main__":
    unittest.main()
