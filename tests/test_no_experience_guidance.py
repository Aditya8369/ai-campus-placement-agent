from pathlib import Path
import unittest

from utils.ats_score_service import evaluate_resume_ats_score
from utils.no_experience_guidance import build_no_experience_guidance


REPO_ROOT = Path(__file__).resolve().parent.parent

FRESHER_NO_EXP_RESUME = """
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

EXPERIENCED_RESUME = FRESHER_NO_EXP_RESUME + """
Work Experience
Software Engineering Intern, Example Corp (May 2025 - Aug 2025)
- Built REST APIs in Python and improved query latency by 25%.
"""


class NoExperienceGuidanceTests(unittest.TestCase):
    def test_activates_automatically_and_can_be_switched_off(self):
        auto_res = evaluate_resume_ats_score(FRESHER_NO_EXP_RESUME)
        guidance = auto_res["no_experience_guidance"]
        self.assertTrue(guidance["active"])
        self.assertTrue(guidance["auto_activated"])
        self.assertTrue(guidance["missing_experience_detected"])

        # Can be switched off explicitly
        off_res = evaluate_resume_ats_score(FRESHER_NO_EXP_RESUME, no_experience_mode=False)
        self.assertFalse(off_res["no_experience_guidance"]["active"])
        self.assertEqual(off_res["no_experience_guidance"]["categories"], [])

        # Resume with an Experience section does not auto-activate
        exp_res = evaluate_resume_ats_score(EXPERIENCED_RESUME)
        self.assertFalse(exp_res["no_experience_guidance"]["active"])
        self.assertFalse(exp_res["no_experience_guidance"]["missing_experience_detected"])

    def test_scores_are_not_reduced_for_missing_experience(self):
        with_guidance = evaluate_resume_ats_score(FRESHER_NO_EXP_RESUME)
        without_guidance = evaluate_resume_ats_score(FRESHER_NO_EXP_RESUME, no_experience_mode=False)

        self.assertEqual(with_guidance["sections"]["experience"]["lost_points"], 0)
        self.assertFalse(with_guidance["sections"]["experience"]["is_weak"])
        self.assertGreater(with_guidance["total_score"], without_guidance["total_score"])

    def test_advice_covers_all_six_categories_with_fictional_examples(self):
        guidance = build_no_experience_guidance(FRESHER_NO_EXP_RESUME)
        keys = {c["key"] for c in guidance["categories"]}
        self.assertEqual(
            keys,
            {"projects", "coursework", "hackathons", "clubs", "open_source", "certifications"},
        )
        for cat in guidance["categories"]:
            self.assertTrue(cat["advice"])
            self.assertTrue(cat["example"])
            self.assertNotIn("@gmail.com", cat["example"])

    def test_dashboard_and_route_integration(self):
        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="noExperienceGuidanceCard"', dashboard)
        self.assertIn('id="btnToggleNoExpMode"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/no-experience-guidance", analysis_py)


if __name__ == "__main__":
    unittest.main()
