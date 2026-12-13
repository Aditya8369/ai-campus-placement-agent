"""
Unit tests for Achievements, Leadership & Extracurriculars Evaluator:
- Vague and specific entries in samples are told apart
- Checks role, outcome, and time frame and suggests specific improvements
- Ranks entries by relevance to the selected target role
- Resumes without this section show a helpful suggestion
"""

import os
import unittest

from utils.achievements_evaluator import evaluate_achievements_and_leadership

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestAchievementsEvaluator(unittest.TestCase):
    def test_vague_and_specific_entries_are_told_apart_and_ranked(self):
        resume = (
            "SKILLS\nPython, Flask, SQL\n\n"
            "ACHIEVEMENTS & LEADERSHIP\n"
            "- Participated in events\n"
            "- Member of the coding club\n"
            "- Led a 4-person backend team to 1st place among 50 teams at Campus Hackathon (Nov 2025)\n"
        )
        res = evaluate_achievements_and_leadership(resume, target_role="Backend Developer")

        self.assertTrue(res["has_entries"])
        self.assertEqual(res["entry_count"], 3)
        self.assertEqual(res["specific_count"], 1)
        self.assertEqual(res["vague_count"], 2)

        # Specific + role-relevant entry ranks #1
        top = res["entries"][0]
        self.assertEqual(top["relevance_rank"], 1)
        self.assertFalse(top["is_vague"])
        self.assertTrue(top["has_role"])
        self.assertTrue(top["has_outcome"])
        self.assertTrue(top["has_timeframe"])

        # Vague entries are flagged with actionable suggestions
        vague_entries = [e for e in res["entries"] if e["is_vague"]]
        self.assertEqual(len(vague_entries), 2)
        for v in vague_entries:
            self.assertTrue(v["missing_elements"])
            self.assertIn("Make this specific", v["suggestion"])

    def test_resume_without_achievements_shows_helpful_suggestion(self):
        resume = (
            "EDUCATION\nB.Tech Computer Science, 2026\n\n"
            "SKILLS\nPython, SQL, Git\n"
        )
        res = evaluate_achievements_and_leadership(resume, target_role="Software Developer")
        self.assertFalse(res["has_entries"])
        self.assertEqual(res["entry_count"], 0)
        self.assertIn("no achievements", res["empty_section_suggestion"].lower())
        self.assertIn("time frame", res["empty_section_suggestion"].lower())

    def test_route_and_dashboard_template_wired(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("evaluate_achievements_and_leadership", analysis_src)
        self.assertIn("/api/resume/achievements-check", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        for token in (
            "achievementsLeadershipCard",
            "noAchievementsSuggestion",
            "achievementsRankedList",
        ):
            self.assertIn(token, dash_html)


if __name__ == "__main__":
    unittest.main()
