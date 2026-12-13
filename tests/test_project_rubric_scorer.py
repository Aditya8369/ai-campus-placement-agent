"""
Unit tests for the tunable Project Rubric Scorer:
- Documented rubric config in data/project_rubric_config.json
- Two different projects receive different scores for different reasons
- Missing criteria & one concrete improvement per missing criterion
- Resumes without projects return a helpful message
- Dashboard route & template wiring
"""

import os
import unittest

from utils.project_rubric_scorer import (
    DEFAULT_RUBRIC_PATH,
    evaluate_projects_from_analysis,
    load_project_rubric_config,
    score_resume_projects,
    score_single_project,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestProjectRubricScorer(unittest.TestCase):
    def test_rubric_config_is_documented_and_has_five_criteria(self):
        self.assertTrue(os.path.exists(DEFAULT_RUBRIC_PATH))
        cfg = load_project_rubric_config()
        self.assertIn("documentation", cfg)
        self.assertIn("how_to_tune", cfg["documentation"])
        keys = [c["key"] for c in cfg["criteria"]]
        self.assertEqual(
            keys,
            [
                "problem_statement",
                "technologies_used",
                "own_contribution",
                "measurable_result",
                "code_or_demo_link",
            ],
        )
        self.assertEqual(sum(c["weight"] for c in cfg["criteria"]), 100)
        for c in cfg["criteria"]:
            self.assertTrue(c.get("concrete_improvement"))

    def test_two_different_projects_receive_different_scores_for_different_reasons(self):
        strong_project = {
            "title": "Campus Placement Tracker",
            "description": (
                "Built to help students track placement deadlines without spreadsheets. "
                "Designed and implemented REST APIs using Python, Flask, and PostgreSQL, "
                "reducing manual lookup time by 45% for 300+ students. "
                "https://github.com/example/placement-tracker"
            ),
        }
        weak_project = {
            "title": "Weather App",
            "description": "Simple website using HTML and CSS for viewing weather.",
        }

        strong_res = score_single_project(strong_project)
        weak_res = score_single_project(weak_project)

        self.assertEqual(strong_res["score"], 100)
        self.assertEqual(strong_res["missing_criteria"], [])

        self.assertLess(weak_res["score"], strong_res["score"])
        weak_missing_keys = {m["key"] for m in weak_res["missing_criteria"]}
        self.assertIn("own_contribution", weak_missing_keys)
        self.assertIn("measurable_result", weak_missing_keys)
        self.assertIn("code_or_demo_link", weak_missing_keys)

        # Each missing criterion has one concrete improvement
        for missing in weak_res["missing_criteria"]:
            self.assertTrue(missing.get("concrete_improvement"))

    def test_resumes_without_projects_show_helpful_message(self):
        report = score_resume_projects([])
        self.assertFalse(report["has_projects"])
        self.assertEqual(report["project_count"], 0)
        self.assertIn("no projects", report["empty_message"].lower())

        analysis_report = evaluate_projects_from_analysis(
            {"results": {"resume_analysis": {"projects": []}}},
            resume_text="B.Tech CSE student skilled in Python and SQL.",
        )
        self.assertFalse(analysis_report["has_projects"])
        self.assertTrue(len(analysis_report["empty_message"]) > 20)

    def test_dashboard_route_and_template_render_project_rubric(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("evaluate_projects_from_analysis", analysis_src)
        self.assertIn("project_rubric_report=project_rubric_report", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        self.assertIn("projectRubricBreakdown", dash_html)
        self.assertIn("noProjectsHelpfulMessage", dash_html)
        self.assertIn("concrete_improvement", dash_html)


if __name__ == "__main__":
    unittest.main()
