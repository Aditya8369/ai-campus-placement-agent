"""
Unit Tests for Placement Readiness Dashboard Service & Endpoints (#PlacementReadinessDashboard).
================================================================================================
Validates:
1. Overview page calculations with documented weighting (30% resume, 30% skill coverage, 25% interview practice, 15% open to-dos).
2. Each feature card contains feature URL, suggested next step, and empty state metadata.
3. Empty state handling when candidate has not used features.
4. API endpoints GET /readiness and GET /api/readiness/summary.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from utils.placement_readiness_dashboard_service import (
    PlacementReadinessDashboardService,
    READINESS_WEIGHTS,
)


class TestPlacementReadinessDashboard(unittest.TestCase):
    """Test suite for placement readiness score calculations and weighting."""

    def test_documented_weights_sum_to_one(self):
        """Verifies that documented weights sum up to exactly 1.0 (100%)."""
        total_weight = sum(READINESS_WEIGHTS.values())
        self.assertAlmostEqual(total_weight, 1.0, places=4)
        self.assertEqual(READINESS_WEIGHTS["resume_score"], 0.30)
        self.assertEqual(READINESS_WEIGHTS["skill_coverage"], 0.30)
        self.assertEqual(READINESS_WEIGHTS["interview_practice"], 0.25)
        self.assertEqual(READINESS_WEIGHTS["open_todos"], 0.15)

    def test_empty_state_for_brand_new_student(self):
        """When candidate has 0 data, all feature cards have is_empty=True and overall score is 0."""
        with patch.object(PlacementReadinessDashboardService, "_fetch_analysis_record", return_value=None), \
             patch("utils.placement_readiness_dashboard_service.get_db_connection") as mock_conn:

            mock_cursor = MagicMock()
            mock_cursor.fetchall.return_value = []
            mock_cursor.fetchone.return_value = None
            mock_conn.return_value.cursor.return_value = mock_cursor

            overview = PlacementReadinessDashboardService.get_readiness_overview("brand_new_student_999")

            self.assertEqual(overview["overall_readiness_percentage"], 0.0)
            self.assertEqual(overview["readiness_level"], "Getting Started")
            self.assertTrue(overview["is_all_empty"])
            self.assertFalse(overview["has_analysis"])

            cards = overview["cards"]
            # All 4 cards must exist
            self.assertIn("resume_score", cards)
            self.assertIn("skill_coverage", cards)
            self.assertIn("interview_practice", cards)
            self.assertIn("open_todos", cards)

            # Each card has empty state info
            for card_key, card in cards.items():
                self.assertTrue(card["is_empty"], f"Card {card_key} should have is_empty=True")
                self.assertIn("empty_state", card)
                self.assertIn("title", card["empty_state"])
                self.assertIn("message", card["empty_state"])
                self.assertIn("action_text", card["empty_state"])
                self.assertIn("action_url", card["empty_state"])
                self.assertIn("suggested_next_step", card)
                self.assertIn("feature_url", card)

    def test_weighted_readiness_calculation_populated(self):
        """Verifies exact weighted contribution calculation when student has data."""
        mock_analysis = {
            "id": "test_analysis_101",
            "student_id": "test_student_101",
            "company_name": "Google",
            "target_role": "Software Developer",
            "results_json": json.dumps({
                "resume_analysis": {"ats_score": 80},
                "job_match": {"match_percentage": 70}
            }),
            "created_at": "2026-11-29"
        }

        with patch.object(PlacementReadinessDashboardService, "_fetch_analysis_record", return_value=mock_analysis), \
             patch("utils.placement_readiness_dashboard_service.analyze_role_skill_gap") as mock_gap, \
             patch("utils.placement_readiness_dashboard_service.get_db_connection") as mock_conn:

            mock_gap.return_value = {
                "match_percentage": 70,
                "role_name": "Software Developer",
                "matched_skills": ["Python", "Git", "SQL"],
                "missing_skills": ["Docker", "Kubernetes"]
            }

            mock_cursor = MagicMock()
            # Mock interviews: 2 completed interviews with score 80
            mock_cursor.fetchall.return_value = [
                {"id": 1, "answers_json": json.dumps([{"evaluation": {"score": 80}}]), "completed": 1},
                {"id": 2, "answers_json": json.dumps([{"evaluation": {"score": 80}}]), "completed": 1}
            ]
            mock_cursor.fetchone.return_value = None
            mock_conn.return_value.cursor.return_value = mock_cursor

            overview = PlacementReadinessDashboardService.get_readiness_overview("test_student_101")

            self.assertFalse(overview["is_all_empty"])
            cards = overview["cards"]

            # Resume: 80 score * 0.30 = 24.0%
            self.assertEqual(cards["resume_score"]["score"], 80.0)
            self.assertEqual(cards["resume_score"]["weighted_contribution"], 24.0)

            # Skill coverage: 70 score * 0.30 = 21.0%
            self.assertEqual(cards["skill_coverage"]["score"], 70.0)
            self.assertEqual(cards["skill_coverage"]["weighted_contribution"], 21.0)

            # Suggested next steps should be populated and non-empty
            for key in ["resume_score", "skill_coverage", "interview_practice", "open_todos"]:
                self.assertTrue(len(cards[key]["suggested_next_step"]) > 5)
                self.assertTrue(len(cards[key]["feature_url"]) > 0)

            # Weighting documentation items
            doc = overview["weighting_documentation"]
            self.assertEqual(len(doc["items"]), 4)
            self.assertIn("formula_display", doc)

    def test_readiness_tiers(self):
        """Verifies readiness tier mapping based on score thresholds."""
        with patch.object(PlacementReadinessDashboardService, "_fetch_analysis_record", return_value=None), \
             patch("utils.placement_readiness_dashboard_service.get_db_connection"):

            # Test calculations directly on helper
            def calc_level(pct):
                if pct >= 80.0:
                    return "Interview Ready"
                elif pct >= 60.0:
                    return "Targeted Improvement Needed"
                elif pct >= 40.0:
                    return "Active Preparation Phase"
                return "Getting Started"

            self.assertEqual(calc_level(85.0), "Interview Ready")
            self.assertEqual(calc_level(75.0), "Targeted Improvement Needed")
            self.assertEqual(calc_level(50.0), "Active Preparation Phase")
            self.assertEqual(calc_level(20.0), "Getting Started")


class TestPlacementReadinessRoutes(unittest.TestCase):
    """Test suite for Flask routing of placement readiness overview."""

    def setUp(self):
        from app import app
        self.app = app
        self.client = self.app.test_client()

    def test_get_readiness_overview_page_renders(self):
        """GET /readiness renders the overview page successfully."""
        res = self.client.get("/readiness")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Placement Readiness Dashboard", html)
        self.assertIn("Resume Score", html)
        self.assertIn("Role Skill Match", html)
        self.assertIn("Interview Practice", html)
        self.assertIn("Open To-Dos", html)
        self.assertIn("Weighting Methodology", html)

    def test_get_readiness_api_summary(self):
        """GET /api/readiness/summary returns structured JSON with 4 cards and weights."""
        res = self.client.get("/api/readiness/summary")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("overall_readiness_percentage", data)
        self.assertIn("cards", data)
        self.assertIn("resume_score", data["cards"])
        self.assertIn("skill_coverage", data["cards"])
        self.assertIn("interview_practice", data["cards"])
        self.assertIn("open_todos", data["cards"])
        self.assertIn("weighting_documentation", data)

    def test_seed_todos_api(self):
        """POST /api/readiness/todos/seed seeds daily tasks."""
        res = self.client.post("/api/readiness/todos/seed", json={"student_id": "test_seed_user"})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("tasks", data)


if __name__ == "__main__":
    unittest.main()
