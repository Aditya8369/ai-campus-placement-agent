"""Tests for utils.page_extraction_report."""

import unittest

from utils.page_extraction_report import (
    ResumePageExtractionReport,
    build_page_extraction_report,
)


class TestPageExtractionReport(unittest.TestCase):
    """Unit tests for per-page resume extraction reporting."""

    def test_partial_page_failure_identifies_unparsed_pages_and_allows_continue(self):
        report = build_page_extraction_report(
            page_texts=["Page 1: Python, SQL", "", "Page 3: Experience"],
            page_errors={2: "Font encoding error"},
        )
        self.assertIsInstance(report, ResumePageExtractionReport)
        self.assertEqual(report.total_pages, 3)
        self.assertEqual(report.parsed_pages, [1, 3])
        self.assertEqual(report.unparsed_pages, [2])
        self.assertTrue(report.can_continue_with_partial)
        self.assertIn("Page(s) 2 of 3", report.warning_message)
        self.assertEqual(report.page_statuses[1].reason, "Font encoding error")

    def test_all_pages_parsed_returns_empty_warning(self):
        report = build_page_extraction_report(["Page 1 text", "Page 2 text"])
        self.assertEqual(report.parsed_pages, [1, 2])
        self.assertEqual(report.unparsed_pages, [])
        self.assertTrue(report.can_continue_with_partial)
        self.assertEqual(report.warning_message, "")

    def test_all_pages_unparsed_disables_partial_continue(self):
        report = build_page_extraction_report(["", None])
        self.assertEqual(report.parsed_pages, [])
        self.assertEqual(report.unparsed_pages, [1, 2])
        self.assertFalse(report.can_continue_with_partial)
        self.assertIn("None of the resume pages", report.warning_message)


if __name__ == "__main__":
    unittest.main()
