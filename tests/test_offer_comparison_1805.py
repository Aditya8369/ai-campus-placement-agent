import os
import unittest

from utils.offer_comparison_service import (
    OFFER_COMPARISON_DISCLAIMER,
    compare_offer_breakdowns,
)


class OfferComparisonIssue1805Tests(unittest.TestCase):
    def test_normalised_yearly_table_and_bond_risk_highlighting(self):
        result = compare_offer_breakdowns(
            [
                {
                    "company": "Alpha Corp",
                    "role": "Backend Engineer",
                    "location": "Bengaluru",
                    "fixed_pay": 1000000,
                    "variable_pay": 100000,
                    "bonus": 200000,
                    "bond_months": 24,
                    "bond_penalty": 300000,
                    "notice_terms": "90 days notice",
                },
                {
                    "company": "Beta Labs",
                    "role": "Product Engineer",
                    "location": "Hyderabad",
                    "fixed_pay": 1100000,
                    "variable_pay": 50000,
                    "bonus": 0,
                    "bond_months": 0,
                    "bond_penalty": 0,
                    "notice_terms": "60 days notice, no bond",
                },
            ]
        )

        self.assertTrue(result["success"])
        alpha, beta = result["offers"]

        # Alpha has a 24-month (2-year) bond, so 200k bonus normalises to 100k/year
        self.assertEqual(alpha["bonus"], 200000.0)
        self.assertEqual(alpha["normalised_yearly_bonus"], 100000.0)
        self.assertEqual(alpha["normalised_yearly_guaranteed"], 1000000.0)
        self.assertEqual(alpha["normalised_yearly_total"], 1200000.0)
        self.assertEqual(alpha["bond_months"], 24)
        self.assertEqual(alpha["bond_penalty"], 300000.0)
        self.assertEqual(alpha["notice_terms"], "90 days notice")
        self.assertTrue(alpha["bond_risk_flag"])
        self.assertEqual(alpha["bond_risk_level"], "high")
        self.assertEqual(alpha["penalty_to_fixed_pct"], 30.0)

        # Beta has zero bonus and no bond
        self.assertEqual(beta["bonus"], 0.0)
        self.assertEqual(beta["normalised_yearly_bonus"], 0.0)
        self.assertEqual(beta["normalised_yearly_total"], 1150000.0)
        self.assertFalse(beta["bond_risk_flag"])
        self.assertEqual(beta["bond_risk_level"], "none")

        # Comparison table & estimate disclaimer checks
        keys = [row["key"] for row in result["comparison_table"]]
        for expected_key in (
            "location",
            "normalised_yearly_guaranteed",
            "variable_pay",
            "normalised_yearly_bonus",
            "normalised_yearly_total",
            "bond_months",
            "bond_penalty",
            "bond_risk_level",
            "notice_terms",
        ):
            self.assertIn(expected_key, keys)

        self.assertTrue(result["summary"]["has_bond_risk_offers"])
        self.assertEqual(result["summary"]["bond_risk_companies"], ["Alpha Corp"])
        self.assertTrue(result["summary"]["is_estimate"])
        self.assertIn("estimates", result["disclaimer"].lower())
        self.assertIn("not tax or legal advice", result["disclaimer"].lower())
        self.assertIn("no tax", OFFER_COMPARISON_DISCLAIMER.lower())

    def test_zero_bonus_and_zero_fixed_pay_edge_cases(self):
        result = compare_offer_breakdowns(
            [
                {
                    "company": "Zero Bonus Co",
                    "role": "Analyst",
                    "fixed_pay": 600000,
                    "variable_pay": 0,
                    "bonus": 0,
                    "bond_months": 6,
                    "bond_penalty": 20000,
                    "location": "Pune",
                    "notice_terms": "30 days",
                },
                {
                    "company": "Penalty Only Edge",
                    "role": "Intern-to-Hire",
                    "fixed_pay": 0,
                    "variable_pay": 0,
                    "bonus": "",
                    "bond_months": -5,
                    "bond_penalty": 50000,
                    "location": "",
                    "notice_terms": "",
                },
            ]
        )

        first, second = result["offers"]
        self.assertEqual(first["bonus"], 0.0)
        self.assertEqual(first["normalised_yearly_bonus"], 0.0)
        self.assertEqual(first["normalised_yearly_total"], 600000.0)
        self.assertEqual(first["bond_risk_level"], "low")
        self.assertTrue(first["bond_risk_flag"])

        self.assertEqual(second["bonus"], 0.0)
        self.assertEqual(second["bond_months"], 0)
        self.assertEqual(second["bond_penalty"], 50000.0)
        self.assertEqual(second["penalty_to_fixed_pct"], 0.0)
        self.assertEqual(second["bond_risk_level"], "high")
        self.assertEqual(second["location"], "Not specified")
        self.assertEqual(second["notice_terms"], "Not specified")

    def test_text_only_bond_mention_flagged_and_no_bond_text_ignored(self):
        result = compare_offer_breakdowns(
            [
                {
                    "company": "Text Bond Co",
                    "role": "QA",
                    "fixed_pay": 500000,
                    "notice_terms": "2 year service bond applies",
                },
                {
                    "company": "Clear Co",
                    "role": "QA",
                    "fixed_pay": 500000,
                    "notice_terms": "60 days notice, no bond",
                },
            ]
        )
        text_bond, clear = result["offers"]
        self.assertTrue(text_bond["bond_risk_flag"])
        self.assertEqual(text_bond["bond_risk_level"], "moderate")
        self.assertFalse(clear["bond_risk_flag"])
        self.assertEqual(clear["bond_risk_level"], "none")

    def test_template_contains_inputs_bond_highlight_and_estimate_disclaimer(self):
        tpl_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "templates",
            "offer_comparison.html",
        )
        with open(tpl_path, "r", encoding="utf-8") as fh:
            html = fh.read()

        for marker in (
            "bd-fixed",
            "bd-variable",
            "bd-joining",
            "bd-bond-months",
            "bd-bond-penalty",
            "bd-location",
            "bd-notice",
            "Normalised Yearly Package (Est.)",
            "Bond Risk Highlight",
            "Estimates only",
            "not tax or legal advice",
        ):
            self.assertIn(marker, html)


if __name__ == "__main__":
    unittest.main()
