"""Tests for utils.incomplete_resume_disclosure."""

import unittest

from utils.incomplete_resume_disclosure import (
    IncompleteScoreDisclosure,
    attach_disclosure_to_score_payload,
    build_incomplete_resume_disclosure,
    detect_missing_resume_sections,
    format_disclosure_banner_text,
)


COMPLETE_RESUME = """
Contact: student@example.com | +91-9876543210 | github.com/student
Education: B.Tech in Computer Science, ABC University, CGPA 8.7
Skills: Python, SQL, Flask, Docker, Git, React, TypeScript, REST APIs
Projects: Built an AI Campus Placement Agent using Python and Flask to evaluate resumes
and track job applications with automated unit tests and CI workflows.
Experience: Software Engineering Intern at TechCorp, developed backend endpoints,
optimized database queries, wrote integration tests, documented API contracts,
and collaborated with a cross-functional team of five engineers on production releases.
Achievements: Won first place in the annual campus hackathon and mentored junior students.
"""


class TestIncompleteResumeDisclosure(unittest.TestCase):
    """Unit tests for incomplete resume text score disclosures."""

    def test_complete_resume_has_high_confidence_and_no_disclosure_warning(self):
        disclosure = build_incomplete_resume_disclosure(COMPLETE_RESUME)
        self.assertIsInstance(disclosure, IncompleteScoreDisclosure)
        self.assertFalse(disclosure.is_incomplete)
        self.assertEqual(disclosure.confidence_level, "high")
        self.assertEqual(disclosure.missing_sections, [])
        self.assertEqual(disclosure.reasons, [])

    def test_empty_resume_returns_low_confidence_with_clear_reason(self):
        disclosure = build_incomplete_resume_disclosure("")
        self.assertTrue(disclosure.is_incomplete)
        self.assertEqual(disclosure.confidence_level, "low")
        self.assertIn("No readable text", disclosure.reasons[0])
        self.assertEqual(len(disclosure.missing_sections), 5)

    def test_unreadable_pages_are_reported_in_sorted_order(self):
        disclosure = build_incomplete_resume_disclosure(
            COMPLETE_RESUME,
            unreadable_pages=[3, 2, 2],
        )
        self.assertTrue(disclosure.is_incomplete)
        self.assertEqual(disclosure.unreadable_pages, [2, 3])
        self.assertEqual(disclosure.confidence_level, "low")
        self.assertTrue(any("Pages 2, 3" in r for r in disclosure.reasons))

    def test_truncated_extraction_triggers_low_confidence(self):
        disclosure = build_incomplete_resume_disclosure(
            COMPLETE_RESUME,
            extraction_truncated=True,
        )
        self.assertTrue(disclosure.is_incomplete)
        self.assertEqual(disclosure.confidence_level, "low")
        self.assertTrue(any("truncated" in r.lower() for r in disclosure.reasons))

    def test_detect_missing_resume_sections_identifies_absent_sections(self):
        partial = "Email: user@example.com\nSkills: Python, SQL"
        missing = detect_missing_resume_sections(partial)
        self.assertEqual(missing, ["education", "projects", "experience"])

    def test_attach_disclosure_to_score_payload_preserves_original_fields(self):
        payload = {"readiness_score": 64, "role": "Backend Engineer"}
        updated = attach_disclosure_to_score_payload(payload, "Skills: Python")
        self.assertEqual(updated["readiness_score"], 64)
        self.assertEqual(updated["role"], "Backend Engineer")
        self.assertIn("incomplete_text_disclosure", updated)
        self.assertTrue(updated["incomplete_text_disclosure"]["is_incomplete"])

    def test_format_disclosure_banner_text_includes_reasons_and_next_step(self):
        disclosure = build_incomplete_resume_disclosure("Skills: Python", unreadable_pages=[2])
        banner = format_disclosure_banner_text(disclosure)
        self.assertIn("Pages 2", banner)
        self.assertIn("Next step:", banner)

    def test_format_disclosure_banner_text_for_complete_resume(self):
        disclosure = build_incomplete_resume_disclosure(COMPLETE_RESUME)
        banner = format_disclosure_banner_text(disclosure)
        self.assertEqual(banner, "Readiness score is based on complete extracted resume text.")

    def test_to_dict_contains_expected_keys(self):
        disclosure = build_incomplete_resume_disclosure("Short text")
        data = disclosure.to_dict()
        self.assertEqual(
            set(data.keys()),
            {
                "is_incomplete",
                "confidence_level",
                "headline",
                "missing_sections",
                "unreadable_pages",
                "reasons",
                "recommendations",
            },
        )

    def test_estimate_text_completeness_ratio_for_complete_and_empty(self):
        from utils.incomplete_resume_disclosure import estimate_text_completeness_ratio

        self.assertEqual(estimate_text_completeness_ratio(""), 0.0)
        self.assertEqual(estimate_text_completeness_ratio(COMPLETE_RESUME), 1.0)
        partial_ratio = estimate_text_completeness_ratio(
            COMPLETE_RESUME, unreadable_pages=[2], total_pages=2
        )
        self.assertLess(partial_ratio, 1.0)
        self.assertGreater(partial_ratio, 0.5)

    def test_summarize_missing_content_for_ui_flags_incomplete(self):
        from utils.incomplete_resume_disclosure import summarize_missing_content_for_ui

        disclosure = build_incomplete_resume_disclosure("Skills: Python", unreadable_pages=[1])
        summary = summarize_missing_content_for_ui(disclosure)
        self.assertTrue(summary["show_warning"])
        self.assertEqual(summary["confidence"], "low")
        self.assertEqual(summary["unreadable_pages_count"], 1)
        self.assertGreaterEqual(summary["missing_sections_count"], 3)

    def test_medium_confidence_when_single_unreadable_page(self):
        disclosure = build_incomplete_resume_disclosure(
            COMPLETE_RESUME,
            unreadable_pages=[2],
        )
        self.assertTrue(disclosure.is_incomplete)
        self.assertEqual(disclosure.confidence_level, "medium")
        self.assertEqual(disclosure.unreadable_pages, [2])


if __name__ == "__main__":
    unittest.main()
