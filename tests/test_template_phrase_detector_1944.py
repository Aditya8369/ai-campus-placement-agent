"""Tests for Issue #1944: overused template bullet phrase detector."""

import json
import tempfile
import unittest
from pathlib import Path

from utils.template_phrase_detector import (
    DEFAULT_PHRASES_PATH,
    TemplatePhraseDataError,
    detect_overused_template_bullets,
    load_overused_bullet_phrases,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestOverusedTemplateBullets(unittest.TestCase):
    def test_curated_phrase_data_file_loads_cleanly(self):
        phrases = load_overused_bullet_phrases(DEFAULT_PHRASES_PATH)
        self.assertGreaterEqual(len(phrases), 15)
        for item in phrases:
            self.assertTrue(item["phrase"])
            self.assertTrue(item["suggestion"])

    def test_detects_known_template_phrases_and_reports_count_and_suggestions(self):
        resume = (
            "EXPERIENCE\n"
            "Software Intern, Acme Tech\n"
            "- Responsible for handling day-to-day activities and bug triage.\n"
            "- Worked on various projects across frontend and backend modules.\n"
            "- Developed a user-friendly web application with responsive design.\n"
            "- Proven track record of success as a results-driven team player.\n"
        )
        result = detect_overused_template_bullets(resume)
        self.assertTrue(result["has_flags"])
        self.assertEqual(result["flagged_count"], 4)
        self.assertIn("4 bullets", result["summary_message"])
        for finding in result["findings"]:
            self.assertTrue(finding["bullet_text"])
            self.assertTrue(finding["suggestion"])
            self.assertGreater(finding["line_number"], 0)

    def test_original_specific_bullets_are_not_flagged(self):
        clean_resume = (
            "EXPERIENCE\n"
            "Backend Intern, PayFlow Systems\n"
            "- Built an idempotent webhook retry worker in Python and Redis that cut dropped callbacks by 42%.\n"
            "- Optimized PostgreSQL composite indexes on transactions table, reducing p95 checkout queries from 380ms to 74ms.\n"
            "- Authored 28 pytest integration tests covering OAuth token rotation and Stripe failure modes.\n\n"
            "PROJECTS\n"
            "- Implemented Raft leader election simulator in Go with deterministic packet-loss injection across 5 nodes.\n"
        )
        result = detect_overused_template_bullets(clean_resume)
        self.assertFalse(result["has_flags"])
        self.assertEqual(result["flagged_count"], 0)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["summary_message"], "")
        self.assertGreaterEqual(result["total_bullets_checked"], 4)

    def test_contributor_extensible_custom_phrase_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_json = Path(tmpdir) / "custom_phrases.json"
            custom_json.write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "phrases": [
                            {
                                "id": "custom-ninja",
                                "phrase": "coding ninja passionate about synergies",
                                "category": "buzzword_filler",
                                "suggestion": "Specify languages shipped and measurable latency/reliability gains.",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            resume = "- Self-described coding ninja passionate about synergies across teams.\n"
            result = detect_overused_template_bullets(resume, data_path=custom_json)
            self.assertTrue(result["has_flags"])
            self.assertEqual(result["flagged_count"], 1)
            self.assertEqual(
                result["findings"][0]["matched_phrase"],
                "coding ninja passionate about synergies",
            )

    def test_missing_or_invalid_phrase_file_raises_clear_error(self):
        with self.assertRaises(TemplatePhraseDataError):
            load_overused_bullet_phrases(Path("/nonexistent/phrases.json"))

    def test_routes_pipeline_coordinator_and_dashboard_wiring(self):
        routes_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        async_src = (REPO_ROOT / "utils" / "async_pipeline.py").read_text(encoding="utf-8")
        coord_src = (REPO_ROOT / "agents" / "coordinator.py").read_text(encoding="utf-8")
        tpl_src = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")

        self.assertIn("detect_overused_template_bullets", routes_src)
        self.assertIn("template_phrase_audit=template_phrase_audit", routes_src)
        self.assertIn("detect_overused_template_bullets", async_src)
        self.assertIn("detect_overused_template_bullets", coord_src)
        self.assertEqual(tpl_src.count('id="templatePhraseAuditCard"'), 1)
        self.assertIn("templatePhraseFlaggedCountBadge", tpl_src)


if __name__ == "__main__":
    unittest.main()
