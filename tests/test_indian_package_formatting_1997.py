import math
import unittest
from pathlib import Path

from utils.analysis_export_service import (
    build_analysis_export_payload,
    export_analysis_to_markdown,
)
from utils.ctc_breakdown_engine import compute_new_regime_income_tax
from utils.ctc_calculator_service import format_inr_currency
from utils.formatters import (
    format_indian_number,
    format_inr,
    format_lpa,
    format_package,
    format_package_range,
)
from utils.offer_comparison_service import compare_offer_breakdowns
from utils.offer_matrix_engine import compare_job_offers as compare_offer_matrix_report


REPO_ROOT = Path(__file__).resolve().parent.parent


class IndianPackageFormatting1997Tests(unittest.TestCase):
    def test_format_package_handles_standard_zero_small_large_and_edge_cases(self):
        # Standard placement package amounts
        self.assertEqual(format_package(1200000), "₹12,00,000 (12 LPA)")
        self.assertEqual(format_package(1250000), "₹12,50,000 (12.5 LPA)")
        self.assertEqual(format_package("1200000"), "₹12,00,000 (12 LPA)")
        self.assertEqual(format_package("₹12,00,000"), "₹12,00,000 (12 LPA)")
        self.assertEqual(format_package("12 LPA"), "₹12,00,000 (12 LPA)")
        self.assertEqual(format_package(12, assume_lpa=True), "₹12,00,000 (12 LPA)")

        # Zero handling
        self.assertEqual(format_package(0), "₹0 (0 LPA)")
        self.assertEqual(format_package(0.0), "₹0 (0 LPA)")
        self.assertEqual(format_package("0"), "₹0 (0 LPA)")
        self.assertEqual(format_package(0, include_lpa=False), "₹0")
        self.assertEqual(format_package(0, include_inr=False), "0 LPA")

        # Small values
        self.assertEqual(format_package(500), "₹500 (0.005 LPA)")
        self.assertEqual(format_package(50000), "₹50,000 (0.5 LPA)")
        self.assertEqual(format_package(999, include_lpa=False), "₹999")
        self.assertEqual(format_package(1000, include_lpa=False), "₹1,000")

        # Large values (multi-crore)
        self.assertEqual(format_package(10000000), "₹1,00,00,000 (100 LPA)")
        self.assertEqual(format_package(150000000), "₹15,00,00,000 (1,500 LPA)")
        self.assertEqual(format_package("1.5 Cr"), "₹1,50,00,000 (150 LPA)")

        # Negative, None, blank, non-finite edge cases
        self.assertEqual(format_package(-1200000), "-₹12,00,000 (-12 LPA)")
        self.assertEqual(format_package(None, default="N/A"), "N/A")
        self.assertEqual(format_package("", default="N/A"), "N/A")
        self.assertEqual(format_package(float("nan"), default="N/A"), "N/A")
        self.assertEqual(format_package(float("inf"), default="N/A"), "N/A")
        self.assertEqual(format_package(True, default="N/A"), "N/A")

        # Legacy helpers remain consistent
        self.assertEqual(format_indian_number(1200000), "12,00,000")
        self.assertEqual(format_inr(1200000, symbol=True), "₹12,00,000")
        self.assertEqual(format_lpa(1200000), "12 LPA")

    def test_format_package_range_formats_numeric_ranges_and_preserves_lpa_strings(self):
        self.assertEqual(format_package_range(1200000), "₹12,00,000 (12 LPA)")
        self.assertEqual(
            format_package_range("1200000 - 1800000"),
            "₹12,00,000 – ₹18,00,000 (12 – 18 LPA)",
        )
        self.assertEqual(format_package_range("25 - 45 LPA"), "25 - 45 LPA")
        self.assertEqual(format_package_range("", default="N/A"), "N/A")

    def test_ctc_and_offer_engines_use_indian_grouping_and_lpa(self):
        self.assertEqual(format_inr_currency(1200000), "₹12,00,000")
        self.assertEqual(format_inr_currency(0), "₹0")
        self.assertEqual(format_inr_currency(-5000), "-₹5,000")

        tax_report = compute_new_regime_income_tax(2400000)
        slabs = [s["slab_label"] for s in tax_report["slabs"]]
        self.assertTrue(any("₹12,00,000" in s for s in slabs), msg=f"Slabs were: {slabs}")
        self.assertFalse(any("1,200,000" in s for s in slabs))

        offer_cmp = compare_offer_breakdowns(
            [
                {
                    "company": "FinTech A",
                    "role": "SDE-1",
                    "fixed_pay": 1200000,
                    "variable_pay": 100000,
                    "bonus": 200000,
                    "bond_months": 0,
                    "bond_penalty": 0,
                },
                {
                    "company": "Startup B",
                    "role": "Backend",
                    "fixed_pay": 1800000,
                    "variable_pay": 0,
                    "bonus": 0,
                    "bond_months": 12,
                    "bond_penalty": 300000,
                },
            ]
        )
        offers = offer_cmp["offers"]
        self.assertEqual(offers[0]["fixed_pay_formatted"], "₹12,00,000 (12 LPA)")
        self.assertEqual(offers[0]["normalised_yearly_total_formatted"], "₹15,00,000 (15 LPA)")
        self.assertEqual(offers[0]["bond_penalty_formatted"], "₹0")
        self.assertEqual(offers[1]["bond_penalty_formatted"], "₹3,00,000")

    def test_reports_and_templates_wire_package_helpers(self):
        matrix_report = compare_offer_matrix_report(
            {
                "offers": [
                    {
                        "company_name": "Alpha",
                        "role_title": "SDE",
                        "base_lpa": 18.0,
                        "total_ctc_lpa": 24.0,
                        "growth_rating": 8.0,
                        "tech_stack_rating": 8.5,
                        "location_rating": 8.0,
                        "bond_months": 0,
                        "bond_penalty_lpa": 0,
                    },
                    {
                        "company_name": "Beta",
                        "role_title": "SDE",
                        "base_lpa": 12.0,
                        "total_ctc_lpa": 15.0,
                        "growth_rating": 7.5,
                        "tech_stack_rating": 7.5,
                        "location_rating": 8.0,
                        "bond_months": 0,
                        "bond_penalty_lpa": 0,
                    },
                ]
            }
        )
        md = matrix_report["markdown_export"]
        self.assertIn("₹18,00,000 (18 LPA)", md)
        self.assertIn("₹24,00,000 (24 LPA)", md)

        sample_record = {
            "id": "ana-pkg-1997",
            "company_name": "TestCorp",
            "typical_ctc_range": "1200000",
            "resume_filename": "resume.pdf",
            "created_at": "2026-12-16 10:00:00",
            "results": {
                "resume_analysis": {"ats_score": 85, "summary": "Solid fit"},
                "job_match": {"match_percentage": 80},
            },
        }
        payload = build_analysis_export_payload(sample_record)
        self.assertEqual(payload["metadata"]["typical_ctc_range"], "₹12,00,000 (12 LPA)")
        export_md = export_analysis_to_markdown(sample_record)
        self.assertIn("₹12,00,000 (12 LPA)", export_md)

        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        companies_tpl = (REPO_ROOT / "templates" / "companies.html").read_text(encoding="utf-8")
        offer_cmp_tpl = (REPO_ROOT / "templates" / "offer_comparison.html").read_text(encoding="utf-8")
        offer_notes_tpl = (REPO_ROOT / "templates" / "offer_decision_notes.html").read_text(encoding="utf-8")

        self.assertIn("format_package_range", init_src)
        self.assertIn("format_package_range", companies_tpl)
        self.assertIn("formatIndianPackage", offer_cmp_tpl)
        self.assertIn("normalised_yearly_total_formatted", offer_cmp_tpl)
        self.assertIn("format_package", offer_notes_tpl)


if __name__ == "__main__":
    unittest.main()
