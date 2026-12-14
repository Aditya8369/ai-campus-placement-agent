"""Tests for utils.image_only_pdf_detector."""

import unittest

from utils.image_only_pdf_detector import (
    ImageOnlyPDFReport,
    inspect_pdf_pages_for_text,
)


class TestImageOnlyPDFDetector(unittest.TestCase):
    """Unit tests for detecting image-only PDFs and providing guidance."""

    def test_all_empty_pages_detected_as_image_only(self):
        report = inspect_pdf_pages_for_text(["", "   \n  "])
        self.assertIsInstance(report, ImageOnlyPDFReport)
        self.assertTrue(report.is_image_only)
        self.assertFalse(report.is_partially_scanned)
        self.assertEqual(report.total_pages, 2)
        self.assertEqual(report.empty_pages, [1, 2])
        self.assertIn("Scanned or Image-Only PDF", report.warning_title)
        self.assertTrue(len(report.instructions) >= 2)

    def test_partial_scanned_pages_flagged_without_marking_fully_image_only(self):
        report = inspect_pdf_pages_for_text(
            ["Experienced Python and SQL developer with Flask projects.", "   "]
        )
        self.assertFalse(report.is_image_only)
        self.assertTrue(report.is_partially_scanned)
        self.assertEqual(report.readable_pages, [1])
        self.assertEqual(report.empty_pages, [2])
        self.assertIn("Page(s) 2", report.warning_message)

    def test_all_readable_pages_return_no_warning(self):
        report = inspect_pdf_pages_for_text(
            [
                "Education: B.Tech Computer Science, CGPA 8.9",
                "Skills: Python, Docker, Kubernetes, PostgreSQL",
            ]
        )
        self.assertFalse(report.is_image_only)
        self.assertFalse(report.is_partially_scanned)
        self.assertEqual(report.readable_pages, [1, 2])
        self.assertEqual(report.empty_pages, [])
        self.assertEqual(report.warning_message, "")

    def test_zero_pages_handled_gracefully(self):
        report = inspect_pdf_pages_for_text([])
        self.assertTrue(report.is_image_only)
        self.assertEqual(report.total_pages, 0)
        self.assertEqual(report.to_dict()["total_pages"], 0)


if __name__ == "__main__":
    unittest.main()
