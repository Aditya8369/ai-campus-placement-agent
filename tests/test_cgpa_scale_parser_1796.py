import importlib.util
import unittest

from utils.cgpa_scale_parser import (
    analyze_cgpa_and_percentages,
    extract_academic_scores,
)
from utils.resume_fact_checker import run_resume_fact_check

HAS_PYPDF2 = importlib.util.find_spec("PyPDF2") is not None


class CgpaAndPercentageParserIssue1796Tests(unittest.TestCase):
    def test_extracts_formats_with_and_without_scales(self):
        sample = """
        B.Tech Computer Science: 8.5/10
        M.S. Data Science: 3.4/4
        Diploma: 4.2/5
        High School: 85%
        Associate Degree: 8.5 CGPA
        """
        scores = extract_academic_scores(sample)
        self.assertEqual(len(scores), 5)

        by_raw = {s["raw"]: s for s in scores}

        self.assertEqual(by_raw["8.5/10"]["value"], 8.5)
        self.assertEqual(by_raw["8.5/10"]["scale"], 10.0)
        self.assertEqual(by_raw["8.5/10"]["scale_type"], "cgpa")
        self.assertTrue(by_raw["8.5/10"]["scale_stated"])
        self.assertTrue(by_raw["8.5/10"]["in_range"])

        self.assertEqual(by_raw["3.4/4"]["value"], 3.4)
        self.assertEqual(by_raw["3.4/4"]["scale"], 4.0)
        self.assertTrue(by_raw["3.4/4"]["scale_stated"])
        self.assertTrue(by_raw["3.4/4"]["in_range"])

        self.assertEqual(by_raw["4.2/5"]["value"], 4.2)
        self.assertEqual(by_raw["4.2/5"]["scale"], 5.0)
        self.assertTrue(by_raw["4.2/5"]["scale_stated"])

        self.assertEqual(by_raw["85%"]["value"], 85.0)
        self.assertEqual(by_raw["85%"]["scale"], 100.0)
        self.assertEqual(by_raw["85%"]["scale_type"], "percentage")
        self.assertTrue(by_raw["85%"]["scale_stated"])

        self.assertEqual(by_raw["8.5 CGPA"]["value"], 8.5)
        self.assertIsNone(by_raw["8.5 CGPA"]["scale"])
        self.assertEqual(by_raw["8.5 CGPA"]["scale_type"], "cgpa")
        self.assertFalse(by_raw["8.5 CGPA"]["scale_stated"])

    def test_missing_scale_and_mixed_scales_emit_warnings_asking_to_state_scale(self):
        # Missing scale case: "8.5 CGPA"
        missing_res = analyze_cgpa_and_percentages("Education: B.Tech CS, 8.5 CGPA")
        self.assertTrue(missing_res["has_missing_scale"])
        self.assertFalse(missing_res["has_mixed_scales"])
        missing_warnings = [w for w in missing_res["warnings"] if w["type"] == "missing_scale"]
        self.assertEqual(len(missing_warnings), 1)
        self.assertIn("state the scale", missing_warnings[0]["message"].lower())

        # Mixed CGPA scales (10 and 4)
        mixed_cgpa = analyze_cgpa_and_percentages("B.Tech: 8.5/10\nMasters: 3.4/4")
        self.assertTrue(mixed_cgpa["has_mixed_scales"])
        mixed_warnings = [w for w in mixed_cgpa["warnings"] if w["type"] == "mixed_scales"]
        self.assertEqual(len(mixed_warnings), 1)
        self.assertIn("state the scale", mixed_warnings[0]["message"].lower())

        # Mixed CGPA (10) and percentage (%)
        mixed_pct = analyze_cgpa_and_percentages("B.Tech: 8.5/10\nClass 12th: 85%")
        self.assertTrue(mixed_pct["has_mixed_scales"])
        self.assertIn("percentage (100%)", mixed_pct["stated_scales"])
        self.assertIn("/10", mixed_pct["stated_scales"])

        # Consistent single stated scale -> no warnings
        clean = analyze_cgpa_and_percentages("B.Tech: 8.5/10\nSemester 6: 8.9/10")
        self.assertFalse(clean["has_mixed_scales"])
        self.assertFalse(clean["has_missing_scale"])
        self.assertFalse(clean["has_out_of_range"])
        self.assertEqual(clean["warnings"], [])

    def test_out_of_range_values_flagged_for_scale(self):
        bad_text = """
        GPA: 4.5/4
        CGPA: 10.6/10
        Score: 5.4/5
        Class 12th: 105%
        CGPA: -0.5/10
        Unstated Overflow: 12.2 CGPA
        """
        res = analyze_cgpa_and_percentages(bad_text)
        self.assertTrue(res["has_out_of_range"])
        self.assertEqual(len(res["out_of_range_flags"]), 6)

    def test_experience_bullet_metric_percentages_not_treated_as_grades(self):
        resume = """
        EDUCATION
        National University | B.Tech CSE | 2020 - 2024 | CGPA: 8.5/10

        EXPERIENCE
        Acme Corp | Reduced API latency by 35% and achieved 40% reduction in memory usage.
        """
        res = analyze_cgpa_and_percentages(resume)
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["scores"][0]["value"], 8.5)
        self.assertEqual(res["scores"][0]["scale"], 10.0)
        self.assertFalse(res["has_mixed_scales"])
        self.assertEqual(res["warnings"], [])

    def test_integration_with_fact_checker(self):
        fact_report = run_resume_fact_check("Education: B.Tech CS, 8.5 CGPA\nClass 12: 85%")
        self.assertIn("grade_scale_analysis", fact_report)
        self.assertTrue(fact_report["grade_scale_analysis"]["has_missing_scale"])
        self.assertTrue(any(w["type"] == "missing_scale" for w in fact_report["grade_warnings"]))

    @unittest.skipUnless(HAS_PYPDF2, "PyPDF2 not installed in this environment")
    def test_integration_with_education_extractor(self):
        from utils.resume_info_extractor import extract_education_entries

        edu_entries = extract_education_entries("B.Tech CS | State University | 2024 | 3.4/4")
        self.assertEqual(len(edu_entries), 1)
        self.assertEqual(edu_entries[0]["score_value"], 3.4)
        self.assertEqual(edu_entries[0]["score_scale"], 4.0)
        self.assertTrue(edu_entries[0]["score_in_range"])


if __name__ == "__main__":
    unittest.main()
