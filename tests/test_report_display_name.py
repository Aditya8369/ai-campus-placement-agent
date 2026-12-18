"""Tests for utils.report_display_name."""

import unittest

from utils.report_display_name import apply_preferred_name_to_report, resolve_report_heading_name


class TestReportDisplayName(unittest.TestCase):
    """Unit tests for preferred name in report headings."""

    def test_preferred_name_overrides_heading_without_mutating_source_name(self):
        original = {"candidate_name": "Legal Name", "ats_score": 82}
        exported = apply_preferred_name_to_report(original, preferred_name="Alex")
        self.assertEqual(exported["report_heading_name"], "Alex")
        self.assertEqual(exported["candidate_name"], "Legal Name")
        self.assertEqual(original["candidate_name"], "Legal Name")

    def test_falls_back_to_extracted_name_or_candidate(self):
        self.assertEqual(resolve_report_heading_name("Sam", ""), "Sam")
        self.assertEqual(resolve_report_heading_name("", ""), "Candidate")


if __name__ == "__main__":
    unittest.main()
