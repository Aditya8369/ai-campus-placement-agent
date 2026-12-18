"""Tests for utils.extracted_text_preview."""

import unittest

from utils.extracted_text_preview import build_extracted_text_preview


class TestExtractedTextPreview(unittest.TestCase):
    """Unit tests for showing extracted resume text before analysis."""

    def test_preview_reports_counts_and_truncates_long_text(self):
        short = build_extracted_text_preview("Python SQL Flask")
        self.assertEqual(short["word_count"], 3)
        self.assertFalse(short["is_truncated"])

        long_text = "word " * 400
        long_prev = build_extracted_text_preview(long_text, max_preview_chars=100)
        self.assertTrue(long_prev["is_truncated"])
        self.assertTrue(long_prev["preview_text"].endswith("..."))


if __name__ == "__main__":
    unittest.main()
