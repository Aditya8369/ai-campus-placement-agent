"""
Unit tests for the Shareable Chat Summary service and UI:
- Summary matches on-screen score, top strengths, and top 3 fixes
- Contact details and resume text are excluded by default
- Student name is opt-in only
- Dashboard route and copy confirmation UI are wired
"""

import os
import unittest

from utils.chat_summary_service import build_chat_summary, strip_contact_details

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestChatSummaryService(unittest.TestCase):
    def _sample_record(self):
        return {
            "id": "an-123",
            "company_name": "Acme Corp",
            "resume_text": "Priya Sharma priya@example.com +91 9876543210 https://linkedin.com/in/priya",
            "results": {
                "resume_analysis": {
                    "ats_score": 82,
                    "strengths": [
                        "Strong Python & FastAPI backend projects",
                        "Quantified latency reduction of 40%",
                        "Clean single-column layout",
                        "Extra 4th strength not shown",
                    ],
                    "weaknesses": [
                        "Missing Kubernetes deployment experience",
                        "Add metrics to internship bullet (contact test@evil.com)",
                    ],
                    "formatting_suggestions": [
                        "Keep resume to 1 page",
                        "Extra suggestion",
                    ],
                },
                "job_match": {
                    "match_score": 76,
                    "missing_skills": ["Kubernetes", "Redis"],
                },
            },
        }

    def test_summary_matches_on_screen_results_and_excludes_contacts_by_default(self):
        res = build_chat_summary(self._sample_record())
        text = res["summary_text"]

        self.assertEqual(res["ats_score"], 82)
        self.assertFalse(res["includes_name"])
        self.assertTrue(res["excludes_contact_and_resume"])
        self.assertIn("Score: 82/100 | Job Match: 76%", text)
        self.assertIn("Strong Python & FastAPI backend projects", text)
        self.assertEqual(len(res["top_fixes"]), 3)
        self.assertIn("Missing Kubernetes deployment experience", text)
        self.assertIn("Keep resume to 1 page", text)

        # No contact details or raw resume text leak into summary
        self.assertNotIn("priya@example.com", text)
        self.assertNotIn("9876543210", text)
        self.assertNotIn("linkedin.com/in/priya", text)
        self.assertNotIn("test@evil.com", text)
        self.assertNotIn("Student:", text)

    def test_optional_student_name_included_only_when_provided(self):
        res = build_chat_summary(self._sample_record(), student_name="Priya Sharma")
        self.assertTrue(res["includes_name"])
        self.assertIn("Student: Priya Sharma", res["summary_text"])

    def test_strip_contact_details_redacts_emails_phones_urls(self):
        cleaned = strip_contact_details("Reach me at a@b.com or +1 555-123-4567 or https://github.com/u")
        self.assertNotIn("a@b.com", cleaned)
        self.assertNotIn("555-123-4567", cleaned)
        self.assertNotIn("github.com", cleaned)

    def test_dashboard_and_route_wiring_exist(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("build_chat_summary", analysis_src)
        self.assertIn("/api/analysis/<analysis_id>/chat-summary", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        for token in (
            "btnOpenChatSummaryModal",
            "chatSummaryModal",
            "chatSummaryIncludeName",
            "btnCopyChatSummary",
            "chatSummaryCopiedConfirm",
        ):
            self.assertIn(token, dash_html)


if __name__ == "__main__":
    unittest.main()
