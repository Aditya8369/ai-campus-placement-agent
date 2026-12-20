"""
Tests for Academic Setback Answer Coach (#2323).
===============================================
Verifies:
- Selecting each situation ('backlog', 'gap', 'low_score') and aliases.
- Drafting honest, concise structure (what_happened, what_changed,
  evidence_of_improvement) plus one follow-up question to expect.
- Strictly zero fact invention (deterministic and verified AI-polish guard) and
  explicit flagging of missing information.
- Session-only design: inputs are never persisted to SQLite, files, flask_session,
  localStorage, or sessionStorage; responses set `Cache-Control: no-store, private`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.academic_setback_coach import (
    draft_academic_setback_answer,
    get_setback_situations,
    normalize_situation,
)

_HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestAcademicSetbackCoachService(unittest.TestCase):
    """Covers structured drafting, missing-info detection, and anti-fabrication checks."""

    def test_situations_catalog_and_normalization(self) -> None:
        sits = get_setback_situations()
        self.assertEqual([s["id"] for s in sits], ["backlog", "gap", "low_score"])
        self.assertEqual(normalize_situation("Backlogs"), "backlog")
        self.assertEqual(normalize_situation("gap year"), "gap")
        self.assertEqual(normalize_situation("low cgpa"), "low_score")
        with self.assertRaises(ValueError):
            normalize_situation("salary_negotiation")

    def test_complete_facts_produce_concise_structure_and_one_followup(self) -> None:
        # 1. Backlog (cleared)
        backlog_res = draft_academic_setback_answer(
            situation="backlog",
            facts={
                "backlog_status": "cleared",
                "subject_or_count": "1 backlog in Operating Systems",
                "timeline_or_next_exam": "Cleared Dec 2025",
                "what_happened": "I underestimated systems labs alongside an illness in semester 4",
                "what_changed": "Created a weekly problem-solving schedule and reviewed lecture notes daily",
                "evidence_of_improvement": "Passed on first re-attempt and scored 8.2 SGPA in semester 6",
            },
        )
        self.assertEqual(backlog_res["situation"], "backlog")
        self.assertFalse(backlog_res["has_missing_information"])
        self.assertEqual(backlog_res["missing_information"], [])
        self.assertTrue(backlog_res["structure"]["what_happened"]["provided"])
        self.assertTrue(backlog_res["structure"]["what_changed"]["provided"])
        self.assertTrue(backlog_res["structure"]["evidence_of_improvement"]["provided"])
        self.assertIn("Operating Systems", backlog_res["concise_draft"])
        self.assertIn("8.2 SGPA", backlog_res["concise_draft"])
        self.assertIsInstance(backlog_res["follow_up_question"], str)
        self.assertTrue(backlog_res["follow_up_question"].endswith("?"))
        self.assertFalse(backlog_res["persisted"])

        # 2. Gap year
        gap_res = draft_academic_setback_answer(
            situation="gap",
            facts={
                "gap_duration_or_dates": "June 2024 – April 2025",
                "what_happened": "Paused full-time work search to assist with family medical care",
                "what_changed": "Set a daily 2-hour coding and system design routine after caregiving hours",
                "evidence_of_improvement": "Built a deployed Flask task tracker and passed 3 mock technical screens",
            },
        )
        self.assertFalse(gap_res["has_missing_information"])
        self.assertIn("June 2024 – April 2025", gap_res["concise_draft"])
        self.assertIn("keep your core technical", gap_res["follow_up_question"].lower())

        # 3. Low semester score with explicit scale
        low_res = draft_academic_setback_answer(
            situation="low_score",
            facts={
                "score_with_scale": "6.3 / 10 CGPA",
                "what_happened": "My first-year theory transition was slow while adjusting to college workload",
                "what_changed": "Focused on hands-on lab builds and active weekly office hours",
                "evidence_of_improvement": "Raised semester 6–7 SGPA to 7.9 and shipped our backend capstone",
            },
        )
        self.assertFalse(low_res["has_missing_information"])
        self.assertIn("6.3 / 10 CGPA", low_res["concise_draft"])
        self.assertIn("low score", low_res["follow_up_question"].lower())

    def test_missing_information_is_flagged_and_never_invented(self) -> None:
        partial = draft_academic_setback_answer(
            situation="backlog",
            facts={
                "what_happened": "Missed exam due to dengue fever",
            },
        )
        self.assertTrue(partial["has_missing_information"])
        missing_fields = set(partial["missing_fields"])
        self.assertIn("backlog_status", missing_fields)
        self.assertIn("subject_or_count", missing_fields)
        self.assertIn("timeline_or_next_exam", missing_fields)
        self.assertIn("what_changed", missing_fields)
        self.assertIn("evidence_of_improvement", missing_fields)

        # Unprovided sections must report Missing fact placeholder rather than fabricating
        self.assertFalse(partial["structure"]["what_changed"]["provided"])
        self.assertIn("Missing fact", partial["structure"]["what_changed"]["text"])
        self.assertFalse(partial["structure"]["evidence_of_improvement"]["provided"])
        self.assertIn("Missing fact", partial["structure"]["evidence_of_improvement"]["text"])

        # Draft only uses entered reason and does not invent fake subjects/numbers
        self.assertIn("Missed exam due to dengue fever", partial["concise_draft"])
        self.assertNotIn("CGPA", partial["concise_draft"])
        self.assertNotIn("9.", partial["concise_draft"])

        # Raw score without grading scale triggers scale flag
        raw_score_res = draft_academic_setback_answer(
            situation="low_score",
            facts={
                "score_with_scale": "6.2",
                "what_happened": "Struggled with calculus in sem 1",
                "what_changed": "Practiced problem sets daily",
                "evidence_of_improvement": "Improved later math project work",
            },
        )
        self.assertIn("score_with_scale", raw_score_res["missing_fields"])

    def test_active_backlog_followup_warns_not_to_predict_unpublished_results(self) -> None:
        active_res = draft_academic_setback_answer(
            situation="backlog",
            facts={
                "backlog_status": "active",
                "subject_or_count": "1 active backlog in Compiler Design",
                "timeline_or_next_exam": "Next attempt in May 2026",
                "what_happened": "Fell short in final written exam",
                "what_changed": "Completing weekly past-paper drills",
                "evidence_of_improvement": "Scoring 85% in weekly practice tests",
            },
        )
        self.assertIn("active backlog", active_res["follow_up_question"].lower())
        self.assertIn("May 2026", active_res["concise_draft"])
        self.assertIn("never promise a pass", active_res["how_to_handle_followup"].lower())

    def test_ai_grounding_guard_rejects_invented_metrics_and_sanitizes_html(self) -> None:
        facts = {
            "gap_duration_or_dates": "Jan 2025 – Apr 2025",
            "what_happened": "Took time for family relocation <b>bold</b>",
            "what_changed": "Practiced Python algorithms daily",
            "evidence_of_improvement": "Completed open-source bug fixes",
        }
        # Mock AI attempting to invent unprovided "95%" / "8.9 CGPA"
        fabricated_ai_response = {
            "what_happened": "I relocated between Jan 2025 – Apr 2025.",
            "what_changed": "I practiced Python daily and earned an 8.9 CGPA.",
            "evidence_of_improvement": "I got 95% test score in certifications.",
            "concise_draft": "I took Jan 2025 – Apr 2025 off and achieved 95% test score.",
            "follow_up_question": "How did you stay current?",
        }
        with (
            mock.patch("utils.gemini.is_ai_configured", return_value=True),
            mock.patch("utils.gemini.generate_json_response", return_value=fabricated_ai_response),
        ):
            guarded = draft_academic_setback_answer(
                situation="gap",
                facts=facts,
                use_ai=True,
            )

        self.assertEqual(guarded["source"], "deterministic_grounded")
        self.assertNotIn("95%", guarded["concise_draft"])
        self.assertNotIn("8.9", guarded["concise_draft"])
        self.assertNotIn("<b>", guarded["concise_draft"])


class TestAcademicSetbackSessionOnlyGuarantees(unittest.TestCase):
    """Confirms no persistence beyond the session on backend, frontend JS, or HTTP routes."""

    def test_zero_database_imports_and_zero_persistent_browser_storage(self) -> None:
        root = Path(__file__).resolve().parent.parent
        service_src = (root / "utils" / "academic_setback_coach.py").read_text(encoding="utf-8")
        js_src = (root / "static" / "js" / "academic_setback_coach.js").read_text(encoding="utf-8")
        tmpl_src = (root / "templates" / "academic_questions_guide.html").read_text(encoding="utf-8")
        index_src = (root / "templates" / "index.html").read_text(encoding="utf-8")

        # Backend service must not write to database tables or filesystem
        self.assertNotIn("from db.", service_src)
        self.assertNotIn("get_db_connection", service_src)
        self.assertNotIn("INSERT INTO", service_src)

        # Client JS must not use persistent browser storage or unsafe innerHTML
        self.assertNotIn("localStorage", js_src)
        self.assertNotIn("sessionStorage", js_src)
        self.assertNotIn("indexedDB", js_src)
        self.assertNotIn("document.cookie", js_src)
        self.assertNotIn("innerHTML", js_src)

        # Templates expose controls & session-only notice + navigation link
        self.assertIn("academicSetbackForm", tmpl_src)
        self.assertIn("setbackMissingBox", tmpl_src)
        self.assertIn("setbackFollowupQuestion", tmpl_src)
        self.assertIn("/interview/academic-questions", index_src)

    @unittest.skipUnless(_HAS_FLASK, "Flask is not installed in system Python")
    def test_http_routes_return_no_store_headers_and_mutate_nothing_in_session(self) -> None:
        from app import app

        app.config["TESTING"] = True
        with app.test_client() as client:
            get_resp = client.get("/interview/academic-questions")
            self.assertEqual(get_resp.status_code, 200)
            self.assertIn("no-store", get_resp.headers.get("Cache-Control", ""))

            post_resp = client.post(
                "/api/interview/academic-questions/draft",
                json={
                    "situation": "low_score",
                    "facts": {
                        "score_with_scale": "6.1 / 10 CGPA",
                        "what_happened": "Health disruption in year 1",
                    },
                },
            )
            self.assertEqual(post_resp.status_code, 200)
            self.assertIn("no-store", post_resp.headers.get("Cache-Control", ""))
            body = json.loads(post_resp.data)
            self.assertTrue(body["success"])
            self.assertFalse(body["persisted"])
            self.assertTrue(body["has_missing_information"])

            with client.session_transaction() as sess:
                self.assertNotIn("academic_setback_facts", sess)
                self.assertNotIn("facts", sess)


if __name__ == "__main__":
    unittest.main()
