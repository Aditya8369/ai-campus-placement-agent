"""Tests for utils.jd_length_guard."""

import unittest

from utils.jd_length_guard import JDLengthGuardResult, enforce_jd_length_limit


class TestJDLengthGuard(unittest.TestCase):
    """Unit tests for preventing silent job-description truncation."""

    def test_within_limit_is_not_truncated(self):
        res = enforce_jd_length_limit("Python Backend Engineer", max_length=500)
        self.assertIsInstance(res, JDLengthGuardResult)
        self.assertFalse(res.was_truncated)
        self.assertEqual(res.omitted_chars, 0)
        self.assertEqual(res.notice_message, "")

    def test_over_limit_reports_exact_omitted_characters(self):
        long_jd = "x" * 250
        res = enforce_jd_length_limit(long_jd, max_length=200)
        self.assertTrue(res.was_truncated)
        self.assertEqual(len(res.text), 200)
        self.assertEqual(res.omitted_chars, 50)
        self.assertIn("50 trailing characters", res.notice_message)


if __name__ == "__main__":
    unittest.main()
