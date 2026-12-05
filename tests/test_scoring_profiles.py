import json
from pathlib import Path
import tempfile
import unittest

from utils.ats_score_service import SECTION_WEIGHTS, evaluate_resume_ats_score
from utils.scoring_profile_service import (
    ScoringConfigError,
    load_and_validate_scoring_config,
)


REPO_ROOT = Path(__file__).resolve().parent.parent

FRESHER_STRONG_RESUME = """
Alex Student
alex.student@example.com | +91 9876543210 | github.com/alexstudent | linkedin.com/in/alexstudent

Summary
Computer science undergraduate skilled in Python, Flask, and SQL with strong academic projects.

Technical Skills
Python, Java, SQL, Flask, Git, Docker, HTML, CSS, JavaScript

Projects
Campus Placement Portal (2025)
- Built and deployed a Flask and PostgreSQL web application serving 500+ students, cutting search latency by 40%.
- Automated PDF resume parsing and unit testing with 95% code coverage.

Education
Bachelor of Technology in Computer Science (2022 - 2026) | CGPA: 8.9/10
"""


class ScoringProfilesTests(unittest.TestCase):
    def test_default_config_is_valid_and_reproduces_baseline_weights(self):
        cfg = load_and_validate_scoring_config(raise_on_error=True)
        self.assertTrue(cfg["valid"])
        self.assertIn("default", cfg["profiles"])
        self.assertIn("fresher", cfg["profiles"])
        self.assertIn("experienced", cfg["profiles"])

        res = evaluate_resume_ats_score(FRESHER_STRONG_RESUME)
        self.assertEqual(res["profile_name"], "default")
        for key, expected_weight in SECTION_WEIGHTS.items():
            self.assertEqual(res["sections"][key]["max_score"], expected_weight)
        self.assertEqual(res["total_score"], sum(s["score"] for s in res["sections"].values()))

    def test_fresher_and_experienced_profiles_change_scores_predictably(self):
        fresher_res = evaluate_resume_ats_score(FRESHER_STRONG_RESUME, profile_name="fresher")
        exp_res = evaluate_resume_ats_score(FRESHER_STRONG_RESUME, profile_name="experienced")

        self.assertEqual(fresher_res["profile_name"], "fresher")
        self.assertEqual(exp_res["profile_name"], "experienced")
        self.assertEqual(fresher_res["sections"]["projects"]["max_score"], 25)
        self.assertEqual(exp_res["sections"]["experience"]["max_score"], 35)

        # Resume has strong projects/education and no work experience -> fresher scores higher
        self.assertGreater(fresher_res["total_score"], exp_res["total_score"])

    def test_invalid_weights_sum_or_malformed_config_stops_startup_with_clear_message(self):
        bad_sum_cfg = {
            "default_profile": "default",
            "profiles": {
                "default": {
                    "weights": {
                        "contact_info": 10,
                        "summary": 10,
                        "skills": 20,
                        "experience": 20,
                        "projects": 20,
                        "education": 10,  # sums to 90, not 100
                    },
                    "rating_thresholds": {"excellent": 85, "good": 70, "fair": 50},
                    "length_thresholds": {"brief_min": 150, "optimal_min": 250, "optimal_max": 850, "extended_max": 1200},
                    "required_sections": ["contact_info", "skills"],
                }
            },
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = Path(tmpdir) / "bad_scoring.json"
            bad_path.write_text(json.dumps(bad_sum_cfg), encoding="utf-8")

            with self.assertRaises(ScoringConfigError) as ctx:
                load_and_validate_scoring_config(config_path=bad_path, raise_on_error=True)
            self.assertIn("add up to 100", str(ctx.exception))

            json_err_path = Path(tmpdir) / "broken.json"
            json_err_path.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ScoringConfigError) as ctx_json:
                load_and_validate_scoring_config(config_path=json_err_path, raise_on_error=True)
            self.assertIn("Invalid JSON", str(ctx_json.exception))

    def test_startup_dashboard_and_readme_integration(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("load_and_validate_scoring_config", routes_init)

        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="atsScoringProfileBadge"', dashboard)
        self.assertIn("breakdown.profile_name", dashboard)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("data/scoring_profiles.json", readme)
        self.assertIn("fresher", readme)
        self.assertIn("experienced", readme)


if __name__ == "__main__":
    unittest.main()
