"""Tests for Managerial Mock Interview Round & Curated Question Bank (#2221)."""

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

# Minimal dotenv/markupsafe stubs only when running in stripped Python environments
try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

from utils.answer_feedback_explainer import build_feedback_explanation  # noqa: E402
from utils.dataset_cache_manager import validate_json_data_files  # noqa: E402
from utils.interview_outline_service import get_outline_template  # noqa: E402
from utils.managerial_round_service import (  # noqa: E402
    MANAGERIAL_QUESTIONS_PATH,
    ROUND_MANAGERIAL,
    THEME_ORDER,
    build_managerial_session_questions,
    evaluate_answer_against_outline,
    filter_managerial_questions,
    get_managerial_round_summary,
    load_managerial_questions,
)


class TestManagerialInterviewRoundService2221(unittest.TestCase):
    def test_curated_dataset_has_at_least_25_questions_with_outlines_and_themes(self) -> None:
        payload = load_managerial_questions(MANAGERIAL_QUESTIONS_PATH)
        questions = payload["questions"]
        self.assertGreaterEqual(len(questions), 25)

        summary = get_managerial_round_summary()
        self.assertEqual(summary["round"], ROUND_MANAGERIAL)
        self.assertGreaterEqual(summary["total_questions"], 25)
        theme_ids = {t["id"] for t in summary["themes"]}
        for required_theme in THEME_ORDER:
            self.assertIn(required_theme, theme_ids)
            theme_qs = filter_managerial_questions(theme=required_theme)
            self.assertGreaterEqual(len(theme_qs), 5)

        for q in questions:
            self.assertTrue(q["what_managers_look_for"].strip())
            self.assertGreaterEqual(len(q["answer_outline"]), 3)
            self.assertEqual(len(q["outline_criteria"]), len(q["answer_outline"]))

        # Startup JSON validation remains clean
        data_check = validate_json_data_files(PROJECT_ROOT / "data", raise_on_error=False)
        self.assertTrue(data_check["valid"], f"Invalid JSON data files: {data_check.get('invalid_files')}")

    def test_build_managerial_session_covers_ownership_prioritisation_deadlines_conflict(self) -> None:
        session_qs = build_managerial_session_questions(difficulty="Intermediate", count=5)
        self.assertEqual(len(session_qs), 5)
        for q in session_qs:
            self.assertEqual(q["type"], ROUND_MANAGERIAL)
            self.assertTrue(q["what_managers_look_for"])
            self.assertGreaterEqual(len(q["answer_outline"]), 3)
            self.assertGreaterEqual(len(q["outline_criteria"]), 3)

        represented_themes = {q["theme"] for q in session_qs}
        self.assertEqual(represented_themes, set(THEME_ORDER))

        prior_qs = build_managerial_session_questions(theme="prioritisation", count=4)
        self.assertEqual(len(prior_qs), 4)
        self.assertTrue(all(q["theme"] == "prioritisation" for q in prior_qs))

    def test_feedback_explicitly_references_outline_criteria_without_changing_other_rounds(self) -> None:
        session_qs = build_managerial_session_questions(difficulty="Beginner", theme="deadlines", count=2)
        target_q = next(q for q in session_qs if q["id"] == "mgr_15")

        # Partial answer mentions notifying manager (Immediate Escalation), omits MVP scope cut and checkpoints
        partial_answer = (
            "I would immediately notify my manager as soon as I spot the timeline gap so there are no surprises."
        )
        m_eval = evaluate_answer_against_outline(target_q, partial_answer)
        self.assertIn("Immediate Escalation", m_eval["covered_criteria"])
        self.assertIn("Scope vs Resource Options", m_eval["missing_criteria"])
        self.assertIn("Immediate Escalation", m_eval["outline_feedback_summary"])
        self.assertIn("Scope vs Resource Options", m_eval["outline_feedback_summary"])

        expl = build_feedback_explanation(
            answer=partial_answer,
            question_type="Managerial",
            managerial_eval=m_eval,
        )
        self.assertIn("Scope vs Resource Options", expl["completeness_note"])
        self.assertIn("Immediate Escalation", expl.get("outline_criteria_note", ""))

        # Complete answer covering all outline criteria
        full_answer = (
            "I would immediately notify my manager about the 6-day estimate, propose an MVP scope cut option "
            "or parallel split to ship core endpoints safely, and lock daily milestone checkpoints for tracking."
        )
        full_eval = evaluate_answer_against_outline(target_q, full_answer)
        self.assertEqual(full_eval["coverage_score"], 100)
        self.assertEqual(full_eval["missing_criteria"], [])

        # Existing Technical / Behavioral rounds remain unchanged
        tech_expl = build_feedback_explanation(
            answer="Hash map lookup is O(1) average time and O(n) space.",
            question_type="Technical",
        )
        self.assertNotIn("outline_criteria_note", tech_expl)
        self.assertIn("complexity", tech_expl["completeness_note"].lower())

        behav_tpl = get_outline_template("Behavioral")
        self.assertEqual(behav_tpl["headings"][0]["title"], "Introduction / Situation")
        mgr_tpl = get_outline_template("Managerial")
        self.assertEqual(mgr_tpl["headings"][0]["title"], "Context & Stakes")

    def test_templates_routes_and_js_preserve_existing_rounds_and_wire_managerial(self) -> None:
        interview_py = (PROJECT_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        interview_html = (PROJECT_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        interview_js = (PROJECT_ROOT / "static" / "js" / "modules" / "interview.js").read_text(encoding="utf-8")

        # Existing round selector links remain intact
        self.assertIn("Full Interview (15 Qs)", interview_html)
        self.assertIn("Technical Round (5 Qs)", interview_html)
        self.assertIn("HR Round (5 Qs)", interview_html)
        self.assertIn("Behavioral Round (5 Qs)", interview_html)
        self.assertIn('["HR", "Technical", "Behavioral"]', interview_py)

        # Managerial round selector and guidance added cleanly
        self.assertIn("?round=Managerial", interview_html)
        self.assertIn("Managerial Round (5 Qs)", interview_html)
        self.assertIn("What Managers Look For", interview_html)
        self.assertIn("managerial_outline_feedback", interview_html)
        self.assertIn("managerial_outline_feedback", interview_js)
        self.assertIn("/api/interview/managerial-questions", interview_py)


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP mock interview round tests")
class TestManagerialInterviewRoundHTTP2221(unittest.TestCase):
    def setUp(self) -> None:
        import config
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "mgr_http_test.db"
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

    def test_managerial_round_api_and_page_selectable_without_breaking_other_rounds(self) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = "default_student"
            sess["last_activity"] = time.time()

        api_resp = self.client.get("/api/interview/managerial-questions")
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.get_json()
        self.assertTrue(data["success"])
        self.assertGreaterEqual(data["count"], 25)

        mgr_page = self.client.get("/interview/saved_analysis_mgr?round=Managerial")
        self.assertEqual(mgr_page.status_code, 200)
        self.assertIn(b"Managerial Round", mgr_page.data)
        self.assertIn(b"What Managers Look For", mgr_page.data)

        tech_page = self.client.get("/interview/saved_analysis_mgr?round=Technical")
        self.assertEqual(tech_page.status_code, 200)
        self.assertIn(b"Technical Round (5 Qs)", tech_page.data)


if __name__ == "__main__":
    unittest.main()
