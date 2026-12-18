"""Tests for utils.currency_salary_formatter."""

import unittest

from utils.currency_salary_formatter import format_salary, parse_salary_input


class TestCurrencySalaryFormatter(unittest.TestCase):
    """Unit tests for consistent currency-aware salary formatting."""

    def test_inr_uses_indian_grouping_and_symbol_with_code(self):
        self.assertEqual(format_salary(1250000, "INR"), "₹12,50,000 INR")
        self.assertEqual(format_salary(95000, "INR"), "₹95,000 INR")

    def test_usd_and_eur_use_standard_three_digit_grouping(self):
        self.assertEqual(format_salary(120000, "USD"), "$120,000 USD")
        self.assertEqual(format_salary(85000.5, "EUR", decimals=2), "€85,000.50 EUR")

    def test_parse_salary_input_round_trips_formatted_values(self):
        formatted = format_salary(1500000, "INR")
        self.assertEqual(parse_salary_input(formatted), 1500000.0)
        self.assertEqual(parse_salary_input("$120,000 USD"), 120000.0)

    def test_parse_salary_input_rejects_invalid_text(self):
        with self.assertRaises(ValueError):
            parse_salary_input("not a number")


if __name__ == "__main__":
    unittest.main()
