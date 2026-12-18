"""Tests for utils.company_review_date_validator."""

import unittest

from utils.company_review_date_validator import (
    ReviewDateValidationResult,
    validate_company_review_date,
)


class TestCompanyReviewDateValidator(unittest.TestCase):
    """Unit tests for company-guide review date validation."""

    def test_valid_iso_date_passes(self):
        res = validate_company_review_date("2026-11-15", entry_ref="companies/acme.json")
        self.assertIsInstance(res, ReviewDateValidationResult)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.status, "valid")
        self.assertEqual(res.normalized_date, "2026-11-15")

    def test_missing_date_is_marked_unknown_without_fabrication(self):
        res = validate_company_review_date(None)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.status, "unknown")
        self.assertIsNone(res.normalized_date)

    def test_impossible_calendar_date_and_bad_format_are_rejected(self):
        bad_cal = validate_company_review_date("2026-02-30", entry_ref="companies/x.json")
        self.assertFalse(bad_cal.is_valid)
        self.assertEqual(bad_cal.status, "invalid")
        self.assertIn("companies/x.json", bad_cal.error_message)

        bad_fmt = validate_company_review_date("15/11/2026", entry_ref="companies/y.json")
        self.assertFalse(bad_fmt.is_valid)
        self.assertIn("YYYY-MM-DD", bad_fmt.error_message)

    def test_future_date_is_rejected(self):
        res = validate_company_review_date("2099-01-01", entry_ref="companies/z.json")
        self.assertFalse(res.is_valid)
        self.assertIn("future", res.error_message.lower())


if __name__ == "__main__":
    unittest.main()
