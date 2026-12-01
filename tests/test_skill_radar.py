import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.skill_radar_service import (
    SKILL_CATEGORIES,
    build_skill_radar_data,
    build_skill_radar_from_analysis,
    categorize_skill,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


class TestSkillRadarService(unittest.TestCase):
    def test_categorizes_skills_across_all_categories(self):
        self.assertEqual(categorize_skill("Python"), "languages")
        self.assertEqual(categorize_skill("Flask"), "frameworks")
        self.assertEqual(categorize_skill("PostgreSQL"), "databases")
        self.assertEqual(categorize_skill("Docker"), "tools")
        self.assertEqual(categorize_skill("Kubernetes"), "cloud")
        self.assertEqual(categorize_skill("Communication"), "soft_skills")

    def test_chart_series_matches_underlying_category_data(self):
        data = build_skill_radar_data(
            matched_skills=["Python", "Flask", "PostgreSQL"],
            missing_skills=["Go", "Redis", "Kubernetes", "Docker"],
            extra_resume_skills=["Git"],
        )

        self.assertEqual(len(data["labels"]), len(SKILL_CATEGORIES))
        self.assertEqual(len(data["resume_series"]), len(SKILL_CATEGORIES))
        self.assertEqual(len(data["target_role_series"]), len(SKILL_CATEGORIES))

        by_id = {c["id"]: c for c in data["categories"]}
        # Languages: matched=['Python'], missing=['Go'] -> 50% coverage, 100% target
        self.assertEqual(by_id["languages"]["matched"], ["Python"])
        self.assertEqual(by_id["languages"]["missing"], ["Go"])
        self.assertEqual(by_id["languages"]["resume_coverage_pct"], 50)
        self.assertEqual(by_id["languages"]["role_target_pct"], 100)

        # Frameworks: matched=['Flask'], missing=[] -> 100% coverage
        self.assertEqual(by_id["frameworks"]["resume_coverage_pct"], 100)

        # Databases: matched=['PostgreSQL'], missing=['Redis'] -> 50%
        self.assertEqual(by_id["databases"]["resume_coverage_pct"], 50)

        # Cloud: matched=[], missing=['Kubernetes'] -> 0% coverage, 100% target
        self.assertEqual(by_id["cloud"]["resume_coverage_pct"], 0)
        self.assertEqual(by_id["cloud"]["role_target_pct"], 100)

        # Series arrays match category dicts identically
        self.assertEqual(data["resume_series"], [c["resume_coverage_pct"] for c in data["categories"]])
        self.assertEqual(data["target_role_series"], [c["role_target_pct"] for c in data["categories"]])

    def test_categories_with_no_skills_handled_without_errors(self):
        data = build_skill_radar_data(matched_skills=["Python"], missing_skills=[])
        by_id = {c["id"]: c for c in data["categories"]}

        self.assertFalse(by_id["soft_skills"]["has_skills"])
        self.assertEqual(by_id["soft_skills"]["resume_coverage_pct"], 0)
        self.assertEqual(by_id["soft_skills"]["role_target_pct"], 0)
        self.assertEqual(by_id["soft_skills"]["matched"], [])
        self.assertEqual(by_id["soft_skills"]["missing"], [])

        # Completely empty analysis record
        empty_data = build_skill_radar_from_analysis({})
        self.assertEqual(empty_data["resume_series"], [0] * len(SKILL_CATEGORIES))
        self.assertEqual(empty_data["target_role_series"], [0] * len(SKILL_CATEGORIES))
        self.assertIn("No categorized skills", empty_data["accessible_summary"])

    def test_dashboard_template_has_radar_chart_table_fallback_and_summary(self):
        html = (ROOT_DIR / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('id="skillCategoryRadarChart"', html)
        self.assertIn('id="skillRadarSummary"', html)
        self.assertIn('id="skillRadarTable"', html)
        self.assertIn('id="skillRadarCategoryDetail"', html)
        self.assertIn("skill_radar.categories", html)


if __name__ == "__main__":
    unittest.main()
