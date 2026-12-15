"""
Unit tests for the non-blocking Personal Details Advisor:
- Flags date of birth, marital status, religion, photo, and full home address with locations
- Explains why each is left out and notes country/employer differences
- Clean resumes produce zero flags
- Advice-only and dismissible; routes and UI wired
"""

import os
import unittest

from utils.personal_details_advisor import detect_unnecessary_personal_details

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestPersonalDetailsAdvisor(unittest.TestCase):
    def test_flags_unnecessary_personal_details_with_locations_and_explanations(self):
        sample = (
            "Ananya Sharma\n"
            "Date of Birth: 14-05-2003\n"
            "Marital Status: Unmarried\n"
            "Religion: Prefer not to say\n"
            "Permanent Address: 42 MG Road, Sector 5, Bengaluru 560001\n"
            "[Photo]\n"
            "SKILLS: Python, Flask, SQL\n"
        )
        res = detect_unnecessary_personal_details(sample)

        self.assertTrue(res["has_flags"])
        self.assertTrue(res["advisory_only"])
        self.assertFalse(res["blocks_analysis"])
        self.assertIn("differ by country and employer", res["conventions_note"].lower())

        by_cat = {f["category"]: f for f in res["flags"]}
        self.assertEqual(
            set(by_cat.keys()),
            {"date_of_birth", "marital_status", "religion", "full_home_address", "photo"},
        )
        self.assertEqual(by_cat["date_of_birth"]["line_number"], 2)
        self.assertEqual(by_cat["marital_status"]["line_number"], 3)
        self.assertEqual(by_cat["religion"]["line_number"], 4)
        self.assertEqual(by_cat["full_home_address"]["line_number"], 5)
        self.assertEqual(by_cat["photo"]["line_number"], 6)

        for flag in res["flags"]:
            self.assertTrue(flag["why_left_out"])
            self.assertTrue(flag["explanation"])
            self.assertIn("remove", flag["suggestion"].lower())
            self.assertTrue(flag["excerpt"])
            self.assertTrue(flag["dismissible"])
            self.assertTrue(flag["advisory_only"])

    def test_variants_dismissal_and_no_false_positives_on_similar_words(self):
        # Similar technical / normal resume words must NOT trigger bias-field flags
        similar_words_resume = (
            "SUMMARY\n"
            "UI Developer skilled in Adobe Photoshop, Photography Club coordinator, and Photogrammetry.\n"
            "Built Single Sign-On (SSO) and Single-page React apps using Single Responsibility Principle.\n"
            "Community: Open Source Maintainer at Mozilla & GDSC Lead.\n"
            "Projects Section: Demand Forecast engine with faithful metric logging.\n"
            "Reborn Analytics | 2024 - Present\n"
        )
        clean_res = detect_unnecessary_personal_details(similar_words_resume)
        self.assertFalse(clean_res["has_flags"], f"Unexpected false positives: {clean_res['flags']}")
        self.assertEqual(clean_res["flags"], [])

        # Variant patterns for DOB, status: single, religion/faith, and photo
        variants_resume = (
            "DOB: 05/08/2002\n"
            "Status: Single\n"
            "Faith: Hindu\n"
            "Photo: attached\n"
        )
        res = detect_unnecessary_personal_details(variants_resume)
        cats = {f["category"] for f in res["flags"]}
        self.assertEqual(cats, {"date_of_birth", "marital_status", "religion", "photo"})
        for flag in res["flags"]:
            self.assertTrue(flag["explanation"])
            self.assertIn("remove", flag["suggestion"].lower())

        # Dismissing one flag marks it dismissed while staying advisory
        first_id = res["flags"][0]["id"]
        dismissed_res = detect_unnecessary_personal_details(
            variants_resume,
            dismissed_flag_ids=[first_id],
        )
        self.assertEqual(dismissed_res["flag_count"], 4)
        self.assertEqual(dismissed_res["active_flag_count"], 3)
        self.assertEqual(dismissed_res["dismissed_flag_count"], 1)
        self.assertTrue(dismissed_res["has_active_flags"])

    def test_embedded_photo_flag_triggered_when_present(self):
        res = detect_unnecessary_personal_details(
            "SKILLS: Python, React\nEXPERIENCE: Built REST APIs",
            has_embedded_photo=True,
        )
        self.assertTrue(res["has_flags"])
        self.assertEqual(res["flags"][0]["category"], "photo")
        self.assertIn("embedded image", res["flags"][0]["location"].lower())

    def test_clean_resume_shows_no_flags(self):
        clean_resume = (
            "Rohan Verma\n"
            "Bengaluru, India\n"
            "SUMMARY\n"
            "Computer Science undergraduate skilled in Python, FastAPI, and PostgreSQL.\n"
            "PROJECTS\n"
            "Built a campus placement tracker serving 300+ students.\n"
        )
        res = detect_unnecessary_personal_details(clean_resume, has_embedded_photo=False)
        self.assertFalse(res["has_flags"])
        self.assertEqual(res["flag_count"], 0)
        self.assertEqual(res["flags"], [])
        self.assertTrue(res["advisory_only"])
        self.assertFalse(res["blocks_analysis"])

    def test_routes_and_dismissible_ui_wired(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("detect_unnecessary_personal_details", analysis_src)
        self.assertIn("/api/resume/personal-details-check", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        self.assertIn("personalDetailsAdviceCard", dash_html)
        self.assertIn("btn-dismiss-personal-flag", dash_html)

        with open(os.path.join(REPO_ROOT, "templates", "index.html"), "r", encoding="utf-8") as f:
            idx_html = f.read()
        self.assertIn("personalDetailsPreCheckBanner", idx_html)
        self.assertIn("/api/resume/personal-details-check", idx_html)


if __name__ == "__main__":
    unittest.main()
