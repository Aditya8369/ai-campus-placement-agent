"""Tests for utils.report_section_selector."""

import unittest

from utils.report_section_selector import filter_report_sections


class TestReportSectionSelector(unittest.TestCase):
    """Unit tests for selecting optional report sections."""

    def test_essential_sections_are_always_kept_while_unselected_optional_excluded(self):
        full_report = {
            "ats_score": 85,
            "score_explanation": "Strong Python match.",
            "summary": "Solid backend profile.",
            "target_role": "Backend Engineer",
            "strengths": ["Python", "SQL"],
            "missing_skills": ["Kubernetes"],
            "interview_tips": ["Review system design."],
        }
        filtered = filter_report_sections(full_report, selected_optional_sections=["strengths"])
        self.assertEqual(filtered["ats_score"], 85)
        self.assertEqual(filtered["score_explanation"], "Strong Python match.")
        self.assertIn("strengths", filtered)
        self.assertNotIn("missing_skills", filtered)
        self.assertNotIn("interview_tips", filtered)
        self.assertEqual(filtered["included_optional_sections"], ["strengths"])


if __name__ == "__main__":
    unittest.main()
