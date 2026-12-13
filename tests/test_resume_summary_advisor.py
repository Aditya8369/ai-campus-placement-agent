"""
Unit tests for Grounded Resume Summary Advisor:
- Critiques existing summary for length, specificity, and role relevance
- Warns about cliches (e.g. hard-working, team player) with concrete replacements
- Generates 3 alternative summaries using only facts from the resume + target role
- Stays within configurable max_words / max_chars limits
- Resumes without a summary receive a suggestion to add one
"""

import os
import sys
import types
import unittest

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.resume_summary_advisor import analyze_resume_summary

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestResumeSummaryAdvisor(unittest.TestCase):
    def test_critiques_summary_and_flags_cliches_with_replacements(self):
        resume = (
            "SUMMARY\n"
            "I am a hard-working team player looking for a job.\n\n"
            "SKILLS\n"
            "Python, FastAPI, PostgreSQL\n\n"
            "PROJECTS\n"
            "Built a placement tracker API reducing query latency by 40%.\n"
        )
        res = analyze_resume_summary(resume, target_role="Backend Engineer")

        self.assertTrue(res["has_summary"])
        self.assertEqual(res["critique"]["length_status"], "too_short")
        self.assertEqual(res["critique"]["specificity_status"], "needs_work")
        self.assertEqual(res["critique"]["relevance_status"], "needs_work")

        cliche_names = {c["cliche"] for c in res["cliche_warnings"]}
        self.assertIn("hard-working", cliche_names)
        self.assertIn("team player", cliche_names)
        for cw in res["cliche_warnings"]:
            self.assertTrue(cw["replacement"])

    def test_generated_alternatives_use_only_resume_facts_and_respect_length(self):
        resume = (
            "SUMMARY\n"
            "Backend Engineer with Python experience.\n\n"
            "SKILLS\n"
            "Python, Flask, SQL\n\n"
            "PROJECTS\n"
            "Built REST API serving 250+ students and cutting latency by 35%.\n"
        )
        res = analyze_resume_summary(
            resume,
            target_role="Backend Engineer",
            max_words=22,
            max_chars=150,
        )

        self.assertEqual(len(res["alternatives"]), 3)
        for alt in res["alternatives"]:
            text = alt["text"]
            self.assertLessEqual(len(text.split()), 22)
            self.assertLessEqual(len(text), 150)
            # Must not hallucinate skills absent from the resume
            for absent_skill in ("Rust", "Kubernetes", "TensorFlow", "Angular"):
                self.assertNotIn(absent_skill, text)

        combined = " ".join(a["text"] for a in res["alternatives"])
        self.assertIn("Python", combined)
        self.assertIn("Backend Engineer", combined)

    def test_resume_without_summary_receives_suggestion_to_add_one(self):
        no_summary_resume = (
            "SKILLS\n"
            "Java, SQL, React\n\n"
            "EXPERIENCE\n"
            "Intern at Acme Corp building React dashboards.\n"
        )
        res = analyze_resume_summary(no_summary_resume, target_role="Software Developer")
        self.assertFalse(res["has_summary"])
        self.assertIsNone(res["critique"])
        self.assertIn("no summary", res["missing_summary_suggestion"].lower())
        self.assertEqual(len(res["alternatives"]), 3)

    def test_route_and_dashboard_template_wired(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("analyze_resume_summary", analysis_src)
        self.assertIn("/api/resume/summary-advisor", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        for token in (
            "resumeSummaryAdvisorCard",
            "missingSummarySuggestion",
            "summaryClicheWarnings",
            "summaryAlternativesList",
        ):
            self.assertIn(token, dash_html)


if __name__ == "__main__":
    unittest.main()
