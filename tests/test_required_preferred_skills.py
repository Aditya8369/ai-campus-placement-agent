"""Tests for utils.required_preferred_skills."""

import unittest

from utils.required_preferred_skills import classify_jd_skills_required_vs_preferred


class TestRequiredPreferredSkills(unittest.TestCase):
    """Unit tests for separating required vs. preferred skills in JD matching."""

    def test_separates_required_preferred_and_uncertain_skills(self):
        jd = (
            "Required Qualifications:\n"
            "- Python and SQL\n"
            "Preferred / Nice to have:\n"
            "- Docker\n"
        )
        res = classify_jd_skills_required_vs_preferred(jd, ["Python", "SQL", "Docker", "Kubernetes"])
        self.assertEqual(res["required_skills"], ["Python", "SQL"])
        self.assertEqual(res["preferred_skills"], ["Docker"])
        self.assertEqual(res["uncertain_skills"], ["Kubernetes"])
        self.assertIn("uncertain", res["classification_note"].lower())


if __name__ == "__main__":
    unittest.main()
