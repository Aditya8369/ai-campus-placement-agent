import unittest

from utils.skill_evidence_mapper import get_skill_aliases, map_skill_evidence


class SkillEvidenceVerificationTests(unittest.TestCase):
    def test_skills_mentioned_in_project_or_experience_are_marked_supported(self):
        resume_text = """
        Skills
        Python, Flask, Docker

        Projects
        Built a placement portal using Python and Flask REST APIs.
        """
        res = map_skill_evidence(resume_text=resume_text, target_skills=["Python", "Flask", "Docker"])
        self.assertTrue(res["has_skills_section"])
        self.assertIsNone(res["missing_skills_section_message"])

        by_skill = {item["skill"]: item for item in res["skills"]}
        self.assertEqual(by_skill["Python"]["status"], "supported")
        self.assertIn("Projects", by_skill["Python"]["sections_found"])
        self.assertEqual(by_skill["Flask"]["status"], "supported")

        # Docker has no project/experience backing
        self.assertEqual(by_skill["Docker"]["status"], "unsupported")
        self.assertFalse(by_skill["Docker"]["is_supported"])
        joined_suggestions = " ".join(by_skill["Docker"]["suggestions"]).lower()
        self.assertIn("project", joined_suggestions)
        self.assertIn("remove", joined_suggestions)

    def test_common_aliases_such_as_js_and_javascript_match(self):
        self.assertIn("JS", get_skill_aliases("JavaScript"))
        self.assertIn("JavaScript", get_skill_aliases("JS"))

        resume_text = """
        Skills
        JavaScript, Kubernetes, PostgreSQL

        Projects
        Built interactive frontend dashboard using JS and Postgres.
        Deployed services to a K8s cluster.
        """
        res = map_skill_evidence(
            resume_text=resume_text,
            target_skills=["JavaScript", "Kubernetes", "PostgreSQL"],
        )
        by_skill = {item["skill"]: item for item in res["skills"]}
        self.assertEqual(by_skill["JavaScript"]["status"], "supported")
        self.assertEqual(by_skill["Kubernetes"]["status"], "supported")
        self.assertEqual(by_skill["PostgreSQL"]["status"], "supported")

    def test_resume_without_skills_section_shows_helpful_message(self):
        resume_without_skills = """
        Summary
        Computer science student passionate about software engineering.

        Projects
        Built a weather CLI tool in Python.
        """
        res = map_skill_evidence(resume_text=resume_without_skills)
        self.assertFalse(res["has_skills_section"])
        self.assertIsNotNone(res["missing_skills_section_message"])
        self.assertIn("no skills section", res["missing_skills_section_message"].lower())
        self.assertIn("no skills section", res["summary"].lower())


if __name__ == "__main__":
    unittest.main()
