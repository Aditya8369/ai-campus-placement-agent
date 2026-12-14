import os
import unittest
from unittest.mock import patch

from utils.resume_timeline_service import (
    CURRENT_YEAR,
    analyze_resume_timeline,
    extract_timeline_items_from_text,
    get_default_gap_threshold_months,
    parse_date_range,
)


class ResumeDateChecksIssue1803Tests(unittest.TestCase):
    def test_parses_experience_and_education_across_multiple_formats_and_present(self):
        resume = f"""
        EDUCATION
        State Tech University | B.Tech Computer Science
        August 2019 - May 2023

        INTERNSHIP
        Cloud Intern | Acme Tech
        2023-06 - 2023-11

        EXPERIENCE
        Software Engineer | Nova Labs
        January 2024 - Present

        Part-time Contributor | OSS Guild
        03/2024 - Currently
        """
        items = extract_timeline_items_from_text(resume)
        self.assertEqual(len(items), 4)

        sections = [item.section for item in items]
        self.assertEqual(sections.count("education"), 1)
        self.assertEqual(sections.count("experience"), 3)

        # Month YYYY + ISO YYYY-MM + MM/YYYY + Present/Currently
        self.assertEqual((items[0].start_date.year, items[0].start_date.month), (2019, 8))
        self.assertEqual((items[0].end_date.year, items[0].end_date.month), (2023, 5))
        self.assertEqual((items[1].start_date.year, items[1].start_date.month), (2023, 6))
        self.assertEqual((items[1].end_date.year, items[1].end_date.month), (2023, 11))
        self.assertEqual((items[2].start_date.year, items[2].start_date.month), (2024, 1))
        self.assertTrue(items[2].end_date.is_present)
        self.assertEqual((items[3].start_date.year, items[3].start_date.month), (2024, 3))
        self.assertTrue(items[3].end_date.is_present)

        # Direct parse_date_range checks
        r_season = parse_date_range("Fall 2021 - Spring 2022")
        self.assertIsNotNone(r_season)
        self.assertEqual((r_season[0].year, r_season[0].month), (2021, 9))
        self.assertEqual((r_season[1].year, r_season[1].month), (2022, 3))

        r_year = parse_date_range(f"2020 - {CURRENT_YEAR}")
        self.assertIsNotNone(r_year)
        self.assertEqual((r_year[0].month, r_year[1].month), (1, 12))

    def test_overlapping_internships_reversed_ranges_and_far_future_dates_flagged(self):
        far_future = CURRENT_YEAR + 8
        resume = f"""
        EDUCATION
        Metro Institute | B.S. CS
        May 2025 - Jan 2021
        Future Track | M.S. AI
        Expected May {far_future}

        INTERNSHIPS
        Backend Intern
        January 2023 - August 2023

        Data Intern
        April 2023 - October 2023
        """
        result = analyze_resume_timeline(resume, gap_threshold_months=12)

        overlaps = [f for f in result["flags"] if f["type"] == "overlap"]
        inverted = [f for f in result["flags"] if f["type"] == "inverted_dates"]
        future = [f for f in result["flags"] if f["type"] == "future_date"]

        self.assertEqual(len(overlaps), 1)
        self.assertGreaterEqual(overlaps[0]["overlap_months"], 5)
        self.assertEqual(len(inverted), 1)
        self.assertIn("May 2025 - Jan 2021", inverted[0]["line"])
        self.assertEqual(len(future), 1)
        self.assertIn(str(far_future), future[0]["line"])

    def test_configurable_gap_threshold_and_neutral_phrasing_with_tip(self):
        # Consecutive experiences with 4 intervening full months (Jan-Apr end -> Sep start = May, Jun, Jul, Aug)
        resume = """
        EXPERIENCE
        Alpha Labs | SWE Intern
        January 2023 - April 2023

        Beta Corp | Software Engineer
        September 2023 - December 2024
        """
        # Default / larger threshold (6 months): 4-month gap is NOT flagged
        res_6 = analyze_resume_timeline(resume, gap_threshold_months=6)
        self.assertEqual([f for f in res_6["flags"] if f["type"] == "gap"], [])
        self.assertEqual(res_6["gap_threshold_months"], 6)

        # Tighter configurable threshold (3 months): 4-month gap IS flagged neutrally with a tip
        with patch.dict(os.environ, {"TIMELINE_GAP_THRESHOLD_MONTHS": "3"}):
            self.assertEqual(get_default_gap_threshold_months(), 3)
            res_default = analyze_resume_timeline(resume)

        self.assertEqual(res_default["gap_threshold_months"], 3)
        gaps = [f for f in res_default["flags"] if f["type"] == "gap"]
        self.assertEqual(len(gaps), 1)
        gap_flag = gaps[0]
        self.assertEqual(gap_flag["gap_months"], 4)
        self.assertTrue(gap_flag["tip"])
        self.assertIn("tip", gap_flag["tip"].lower())

        explanation_lower = gap_flag["explanation"].lower()
        for judgmental in ("unemployed", "lazy", "failed", "illness", "fired", "terminated"):
            self.assertNotIn(judgmental, explanation_lower)


if __name__ == "__main__":
    unittest.main()
