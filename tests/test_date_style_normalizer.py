from pathlib import Path
import unittest

from utils.date_style_normalizer import normalize_resume_dates


REPO_ROOT = Path(__file__).resolve().parent.parent


class DateStyleNormalizerTests(unittest.TestCase):
    def test_detects_mixed_styles_and_preview_matches_proposed_changes(self):
        resume_text = (
            "Education: B.Tech (September 2022 - 05/2026)\n"
            "Internship: 2024-06 to Aug 2024\n"
        )
        res = normalize_resume_dates(resume_text, target_style="MMM YYYY")
        self.assertTrue(res["success"])
        self.assertTrue(res["has_mixed_styles"])
        self.assertGreaterEqual(len(res["detected_styles"]), 3)

        expected_changes = [
            ("September 2022", "Sep 2022"),
            ("05/2026", "May 2026"),
            ("2024-06", "Jun 2024"),
        ]
        actual_pairs = [(c["before"], c["after"]) for c in res["proposed_changes"]]
        self.assertEqual(actual_pairs, expected_changes)

        # Preview matches proposed changes
        self.assertIn("Sep 2022 - May 2026", res["preview_text"])
        self.assertIn("Jun 2024 to Aug 2024", res["preview_text"])
        for c in res["proposed_changes"]:
            self.assertIn(f"{c['before']} -> {c['after']}", res["copy_text"])

    def test_ambiguous_dates_are_flagged_and_never_changed_automatically(self):
        resume_text = (
            "Project A: 01-24\n"
            "Workshop: 03/04/2024\n"
            "Club Lead: Fall 2024\n"
            "Graduation: 2025\n"
        )
        res = normalize_resume_dates(resume_text, target_style="MMM YYYY")
        self.assertTrue(res["success"])
        self.assertEqual(res["proposed_changes"], [])

        flagged = [a["found"] for a in res["ambiguous_dates"]]
        self.assertEqual(flagged, ["01-24", "03/04/2024", "Fall 2024", "2025"])

        # Ambiguous dates remain unchanged in preview_text
        self.assertEqual(res["preview_text"], resume_text.strip("\n"))
        self.assertIn("[CHECK AMBIGUOUS] 01-24", res["copy_text"])

    def test_supports_multiple_target_formats(self):
        sample = "Worked from Jan 2024 to 03/2024"
        res_iso = normalize_resume_dates(sample, target_style="YYYY-MM")
        self.assertEqual(res_iso["preview_text"], "Worked from 2024-01 to 2024-03")

        res_full = normalize_resume_dates(sample, target_style="MMMM YYYY")
        self.assertEqual(res_full["preview_text"], "Worked from January 2024 to March 2024")

        res_year = normalize_resume_dates(sample, target_style="YYYY")
        self.assertEqual(res_year["preview_text"], "Worked from 2024 to 2024")

    def test_dashboard_and_route_integration(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="dateStyleNormalizerCard"', dashboard)
        self.assertIn('id="btnCopyDateChanges"', dashboard)
        self.assertIn('id="dateTargetStyleSelect"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/normalize-dates", analysis_py)
        self.assertIn("normalize_resume_dates", analysis_py)


if __name__ == "__main__":
    unittest.main()
