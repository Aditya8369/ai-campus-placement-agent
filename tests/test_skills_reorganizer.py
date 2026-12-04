from pathlib import Path
import unittest

from utils.skills_reorganizer_service import reorganize_skills


REPO_ROOT = Path(__file__).resolve().parent.parent


class SkillsReorganizerTests(unittest.TestCase):
    def test_skill_set_before_and_after_is_identical_and_no_skills_added(self):
        raw_skills = [
            "Git",
            "React",
            "PostgreSQL",
            "Python",
            "JavaScript",
            "Docker",
            "Public Speaking",
        ]
        res = reorganize_skills(raw_skills, target_role="backend_developer")

        self.assertEqual(set(res["original_skills"]), set(raw_skills))
        self.assertEqual(set(res["reorganized_skills"]), set(raw_skills))
        self.assertEqual(len(res["reorganized_skills"]), len(raw_skills))

    def test_choosing_different_role_changes_category_and_skill_order(self):
        skills_text = "React, Python, PostgreSQL, JavaScript, Docker, Flask, Git, TypeScript"

        backend = reorganize_skills(skills_text, target_role="backend_developer")
        frontend = reorganize_skills(skills_text, target_role="frontend_developer")
        devops = reorganize_skills(skills_text, target_role="devops_engineer")

        backend_cats = [c["category"] for c in backend["categories"]]
        frontend_cats = [c["category"] for c in frontend["categories"]]
        devops_cats = [c["category"] for c in devops["categories"]]

        self.assertNotEqual(backend_cats, frontend_cats)
        self.assertNotEqual(backend_cats, devops_cats)
        self.assertEqual(backend_cats[0], "Databases")
        self.assertEqual(frontend_cats[0], "Frameworks")
        self.assertEqual(devops_cats[0], "Tools")

        # Within Languages, Python leads for Backend while JavaScript/TypeScript lead for Frontend
        backend_langs = next(c["skills"] for c in backend["categories"] if c["category"] == "Languages")
        frontend_langs = next(c["skills"] for c in frontend["categories"] if c["category"] == "Languages")
        self.assertEqual(backend_langs[0], "Python")
        self.assertIn(frontend_langs[0], ("JavaScript", "TypeScript"))

    def test_unrecognized_skills_placed_under_other(self):
        skills = ["Python", "PostgreSQL", "Public Speaking", "Quantum Simulation"]
        res = reorganize_skills(skills, target_role="software_developer")

        other_cat = next(c for c in res["categories"] if c["category"] == "Other")
        self.assertEqual(set(other_cat["skills"]), {"Public Speaking", "Quantum Simulation"})
        self.assertIn("Other: Public Speaking, Quantum Simulation", res["plain_text"])

    def test_plain_text_and_dashboard_copy_integration(self):
        res = reorganize_skills("Python, Flask, PostgreSQL, Git", target_role="backend_developer")
        self.assertIn("Databases: PostgreSQL", res["plain_text"])
        self.assertIn("Languages: Python", res["plain_text"])
        self.assertIn("Frameworks: Flask", res["plain_text"])
        self.assertIn("Tools: Git", res["plain_text"])

        dashboard = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="skillsReorganizerCard"', dashboard)
        self.assertIn('id="btnCopyReorganizedSkills"', dashboard)
        self.assertIn('id="skillsRoleSelect"', dashboard)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/resume/reorganize-skills", analysis_py)


if __name__ == "__main__":
    unittest.main()
