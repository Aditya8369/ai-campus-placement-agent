"""Tests for utils.skill_match_corrections."""

import unittest

from utils.skill_match_corrections import (
    SkillMatchCorrections,
    apply_skill_match_corrections,
)


class TestSkillMatchCorrections(unittest.TestCase):
    """Unit tests for student corrections to automated skill matches."""

    def test_reject_and_confirm_updates_matched_and_missing_lists(self):
        corr = SkillMatchCorrections()
        corr.reject_skill("Java")
        corr.confirm_skill("PostgreSQL")

        updated = apply_skill_match_corrections(
            matched_skills=["Python", "Java"],
            missing_skills=["PostgreSQL", "Docker"],
            corrections=corr,
        )
        self.assertEqual(updated["matched_skills"], ["Python", "PostgreSQL"])
        self.assertEqual(updated["missing_skills"], ["Java", "Docker"])
        self.assertEqual(updated["match_percentage"], 50.0)
        self.assertTrue(updated["has_user_corrections"])


if __name__ == "__main__":
    unittest.main()
