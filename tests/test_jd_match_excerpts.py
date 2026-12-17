"""Tests for utils.jd_match_excerpts."""

import unittest

from utils.jd_match_excerpts import COMPARISON_DISCLAIMER, extract_jd_excerpts_for_skills


class TestJDMatchExcerpts(unittest.TestCase):
    """Unit tests for linking job-match skills to JD source excerpts."""

    def test_extracts_excerpts_and_includes_non_employer_disclaimer(self):
        jd = (
            "We are hiring a Backend Engineer.\n"
            "Required: 2+ years of Python and PostgreSQL experience.\n"
            "Nice to have: Docker in production."
        )
        res = extract_jd_excerpts_for_skills(jd, ["Python", "Docker", "Kubernetes"])
        self.assertEqual(res["disclaimer"], COMPARISON_DISCLAIMER)
        by_skill = {item["skill"]: item for item in res["skill_sources"]}
        self.assertEqual(by_skill["Python"]["occurrence_count"], 1)
        self.assertIn("Python and PostgreSQL", by_skill["Python"]["excerpts"][0])
        self.assertEqual(by_skill["Kubernetes"]["occurrence_count"], 0)
        self.assertEqual(by_skill["Kubernetes"]["excerpts"], [])

    def test_long_jd_lines_are_safely_truncated(self):
        long_line = "Required: Python " + ("experience " * 40)
        res = extract_jd_excerpts_for_skills(long_line, ["Python"])
        excerpt = res["skill_sources"][0]["excerpts"][0]
        self.assertTrue(excerpt.endswith("..."))
        self.assertLessEqual(len(excerpt), 160)


if __name__ == "__main__":
    unittest.main()
