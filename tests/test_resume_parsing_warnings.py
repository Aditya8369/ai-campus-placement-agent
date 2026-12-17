"""Tests for utils.resume_parsing_warnings."""

import unittest

from utils.resume_parsing_warnings import format_resume_parsing_warnings


class TestResumeParsingWarnings(unittest.TestCase):
    """Unit tests for plain-language resume parsing warnings."""

    def test_formats_known_and_unknown_warning_codes_without_duplicates(self):
        warnings = format_resume_parsing_warnings(["scanned_pdf", "scanned_pdf", "unknown_code"])
        self.assertEqual(len(warnings), 2)
        self.assertIn("scanned images", warnings[0]["message"])
        self.assertIn("extracted cleanly", warnings[1]["message"])


if __name__ == "__main__":
    unittest.main()
