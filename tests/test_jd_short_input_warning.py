"""Tests for utils.jd_short_input_warning."""

import unittest

from utils.jd_short_input_warning import JDLengthQualityReport, check_jd_length_reliability


class TestJDShortInputWarning(unittest.TestCase):
    """Unit tests for explaining when a job description is too short."""

    def test_one_line_jd_flags_short_input_and_requires_acknowledgement(self):
        rep = check_jd_length_reliability("Hiring Python Backend Engineer.")
        self.assertIsInstance(rep, JDLengthQualityReport)
        self.assertTrue(rep.is_too_short)
        self.assertTrue(rep.requires_acknowledgement)
        self.assertIn("4 words", rep.warning_message)

    def test_detailed_jd_passes_without_warning(self):
        detailed = " ".join(["word"] * 30)
        rep = check_jd_length_reliability(detailed)
        self.assertFalse(rep.is_too_short)
        self.assertFalse(rep.requires_acknowledgement)
        self.assertEqual(rep.warning_message, "")


if __name__ == "__main__":
    unittest.main()
