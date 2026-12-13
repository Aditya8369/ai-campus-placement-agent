"""
Unit tests for Curated Role Top Skills Guidance:
- Rejects entries without a last-updated date
- Marks skills the student already has
- New roles can be added through the data file only
- Contribution template, disclaimer, route, and dashboard UI exist
"""

import json
import os
import tempfile
import unittest

from utils.role_top_skills_service import (
    DEFAULT_ROLE_TOP_SKILLS_PATH,
    get_top_skills_for_role,
    load_role_top_skills,
    validate_role_top_skills_entries,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestRoleTopSkills(unittest.TestCase):
    def test_data_file_loads_and_has_disclaimer_and_dates(self):
        self.assertTrue(os.path.exists(DEFAULT_ROLE_TOP_SKILLS_PATH))
        data = load_role_top_skills()
        self.assertIn("curated guidance", data["guidance_disclaimer"].lower())
        self.assertIn("out of date", data["guidance_disclaimer"].lower())
        self.assertGreaterEqual(len(data["roles"]), 4)
        for role in data["roles"]:
            self.assertTrue(role["last_updated"])
            self.assertGreaterEqual(len(role["skills"]), 5)

    def test_rejects_entries_without_last_updated_date(self):
        with self.assertRaises(ValueError):
            validate_role_top_skills_entries([
                {
                    "role_id": "qa",
                    "role_name": "QA Engineer",
                    "skills": [{"rank": 1, "skill": "Selenium"}],
                }
            ])

        with self.assertRaises(ValueError):
            validate_role_top_skills_entries([
                {
                    "role_id": "qa",
                    "role_name": "QA Engineer",
                    "last_updated": "bad-date",
                    "skills": [{"rank": 1, "skill": "Selenium"}],
                }
            ])

    def test_skills_student_already_has_are_marked(self):
        res = get_top_skills_for_role(
            role_query="backend_engineer",
            student_skills=["Python", "Docker", "Git"],
        )
        role = res["selected_role"]
        self.assertEqual(role["role_id"], "backend_engineer")
        by_name = {s["skill"]: s for s in role["skills"]}
        self.assertTrue(by_name["Python"]["already_has"])
        self.assertTrue(by_name["Docker"]["already_has"])
        self.assertTrue(by_name["Git"]["already_has"])
        self.assertFalse(by_name["SQL"]["already_has"])
        self.assertEqual(role["already_has_count"], 3)

    def test_new_roles_can_be_added_through_data_file_only(self):
        custom_data = {
            "guidance_disclaimer": "Curated guidance; may be out of date.",
            "roles": [
                {
                    "role_id": "security_analyst",
                    "role_name": "Security Analyst",
                    "last_updated": "2026-09-10",
                    "skills": [
                        {"rank": 1, "skill": "OWASP Top 10"},
                        {"rank": 2, "skill": "Linux"},
                    ],
                }
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(custom_data, tmp)
            tmp_path = tmp.name

        try:
            res = get_top_skills_for_role(
                role_query="security_analyst",
                student_skills=["Linux"],
                data_path=tmp_path,
            )
            self.assertEqual(res["selected_role"]["role_name"], "Security Analyst")
            self.assertEqual(res["selected_role"]["already_has_count"], 1)
        finally:
            os.remove(tmp_path)

    def test_contribution_template_route_and_ui_exist(self):
        tpl_path = os.path.join(REPO_ROOT, "data", "role_top_skills_contribution_template.json")
        self.assertTrue(os.path.exists(tpl_path))
        with open(tpl_path, "r", encoding="utf-8") as f:
            tpl = json.load(f)
        self.assertIn("last_updated", tpl)
        self.assertIn("skills", tpl)

        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("get_top_skills_for_role", analysis_src)
        self.assertIn("/api/roles/top-skills", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        for token in ("roleTopSkillsGuidanceCard", "topSkillsDisclaimer", "topSkillsLastUpdated"):
            self.assertIn(token, dash_html)


if __name__ == "__main__":
    unittest.main()
