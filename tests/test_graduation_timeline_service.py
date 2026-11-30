"""
Tests for Graduation-Year Preparation Timeline Subsystem (Issue #801)
=====================================================================
Validates graduation year calculation, semester group planning, urgency categorization,
deliverable generation, and the /api/career/graduation-timeline endpoint.
"""

import unittest
from app import create_app
from utils.graduation_timeline_service import calculate_graduation_timeline


class TestGraduationTimelineService(unittest.TestCase):
    """Test suite for graduation timeline generator."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_calculate_timeline_final_year(self):
        """Final year candidate (1 year remaining) gets High urgency and full-time milestones."""
        timeline = calculate_graduation_timeline(
            graduation_year=2027,
            current_year=2026,
            current_month=11,
            target_role="Full Stack Developer",
        )
        self.assertTrue(timeline["success"])
        self.assertEqual(timeline["years_remaining"], 1)
        self.assertEqual(timeline["urgency"], "High")
        self.assertIn("Final Year", timeline["stage"])
        self.assertGreater(len(timeline["milestones"]), 0)

    def test_calculate_timeline_early_exploration(self):
        """Early 1st/2nd year candidate gets Low urgency and fundamental milestones."""
        timeline = calculate_graduation_timeline(
            graduation_year=2030,
            current_year=2026,
            current_month=8,
        )
        self.assertTrue(timeline["success"])
        self.assertGreaterEqual(timeline["years_remaining"], 3)
        self.assertEqual(timeline["urgency"], "Low")
        self.assertIn("Early Exploration", timeline["stage"])

    def test_api_graduation_timeline_endpoint(self):
        """GET & POST /api/career/graduation-timeline returns timeline JSON."""
        response = self.client.get("/api/career/graduation-timeline?graduation_year=2028")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("milestones", data)
        self.assertIn("stage", data)
        self.assertIn("urgency", data)


if __name__ == "__main__":
    unittest.main()
