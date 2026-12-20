"""
Tests for Issue #2325: Post-Interview & Rejection Reflection Journal.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# Minimal stubs ONLY when running under stripped system Python without python-dotenv / Flask
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None
if not _HAS_FLASK and "flask" not in sys.modules:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.__spec__ = importlib.machinery.ModuleSpec("flask", None)
    _flask_stub.has_request_context = lambda: False
    _flask_stub.has_app_context = lambda: False
    _flask_stub.session = {}
    _flask_stub.g = types.SimpleNamespace()
    _flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    _flask_stub.jsonify = lambda *a, **kw: (a[0] if a else kw)
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda loc, *a, **kw: loc
    _flask_stub.url_for = lambda ep, *a, **kw: f"/{ep}"
    _flask_stub.make_response = lambda body="", *a, **kw: body
    _flask_stub.render_template = lambda tpl, *a, **kw: tpl
    _flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = _flask_stub

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import create_user, delete_user_account_and_personal_data  # noqa: E402
from utils.post_interview_journal_service import (  # noqa: E402
    JournalValidationError,
    delete_journal_entry,
    export_journal_markdown,
    export_journal_payload,
    get_journal_entry,
    list_journal_entries,
    save_journal_entry,
    summarize_monthly_journal,
)
from utils.sri_validator import scan_template_content  # noqa: E402
from utils.student_data_exporter import build_student_data_export_manifest  # noqa: E402


class TestPostInterviewJournalService(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "journal_2325.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._cfg_patch = mock.patch.object(config.Config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        self._cfg_patch.start()
        run_migrations(str(self.db_path))

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_save_validate_list_edit_delete_and_privacy_isolation(self) -> None:
        with self.assertRaises(JournalValidationError):
            save_journal_entry(
                student_id="alice",
                round_type="",
                what_went_well="Good intro",
                what_to_improve="Time pacing",
            )
        with self.assertRaises(JournalValidationError):
            save_journal_entry(
                student_id="alice",
                round_type="Technical",
                what_went_well="",
                what_to_improve="Time pacing",
            )
        with self.assertRaises(JournalValidationError):
            save_journal_entry(
                student_id="alice",
                round_type="Technical",
                what_went_well="Solved first problem",
                what_to_improve="<script></script>   ",
            )

        saved = save_journal_entry(
            student_id="alice",
            company_name="Acme Corp",
            round_type="technical",
            outcome="rejected",
            interview_date="2026-07-04",
            questions_remembered="Design URL shortener\nLRU Cache edge cases\nLRU cache edge cases",
            what_went_well="Explained trade-offs clearly",
            what_to_improve="Missed edge cases on empty inputs and ran out of time writing tests",
        )
        self.assertEqual(saved["round_type"], "Technical Round")
        self.assertEqual(saved["outcome"], "rejected")
        self.assertEqual(saved["entry_month"], "2026-07")
        # Case-insensitive question deduplication
        self.assertEqual(saved["questions_remembered"], ["Design URL shortener", "LRU Cache edge cases"])
        self.assertIn("Time Management & Pacing", saved["themes"])
        self.assertIn("Edge Cases & Boundary Checks", saved["themes"])

        # Owner can list and read; another student ("bob") cannot
        alice_list = list_journal_entries("alice")
        self.assertEqual(len(alice_list), 1)
        self.assertEqual(list_journal_entries("bob"), [])

        with self.assertRaises(PermissionError):
            get_journal_entry("bob", saved["id"])
        with self.assertRaises(PermissionError):
            save_journal_entry(
                student_id="bob",
                entry_id=saved["id"],
                round_type="HR",
                what_went_well="Tampered",
                what_to_improve="Tampered",
            )
        with self.assertRaises(PermissionError):
            delete_journal_entry("bob", saved["id"])

        # Owner update & delete
        updated = save_journal_entry(
            student_id="alice",
            entry_id=saved["id"],
            round_type="System Design",
            outcome="rejected",
            interview_date="2026-07-04",
            questions_remembered=["Rate limiter architecture"],
            what_went_well="Good capacity estimation",
            what_to_improve="Clarify caching invalidation strategies earlier",
        )
        self.assertEqual(updated["round_type"], "System Design")
        self.assertIn("System Design & Scalability", updated["themes"])

        self.assertTrue(delete_journal_entry("alice", saved["id"]))
        self.assertEqual(list_journal_entries("alice"), [])

    def test_monthly_summary_counts_repeated_themes_and_optional_ai_summary(self) -> None:
        sid = "alice_sum"
        save_journal_entry(
            student_id=sid,
            company_name="Stripe",
            round_type="Technical",
            outcome="rejected",
            interview_date="2026-08-03",
            questions_remembered=["Implement token bucket"],
            what_went_well="Clean Python implementation",
            what_to_improve="Ran out of time handling corner cases and null checks",
            themes=["API Design"],
        )
        save_journal_entry(
            student_id=sid,
            company_name="Atlassian",
            round_type="System Design",
            outcome="rejected",
            interview_date="2026-08-19",
            questions_remembered=["Distributed rate limiter"],
            what_went_well="Good diagramming",
            what_to_improve="Missed edge cases in distributed locking and rushed database schema",
            themes=["api design"],
        )
        # Entry in a different month should NOT pollute 2026-08 summary
        save_journal_entry(
            student_id=sid,
            company_name="Razorpay",
            round_type="HR",
            outcome="passed",
            interview_date="2026-07-22",
            questions_remembered=["Why Razorpay?"],
            what_went_well="Strong ownership STAR story",
            what_to_improve="Trim background setup by 20 seconds",
        )

        # Deterministic monthly summary (no AI call)
        summary = summarize_monthly_journal(sid, month="2026-08", include_ai_summary=False)
        self.assertEqual(summary["month"], "2026-08")
        self.assertEqual(summary["total_entries"], 2)
        self.assertEqual(summary["rejection_count"], 2)
        self.assertEqual(summary["total_questions_remembered"], 2)
        self.assertEqual(summary["ai_summary_status"], "disabled")
        self.assertIsNone(summary["ai_summary"])

        counts_by_theme = {t["theme"]: t["count"] for t in summary["themes"]}
        self.assertEqual(counts_by_theme["API Design"], 2)
        self.assertEqual(counts_by_theme["Edge Cases & Boundary Checks"], 2)
        repeated_names = {t["theme"] for t in summary["repeated_themes"]}
        self.assertIn("API Design", repeated_names)
        self.assertIn("Edge Cases & Boundary Checks", repeated_names)

        # Optional AI summary when enabled & mocked
        with (
            mock.patch("utils.gemini.is_ai_configured", return_value=True),
            mock.patch(
                "utils.gemini.generate_json_response",
                return_value={
                    "headline": "August pattern: tighten edge-case checks & API design walkthroughs",
                    "recurring_patterns": ["Edge cases missed twice under time constraints"],
                    "action_plan": ["Run 3 boundary-case tests before finalizing answers"],
                },
            ),
        ):
            ai_sum = summarize_monthly_journal(sid, month="2026-08", include_ai_summary=True)
        self.assertEqual(ai_sum["ai_summary_status"], "generated")
        self.assertIn("August pattern", ai_sum["ai_summary"]["headline"])
        self.assertEqual(len(ai_sum["ai_summary"]["action_plan"]), 1)

        # Optional AI summary falls back safely when AI raises
        with (
            mock.patch("utils.gemini.is_ai_configured", return_value=True),
            mock.patch("utils.gemini.generate_json_response", side_effect=RuntimeError("AI unavailable")),
        ):
            fallback_sum = summarize_monthly_journal(sid, month="2026-08", include_ai_summary=True)
        self.assertEqual(fallback_sum["ai_summary_status"], "fallback")
        self.assertIsNone(fallback_sum["ai_summary"])
        self.assertEqual(fallback_sum["total_entries"], 2)

    def test_private_exports_gdpr_manifest_and_account_deletion(self) -> None:
        create_user("stu_j_exp", "Neha Gupta", "neha@example.com", "pw_hash")
        create_user("stu_j_other", "Other User", "other@example.com", "pw_hash")

        save_journal_entry(
            student_id="stu_j_exp",
            company_name="Flipkart",
            round_type="Technical",
            outcome="completed",
            interview_date="2026-09-02",
            questions_remembered=["LRU Cache", "Merge Intervals"],
            what_went_well="Clear dry run",
            what_to_improve="Explain space complexity upfront",
        )
        save_journal_entry(
            student_id="stu_j_other",
            company_name="SecretCo",
            round_type="HR",
            outcome="rejected",
            interview_date="2026-09-03",
            what_went_well="Honest reflection",
            what_to_improve="Private secret note",
        )

        # JSON & Markdown journal exports contain only owner's records
        json_exp = export_journal_payload("stu_j_exp", month="2026-09")
        self.assertEqual(json_exp["total_entries"], 1)
        self.assertEqual(json_exp["entries"][0]["company_name"], "Flipkart")

        md_exp = export_journal_markdown("stu_j_exp", month="2026-09")
        self.assertIn("Flipkart", md_exp)
        self.assertNotIn("SecretCo", md_exp)
        self.assertIn("Explain space complexity upfront", md_exp)

        # Included in full personal data export manifest
        manifest = build_student_data_export_manifest("stu_j_exp")
        self.assertEqual(manifest["summary_counts"]["post_interview_journal_entries_count"], 1)
        self.assertEqual(manifest["post_interview_journal_entries"][0]["company_name"], "Flipkart")

        # Account deletion purges journal entries cleanly
        delete_user_account_and_personal_data("stu_j_exp")
        self.assertEqual(list_journal_entries("stu_j_exp"), [])
        self.assertEqual(len(list_journal_entries("stu_j_other")), 1)


class TestJournalTemplateAndStatic(unittest.TestCase):
    def test_template_sri_form_controls_and_js_safe_dom(self) -> None:
        tpl_path = REPO_ROOT / "templates" / "interview_journal.html"
        content = tpl_path.read_text(encoding="utf-8")
        issues = scan_template_content(content, tpl_path.name)
        self.assertEqual(issues, [], f"SRI issues found: {issues}")

        self.assertIn("Post-Interview &amp; Rejection Reflection Journal", content)
        self.assertIn("postInterviewJournalForm", content)
        self.assertIn("journalRoundType", content)
        self.assertIn("journalQuestions", content)
        self.assertIn("journalWentWell", content)
        self.assertIn("journalToImprove", content)
        self.assertIn("btnExportJournalMd", content)
        self.assertIn("btnExportJournalJson", content)

        js = (REPO_ROOT / "static" / "js" / "interview_journal.js").read_text(encoding="utf-8")
        self.assertIn("/api/interview-journal", js)
        self.assertNotIn("innerHTML +=", js)


@unittest.skipUnless(_HAS_FLASK, "Flask is not installed in system Python")
class TestPostInterviewJournalRoutes(unittest.TestCase):
    def setUp(self) -> None:
        from app import create_app

        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "journal_routes.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._cfg_patch = mock.patch.object(config.Config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        self._cfg_patch.start()
        run_migrations(str(self.db_path))
        self.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "ENFORCE_LOGIN_IN_TESTS": True})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_journal_api_privacy_summary_and_export(self) -> None:
        # Unauthenticated requests rejected
        self.assertEqual(self.client.get("/api/interview-journal").status_code, 401)

        with self.client.session_transaction() as sess:
            sess["user_id"] = "stu_r_1"
            sess["student_id"] = "stu_r_1"

        create_resp = self.client.post(
            "/api/interview-journal",
            json={
                "company_name": "Swiggy",
                "round_type": "Technical Round",
                "outcome": "rejected",
                "interview_date": "2026-09-10",
                "questions_remembered": ["Graph shortest path"],
                "what_went_well": "Wrote clean BFS helper",
                "what_to_improve": "Edge cases and time management",
            },
        )
        self.assertEqual(create_resp.status_code, 201)
        entry_id = create_resp.get_json()["entry"]["id"]

        export_resp = self.client.get("/api/interview-journal/export?format=json&month=2026-09")
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("no-store", export_resp.headers.get("Cache-Control", ""))
        exported = json.loads(export_resp.data.decode("utf-8"))
        self.assertEqual(exported["total_entries"], 1)

        # Cross-user access denied
        with self.client.session_transaction() as sess:
            sess["user_id"] = "stu_r_2"
            sess["student_id"] = "stu_r_2"
        self.assertEqual(self.client.get(f"/api/interview-journal/{entry_id}").status_code, 403)


if __name__ == "__main__":
    unittest.main()
