"""Tests for utils.partial_ai_response_handler."""

import unittest

from utils.partial_ai_response_handler import (
    PartialAIResponseResult,
    merge_partial_with_fallback,
    normalize_partial_ai_response,
)


class TestPartialAIResponseHandler(unittest.TestCase):
    """Unit tests for handling incomplete AI responses without dropping valid sections."""

    def test_complete_response_marks_all_sections_available(self):
        raw = {
            "ats_score": 82,
            "summary": "Solid backend resume.",
            "strengths": ["Python", "SQL"],
            "missing_skills": ["Kubernetes"],
            "recommendations": ["Add measurable impact to project bullets."],
            "section_feedback": {"skills": "Well organized."},
        }
        result = normalize_partial_ai_response(raw)
        self.assertIsInstance(result, PartialAIResponseResult)
        self.assertFalse(result.is_partial)
        self.assertTrue(result.is_usable)
        self.assertEqual(result.unavailable_sections, [])
        self.assertEqual(len(result.available_sections), 6)

    def test_partial_response_retains_valid_sections_and_flags_missing(self):
        raw = {
            "ats_score": 76,
            "summary": "Good Python experience.",
            "strengths": ["Python", "  Flask  "],
        }
        result = normalize_partial_ai_response(raw)
        self.assertTrue(result.is_partial)
        self.assertTrue(result.is_usable)
        self.assertEqual(result.available_sections, ["ats_score", "summary", "strengths"])
        self.assertEqual(
            result.unavailable_sections,
            ["missing_skills", "recommendations", "section_feedback"],
        )
        self.assertEqual(result.data["strengths"], ["Python", "Flask"])
        self.assertEqual(result.data["missing_skills"], [])
        self.assertIn("missing_skills", result.notice)

    def test_invalid_ats_score_is_marked_unavailable_without_dropping_summary(self):
        raw = {
            "ats_score": 150,
            "summary": "Strong project portfolio.",
        }
        result = normalize_partial_ai_response(raw)
        self.assertTrue(result.is_partial)
        self.assertTrue(result.is_usable)
        self.assertIn("ats_score", result.unavailable_sections)
        self.assertIsNone(result.data["ats_score"])
        self.assertEqual(result.data["summary"], "Strong project portfolio.")

    def test_boolean_ats_score_is_rejected(self):
        raw = {"ats_score": True, "summary": "Valid summary."}
        result = normalize_partial_ai_response(raw)
        self.assertIn("ats_score", result.unavailable_sections)
        self.assertIn("summary", result.available_sections)

    def test_empty_or_none_response_is_not_usable(self):
        result = normalize_partial_ai_response(None)
        self.assertFalse(result.is_usable)
        self.assertFalse(result.is_partial)
        self.assertEqual(result.available_sections, [])
        self.assertIn("did not contain any usable", result.notice)

    def test_merge_partial_with_fallback_fills_missing_sections(self):
        partial = normalize_partial_ai_response({"ats_score": 79, "summary": "Good fit."})
        merged = merge_partial_with_fallback(
            partial,
            {
                "strengths": ["Git"],
                "missing_skills": ["Docker"],
                "recommendations": ["Add unit tests."],
                "section_feedback": {"projects": "Clear"},
            },
        )
        self.assertFalse(merged.is_partial)
        self.assertEqual(merged.unavailable_sections, [])
        self.assertEqual(merged.data["missing_skills"], ["Docker"])

    def test_to_dict_serializes_statuses(self):
        result = normalize_partial_ai_response({"ats_score": 85})
        payload = result.to_dict()
        self.assertTrue(payload["is_partial"])
        self.assertEqual(len(payload["section_statuses"]), 6)

    def test_summarize_section_availability_calculates_percentage(self):
        from utils.partial_ai_response_handler import summarize_section_availability

        result = normalize_partial_ai_response({"ats_score": 80, "summary": "Good", "strengths": ["Python"]})
        summary = summarize_section_availability(result)
        self.assertEqual(summary["available_count"], 3)
        self.assertEqual(summary["unavailable_count"], 3)
        self.assertEqual(summary["completeness_percent"], 50.0)
        self.assertTrue(summary["is_partial"])

    def test_empty_list_section_is_marked_unavailable(self):
        result = normalize_partial_ai_response({"summary": "Valid", "strengths": ["   ", ""]})
        self.assertIn("strengths", result.unavailable_sections)
        self.assertIn("summary", result.available_sections)


if __name__ == "__main__":
    unittest.main()
