import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.offer_comparison_service import (
    OFFER_COMPARISON_DISCLAIMER,
    compare_offer_breakdowns,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestOfferComparisonBreakdown(unittest.TestCase):
    def test_separates_guaranteed_from_variable_and_onetime_totals_match(self):
        result = compare_offer_breakdowns(
            offers=[
                {
                    "company": "Northstar Labs",
                    "role": "SDE",
                    "location": "Bengaluru",
                    "fixed_pay": 1200000,
                    "variable_pay": 150000,
                    "joining_bonus": 100000,
                    "other_benefits": 50000,
                    "notice_or_bond_terms": "60 days notice, no bond",
                    "learning": 9,
                    "location_score": 8,
                    "brand": 7,
                    "growth": 9,
                },
                {
                    "company": "Bluepeak Systems",
                    "role": "Backend Engineer",
                    "location": "Hyderabad",
                    "fixed_pay": 1350000,
                    "variable_pay": 100000,
                    "joining_bonus": 0,
                    "other_benefits": 50000,
                    "notice_or_bond_terms": "90 days notice, 1-year bond",
                    "learning": 7,
                    "location_score": 7,
                    "brand": 8,
                    "growth": 7,
                },
                {
                    "company": "Cedarwood Tech",
                    "role": "Full-Stack",
                    "location": "Remote",
                    "fixed_pay": 1100000,
                    "variable_pay": 200000,
                    "joining_bonus": 150000,
                    "other_benefits": 25000,
                    "notice_or_bond_terms": "30 days notice",
                    "learning": 8,
                    "location_score": 9,
                    "brand": 6,
                    "growth": 8,
                },
            ],
            factor_weights={"learning": 40, "location": 20, "brand": 10, "growth": 30},
        )

        self.assertTrue(result["success"])
        self.assertEqual(len(result["offers"]), 3)
        self.assertEqual(result["disclaimer"], OFFER_COMPARISON_DISCLAIMER)
        self.assertIn("no tax", result["disclaimer"].lower())

        o1, o2, o3 = result["offers"]
        self.assertEqual(o1["guaranteed_pay"], 1200000.0)
        self.assertEqual(o1["variable_and_onetime_pay"], 250000.0)
        self.assertEqual(o1["total_entered_package"], 1500000.0)

        self.assertEqual(o2["guaranteed_pay"], 1350000.0)
        self.assertEqual(o2["variable_and_onetime_pay"], 100000.0)
        self.assertEqual(o2["total_entered_package"], 1500000.0)

        self.assertEqual(o3["total_entered_package"], 1475000.0)
        self.assertEqual(result["summary"]["highest_guaranteed_company"], "Bluepeak Systems")
        self.assertEqual(result["summary"]["highest_weighted_company"], "Northstar Labs")

    def test_missing_optional_fields_handled_without_errors(self):
        result = compare_offer_breakdowns(
            offers=[
                {"company": "Alpha Corp", "role": "SWE", "fixed_pay": 900000},
                {"company": "Beta Inc", "role": "Analyst", "fixed_pay": ""},
            ]
        )
        self.assertTrue(result["success"])
        a, b = result["offers"]
        self.assertEqual(a["guaranteed_pay"], 900000.0)
        self.assertEqual(a["variable_and_onetime_pay"], 0.0)
        self.assertEqual(a["total_entered_package"], 900000.0)
        self.assertEqual(a["location"], "Not specified")
        self.assertEqual(a["notice_or_bond_terms"], "Not specified")
        self.assertEqual(b["guaranteed_pay"], 0.0)
        self.assertEqual(b["weighted_score"], 5.0)

    def test_template_shows_disclaimer_next_to_results(self):
        html = (ROOT_DIR / "templates" / "offer_comparison.html").read_text(encoding="utf-8")
        self.assertIn('id="breakdownResultsWrapper"', html)
        self.assertIn('id="offerComparisonDisclaimer"', html)
        self.assertIn('id="breakdownComparisonTable"', html)
        self.assertIn("no tax", html.lower())


if __name__ == "__main__":
    unittest.main()
