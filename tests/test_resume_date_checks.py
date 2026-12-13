"""
Tests for Resume Date Consistency, Mixed Formats, Overlaps & Expected Dates (#1241).
Covers valid dates (including 'Present' and expected graduation years),
reversed ranges, far-future years, overlapping full-time roles, mixed date formats,
and exact line reporting across timeline service, fact checker, and dashboard template.
"""

import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.resume_fact_checker import check_date_timeline_consistency
from utils.resume_timeline_service import (
    CURRENT_YEAR,
    analyze_resume_timeline,
    detect_date_format_style,
)


class TestResumeDateRangeConsistency(unittest.TestCase):
    def test_valid_dates_with_present_and_expected_graduation_produce_no_flags(self):
        expected_grad = CURRENT_YEAR + 2
        resume = f"""
        EDUCATION
        State Institute of Technology | B.Tech Computer Science
        Aug 2023 - Expected May {expected_grad}

        EXPERIENCE
        Acme Cloud | Summer Intern
        May 2024 - Jul 2024

        Nova Systems | Software Engineer
        Aug 2024 - Present
        """
        analysis = analyze_resume_timeline(resume, gap_threshold_months=14)
        self.assertFalse(analysis["has_flags"], f"Unexpected flags: {analysis['flags']}")
        self.assertEqual(analysis["flags"], [])

        fact_issues = check_date_timeline_consistency(resume)
        self.assertEqual(fact_issues, [], f"Unexpected fact-check issues: {fact_issues}")

    def test_standalone_expected_graduation_vs_far_future_graduation(self):
        near_grad = CURRENT_YEAR + 2
        far_grad = CURRENT_YEAR + 9

        valid_edu = f"""
        EDUCATION
        National University | B.S. Data Science
        Expected Graduation: May {near_grad}
        """
        res_valid = analyze_resume_timeline(valid_edu)
        self.assertEqual([f for f in res_valid["flags"] if f["type"] == "future_date"], [])

        far_edu = f"""
        EDUCATION
        Future Institute | B.S. Physics
        Expected Graduation: May {far_grad}
        """
        res_far = analyze_resume_timeline(far_edu)
        future_flags = [f for f in res_far["flags"] if f["type"] == "future_date"]
        self.assertEqual(len(future_flags), 1)
        self.assertIn(f"Expected Graduation: May {far_grad}", future_flags[0]["line"])
        self.assertTrue(len(future_flags[0]["suggestion"]) > 5)

    def test_reversed_date_ranges_flag_with_exact_line_and_suggestion(self):
        resume = """
        EXPERIENCE
        Beta Corp | Backend Engineer
        May 2024 - Jan 2023

        EDUCATION
        Apex College | B.E. CS
        2025 - 2021
        """
        analysis = analyze_resume_timeline(resume)
        inv = [f for f in analysis["flags"] if f["type"] == "inverted_dates"]
        self.assertEqual(len(inv), 2)
        lines = [f["line"] for f in inv]
        self.assertIn("May 2024 - Jan 2023", lines)
        self.assertIn("2025 - 2021", lines)
        for flag in inv:
            self.assertGreater(flag["line_number"], 0)
            self.assertTrue(flag["suggestion"])

        fact_issues = check_date_timeline_consistency("Beta Corp (2025 - 2021)")
        self.assertTrue(any(i["type"] == "inverted_date_range" and "2025 - 2021" in i["line"] for i in fact_issues))

    def test_overlapping_full_time_roles_flagged_while_part_time_skipped(self):
        overlapping_resume = """
        EXPERIENCE
        Alpha Corp | Software Engineer
        Jan 2022 - Dec 2023

        Gamma Systems | Backend Developer
        Jun 2022 - May 2023
        """
        res_overlap = analyze_resume_timeline(overlapping_resume)
        ov_flags = [f for f in res_overlap["flags"] if f["type"] == "overlap"]
        self.assertEqual(len(ov_flags), 1)
        self.assertIn("Jan 2022 - Dec 2023", ov_flags[0]["line"])
        self.assertIn("Jun 2022 - May 2023", ov_flags[0]["line"])
        self.assertTrue(ov_flags[0]["suggestion"])

        concurrent_explicit = """
        EXPERIENCE
        Alpha Corp | Software Engineer
        Jan 2022 - Dec 2023

        OSS Org | Part-time Maintainer
        Jun 2022 - May 2023
        """
        res_pt = analyze_resume_timeline(concurrent_explicit)
        self.assertEqual([f for f in res_pt["flags"] if f["type"] == "overlap"], [])

    def test_mixed_date_formats_flagged_with_line_and_suggestion(self):
        self.assertIsNone(detect_date_format_style("Present", is_present=True))
        self.assertEqual(detect_date_format_style("Jan 2024"), "month_name")
        self.assertEqual(detect_date_format_style("01/2024"), "numeric_month_year")
        self.assertEqual(detect_date_format_style("2024-01"), "iso_year_month")
        self.assertEqual(detect_date_format_style("2024"), "year_only")

        mixed_resume = """
        EXPERIENCE
        Alpha Corp | Developer
        Jan 2021 - Dec 2022

        Beta Corp | Senior Developer
        01/2023 - Present

        Gamma Corp | Architect
        June 2020 - 12/2020
        """
        analysis = analyze_resume_timeline(mixed_resume)
        mixed_flags = [f for f in analysis["flags"] if f["type"] == "mixed_format"]
        self.assertGreaterEqual(len(mixed_flags), 2)
        self.assertEqual(analysis["summary"]["mixed_format_count"], len(mixed_flags))
        lines = [f["line"] for f in mixed_flags]
        self.assertIn("June 2020 - 12/2020", lines)
        self.assertIn("01/2023 - Present", lines)
        for flag in mixed_flags:
            self.assertGreater(flag["line_number"], 0)
            self.assertTrue(flag["suggestion"])

    def test_dashboard_includes_mixed_format_badge_markup(self):
        dash_src = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("timeline.summary.mixed_format_count", dash_src)
        self.assertIn("Mixed Format", dash_src)


if __name__ == "__main__":
    unittest.main()
